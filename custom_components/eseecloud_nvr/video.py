"""Still images and live video of the recorder's cameras."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from collections.abc import Callable, Iterable
from contextlib import nullcontext, suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from .const import (
    BUSY_PAUSE,
    IMAGE_AGAIN,
    IMAGE_FRESH,
    IMAGE_LINGER,
    IMAGE_OLD,
    LIVE_SWITCH,
    LIVE_WIDTH,
    IMAGE_PAUSE,
    IMAGE_WAIT,
    MEMORY_ERROR_PAUSE,
    MEMORY_MOST,
    MEMORY_SPAN,
    MEMORY_STEP,
    QUALITY_SD,
    STREAM_IDS,
)
from .kp2p import Frame, Kp2pBusyError, Kp2pError, LiveStream

_LOGGER = logging.getLogger(__name__)

type OpenStream = Callable[[int], LiveStream]
type OpenVideo = Callable[[int, int], LiveStream]  # channel, stream
_PREVIEW = STREAM_IDS[QUALITY_SD]
_QUIET = ("-hide_banner", "-loglevel", "error", "-nostdin")


async def _run_ffmpeg(ffmpeg: str, codec: str, video: bytes, *arguments: str) -> bytes:
    """Turn camera video into one or more JPEGs."""
    process = await asyncio.create_subprocess_exec(
        ffmpeg, *_QUIET, "-f", codec, "-i", "pipe:0", *arguments, "-q:v", "4", "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    try:
        async with asyncio.timeout(15):
            images, error = await process.communicate(video)
    except BaseException:
        with suppress(ProcessLookupError):
            process.kill()
        await process.wait()
        raise
    if not images.startswith(b"\xff\xd8"):
        raise Kp2pError(f"ffmpeg made no image: {error.decode(errors='replace')[:200]}")
    return images


async def _to_jpeg(ffmpeg: str, codec: str, picture: bytes) -> bytes:
    return await _run_ffmpeg(ffmpeg, codec, picture, "-frames:v", "1", "-f", "mjpeg")


type _Job = tuple[int, int]  # channel, stream


@dataclass(frozen=True, slots=True)
class _Image:
    data: bytes
    clock: float
    taken: datetime


class Images:
    """Keeps the last still images of each camera: a small, quick one and the final one.

    All pictures come through one connection, camera after camera, the small ones first.
    """

    def __init__(
        self,
        ffmpeg: str,
        connect: Callable[[], LiveStream],
        create_task: Callable[..., asyncio.Task[None]],
        final: int,
    ) -> None:
        self._ffmpeg = ffmpeg
        self._connect = connect
        self._create_task = create_task
        self._final = final  # the stream of the final image
        self._images: dict[_Job, _Image] = {}
        self._jobs: dict[_Job, asyncio.Future[None]] = {}  # asked for, not finished
        self._waiting: list[_Job] = []  # asked for, not fetched
        self._rest_until: dict[_Job, float] = {}
        self._more = asyncio.Event()
        self._worker: asyncio.Task[None] | None = None
        self._converters = asyncio.Semaphore(2)
        self._listeners: dict[int, Callable[[], None]] = {}
        self._next_connection = 0.0
        self._turned: dict[int, float] = {}  # when the camera was turned last
        self.last_error: str | None = None

    def listen(self, channel: int, update: Callable[[], None]) -> Callable[[], None]:
        """Call `update` after each new image of the channel."""
        self._listeners[channel] = update
        return lambda: self._listeners.pop(channel, None) and None

    def age(self, channel: int) -> float:
        """Return the age of the final image in seconds."""
        image = self._images.get((channel, self._final))
        if not image or image.clock < self._turned.get(channel, 0.0):
            return float("inf")
        return time.monotonic() - image.clock

    def turned(self, channel: int) -> float:
        """The camera looks elsewhere: the images from before do not count any more."""
        self._turned[channel] = now = time.monotonic()
        return now

    def put(self, channel: int, data: bytes, clock: float) -> None:
        """Take a small image from the running video."""
        if clock < self._turned.get(channel, 0.0):
            return
        taken = datetime.now(UTC) - timedelta(seconds=time.monotonic() - clock)
        self._images[channel, _PREVIEW] = _Image(data, clock, taken)
        if update := self._listeners.get(channel):
            update()

    async def renew(self, channel: int) -> None:
        """After a turn: ask until there is a final image of the new view.

        What the recorder has ready is from before at first. And while somebody watches the live
        video it may refuse the sharp picture, so it is asked again.
        """
        turned = self._turned[channel]
        await asyncio.sleep(max(turned + IMAGE_OLD - time.monotonic(), 0))
        for _ in range(12):
            self._rest_until.pop((channel, self._final), None)
            await asyncio.wait({self.refresh(channel, preview=True), self.refresh(channel)})
            if self._turned[channel] != turned or self.age(channel) < float("inf"):
                return
            await asyncio.sleep(IMAGE_AGAIN)

    def _outdated(self, channel: int) -> bool:
        """Return whether the recorder may still have the view from before a turn ready."""
        return time.monotonic() < self._turned.get(channel, float("-inf")) + IMAGE_OLD

    def taken(self, channel: int, *, preview: bool = False) -> datetime | None:
        """Return when the image was taken."""
        image = self._images.get((channel, _PREVIEW if preview else self._final))
        return image.taken if image else None

    def refresh(self, channel: int, *, preview: bool = False) -> asyncio.Future[None]:
        """Ask for a new image unless one is on its way already."""
        job = (channel, _PREVIEW if preview else self._final)
        if job not in self._jobs:
            self._jobs[job] = asyncio.get_running_loop().create_future()
            self._waiting.append(job)
            self._more.set()
            if self._worker is None or self._worker.done():
                self._worker = self._create_task(self._work(), "eseecloud_nvr images")
        return self._jobs[job]

    async def get(self, channel: int, *, preview: bool = False) -> bytes | None:
        """Return a fresh image, or the last one if the recorder is slow or busy."""
        if self.age(channel) > IMAGE_FRESH and not self._outdated(channel):
            await asyncio.wait({self.refresh(channel, preview=preview)}, timeout=IMAGE_WAIT)
        final = self._images.get((channel, self._final))
        small = self._images.get((channel, _PREVIEW))
        if final and small and self.age(channel) > IMAGE_FRESH and small.clock > final.clock:
            final = small
        image = final or small
        return image.data if image else None

    async def fetch(self, channel: int) -> bytes | None:
        """Return an image taken now, or None if there is no new one in time."""
        before = self._images.get((channel, self._final))
        await asyncio.wait({self.refresh(channel)}, timeout=IMAGE_WAIT)
        image = self._images.get((channel, self._final))
        return image.data if image and image is not before else None

    def last(self, channel: int) -> tuple[bytes, float] | None:
        """Return the last final image and when it was taken (monotonic)."""
        image = self._images.get((channel, self._final))
        return (image.data, image.clock) if image else None

    def _done(self, job: _Job) -> None:
        if (asked := self._jobs.pop(job, None)) and not asked.done():
            asked.set_result(None)

    def _failed(self, channel: int, err: Exception) -> None:
        self.last_error = str(err) or type(err).__name__
        _LOGGER.debug("Channel %s: no image (%s)", channel + 1, self.last_error)

    async def _next_job(self) -> _Job | None:
        """Return the next picture to fetch, the small ones first; None after a quiet moment."""
        if not self._waiting:
            self._more.clear()
            with suppress(TimeoutError):
                async with asyncio.timeout(IMAGE_LINGER):
                    await self._more.wait()
        return min(self._waiting, key=lambda job: job[1] != _PREVIEW, default=None)

    async def _work(self) -> None:
        """Fetch pictures until nobody wants any more."""
        try:
            while self._waiting:
                await asyncio.sleep(max(self._next_connection - time.monotonic(), 0))
                served = 0
                try:
                    async with self._connect() as line:
                        while job := await self._next_job():
                            try:
                                if self._rest_until.get(job, 0) < time.monotonic():
                                    frame = await line.picture(*job)
                                    served += 1
                                    self._create_task(
                                        self._convert(job, frame), "eseecloud_nvr image"
                                    )
                                else:
                                    self._done(job)
                            except Kp2pBusyError as err:
                                self._rest_until[job] = time.monotonic() + BUSY_PAUSE
                                self._failed(job[0], err)
                                self._done(job)
                            except Kp2pError as err:
                                if served:  # it may only be this connection: try a new one
                                    break
                                self._failed(job[0], err)
                                self._done(job)
                                self._waiting.remove(job)
                                break
                            self._waiting.remove(job)
                except (Kp2pError, TimeoutError, OSError) as err:  # no connection at all
                    for job in self._waiting:
                        self._failed(job[0], err)
                        self._done(job)
                    self._waiting.clear()
                finally:
                    self._next_connection = time.monotonic() + IMAGE_PAUSE
        finally:
            for job in self._waiting:
                self._done(job)
            self._waiting.clear()

    async def _convert(self, job: _Job, frame: Frame) -> None:
        now, taken = time.monotonic(), datetime.now(UTC)
        try:
            async with nullcontext() if job[1] == _PREVIEW else self._converters:
                image = await _to_jpeg(self._ffmpeg, frame.codec, frame.data)
            _LOGGER.debug("Image %s ready in %.2f s", job, time.monotonic() - now)
            self.last_error = None
            if self._outdated(job[0]):
                return
            self._images[job] = _Image(image, now, taken)
        except (Kp2pError, TimeoutError, OSError) as err:
            self._failed(job[0], err)
            return
        finally:
            self._done(job)
        if update := self._listeners.get(job[0]):
            update()


class Memory:
    """Keeps the last seconds of video, to see who was there before the motion was told."""

    def __init__(
        self,
        ffmpeg: str,
        connect: OpenVideo,
        channels: Callable[[], Iterable[int]],
        tell: Callable[[int, Frame], None] | None = None,
    ) -> None:
        self._ffmpeg = ffmpeg
        self._connect = connect
        self._channels = channels
        self._tell = tell  # called with every picture as it comes, still encoded
        # Each group starts with a key picture; the others only make sense after it.
        self._groups: dict[int, deque[list[tuple[float, Frame]]]] = {}

    async def run(self) -> None:
        """Follow all cameras for as long as the integration runs."""
        await asyncio.gather(*(self._follow(channel) for channel in tuple(self._channels())))

    async def _follow(self, channel: int) -> None:
        while True:
            pause = MEMORY_ERROR_PAUSE
            joined = False
            try:
                async with self._connect(channel, _PREVIEW) as stream:
                    async for frame in stream.frames():
                        if joined := joined or frame.key:
                            self._keep(channel, frame)
                            if self._tell:
                                self._tell(channel, frame)
            except Kp2pBusyError:  # this camera is off, or the recorder has too many viewers
                pause = BUSY_PAUSE
            except (Kp2pError, TimeoutError, OSError) as err:
                _LOGGER.debug("Memory of channel %s: %s", channel + 1, err)
            await asyncio.sleep(pause)

    def _keep(self, channel: int, frame: Frame) -> None:
        now, groups = time.monotonic(), self._groups.setdefault(channel, deque())
        if frame.key:
            groups.append([])
            while len(groups) > 1 and (
                groups[1][:1] and groups[1][0][0] < now - MEMORY_SPAN
                or sum(len(f.data) for group in groups for _, f in group) > MEMORY_MOST
            ):
                groups.popleft()
        if len(groups[-1]) < 3000:
            groups[-1].append((now, frame))

    def seconds(self, channel: int) -> float:
        """Return how much is kept."""
        kept = [group for group in self._groups.get(channel, ()) if group]
        return kept[-1][-1][0] - kept[0][0][0] if kept else 0.0

    async def pictures(self, channel: int, after: float) -> list[tuple[float, bytes]]:
        """Return (when, JPEG) for about every second since then (monotonic), the newest first."""
        after = max(after, time.monotonic() - MEMORY_SPAN)
        groups = [g for g in self._groups.get(channel, ()) if g and g[-1][0] > after]
        if not (video := [entry for group in groups for entry in group]):
            return []
        first = video[0][1]
        last, step = len(video) - 1, max(1, round(first.fps * MEMORY_STEP))
        try:
            images = await _run_ffmpeg(
                self._ffmpeg, first.codec, b"".join(frame.data for _, frame in video),
                "-vf", f"select=not(mod({last}-n\\,{step}))", "-fps_mode", "passthrough",
                "-c:v", "mjpeg", "-f", "image2pipe",
            )  # fmt: skip
        except (Kp2pError, TimeoutError, OSError) as err:
            _LOGGER.debug("The memory of channel %s is not usable: %s", channel + 1, err)
            return []
        parts = images.split(b"\xff\xd9\xff\xd8")
        whole = [
            (b"\xff\xd8" if i else b"") + part + (b"\xff\xd9" if i < len(parts) - 1 else b"")
            for i, part in enumerate(parts)
        ]
        times = [video[i][0] for i in range(last, -1, -step)]
        return [(when, image) for when, image in zip(times, reversed(whole)) if when > after]


class _TsCache:
    """Remembers the MPEG-TS data since the last key picture, for viewers who join later."""

    def __init__(self) -> None:
        self._rest = b""
        self._start = 0  # where the current picture begins in data
        self.data = bytearray()

    def add(self, chunk: bytes) -> bytes:
        """Return the chunk cut to whole packets, and update the cache."""
        chunk = self._rest + chunk
        whole = len(chunk) - len(chunk) % 188
        chunk, self._rest = chunk[:whole], chunk[whole:]
        for i in range(0, whole, 188):
            packet = chunk[i : i + 188]
            pid = (packet[1] & 0x1F) << 8 | packet[2]
            if pid == 0:  # ffmpeg writes this table in front of every picture
                self._start = len(self.data)
            elif packet[3] & 0x20 and packet[4] and packet[5] & 0x40:  # key picture
                del self.data[: self._start]
                self._start = 0
            self.data += packet
        if len(self.data) > 8_000_000:  # no key picture for very long
            self.data.clear()
            self._start = 0
        return chunk


class LiveBridge:
    """Offers one camera's live video to Home Assistant on a local-only TCP port.

    Nothing runs until somebody watches. All viewers share one connection to the recorder.
    The cameras send H.265, which many phones and browsers cannot play, so it is converted
    to H.264 unless this is switched off.
    """

    LINGER = 8.0  # keep the video running a little after the last viewer left

    def __init__(
        self,
        ffmpeg: str,
        open_stream: OpenStream,
        channel: int,
        h264: bool,
        ended: Callable[[], None] | None = None,
    ) -> None:
        self._ffmpeg = ffmpeg
        self._open = open_stream
        self._channel = channel
        self._h264 = h264
        self._ended = ended  # called when nobody watches any more
        self._server: asyncio.Server | None = None
        self._start_lock = asyncio.Lock()
        self._viewers: set[asyncio.Queue[bytes | None]] = set()
        self._clients: set[asyncio.Task[None]] = set()
        self._source: asyncio.Task[None] | None = None
        self._cache = _TsCache()
        self._active: asyncio.Task[None] | None = None  # what the viewers get
        self._next: asyncio.Task[None] | None = None  # what they will get
        self._started = 0.0
        self._videos = 0

    @property
    def running(self) -> bool:
        """Return whether somebody watches, or did a moment ago."""
        return self._source is not None

    async def url(self) -> str:
        """Return the local address of the live video."""
        async with self._start_lock:
            if self._server is None:
                self._server = await asyncio.start_server(self._client, "127.0.0.1", 0)
        return f"tcp://127.0.0.1:{self._server.sockets[0].getsockname()[1]}"

    def _command(self, codec: str, fps: int) -> list[str]:
        if codec == "h264" or not self._h264:
            convert = ["-c:v", "copy"]
        else:
            convert = ["-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
                       "-pix_fmt", "yuv420p", "-crf", "26", "-g", str(fps * 2),
                       "-maxrate", "3M", "-bufsize", "6M",
                       "-vf", f"scale=min({LIVE_WIDTH}\\,iw):-2"]  # fmt: skip
        return [
            self._ffmpeg, "-hide_banner", "-loglevel", "error",
            # Not "nobuffer": it drops the first key picture, and what follows is garbled.
            "-fflags", "+genpts", "-flags", "low_delay",
            "-probesize", "5000", "-analyzeduration", "0", "-fpsprobesize", "0",
            "-use_wallclock_as_timestamps", "1", "-framerate", str(fps),
            "-f", codec, "-i", "pipe:0", "-an", *convert,
            "-fps_mode", "passthrough", "-muxdelay", "0", "-flush_packets", "1",
            # Another video goes on where the one before ended, or the players would stop.
            "-output_ts_offset", f"{self._offset():.3f}",
            "-mpegts_flags", "+pat_pmt_at_frames", "-f", "mpegts", "pipe:1",
        ]  # fmt: skip

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        assert task is not None
        self._clients.add(task)
        queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=600)
        gone = asyncio.create_task(reader.read())  # ends when Home Assistant leaves
        gone.add_done_callback(lambda _: self._end(queue))
        try:
            if self._cache.data:
                queue.put_nowait(bytes(self._cache.data))
            self._viewers.add(queue)
            self._log("viewer %s joined", len(self._viewers))
            if self._source is None or self._source.done():
                self._source = asyncio.create_task(self._run())
            while (data := await queue.get()) is not None:
                writer.write(data)
                async with asyncio.timeout(10):
                    await writer.drain()
        except (TimeoutError, OSError) as err:
            _LOGGER.debug("Viewer of channel %s left: %s", self._channel + 1, err)
        finally:
            gone.cancel()
            self._viewers.discard(queue)
            self._clients.discard(task)
            writer.close()
            with suppress(OSError, TimeoutError):
                async with asyncio.timeout(1):
                    await writer.wait_closed()

    def _log(self, text: str, *args: object) -> None:
        _LOGGER.debug("Live %s: " + text, self._channel + 1, *args)

    def _end(self, queue: asyncio.Queue[bytes | None]) -> None:
        """Let a viewer finish, even if its queue is full."""
        self._viewers.discard(queue)
        while queue.full():
            queue.get_nowait()
        queue.put_nowait(None)

    def _offset(self) -> float:
        """Return the time of the first picture of a video, surely after the one before."""
        self._videos += 1
        return time.monotonic() - self._started + 0.5 * (self._videos - 1)

    async def switch(self) -> bool:
        """Go on with what `open_stream` offers now, for all viewers, on the same connections.

        The old video runs until the first picture of the new one. Return whether that came.
        """
        if not self.running:
            return True
        if self._next:
            self._next.cancel()
        came: asyncio.Future[bool] = asyncio.get_running_loop().create_future()

        def ended(task: asyncio.Task[None]) -> None:
            if not task.cancelled() and (err := task.exception()):
                self._log("no other video: %s", err)
            if not came.done():
                came.set_result(False)

        self._next = task = asyncio.create_task(self._pipe(came))
        task.add_done_callback(ended)
        good = False
        try:
            async with asyncio.timeout(LIVE_SWITCH):
                good = await came
        except TimeoutError:
            pass
        finally:
            if not good:
                task.cancel()
            if self._next is task:
                self._next = None
        return good

    async def _pipe(self, came: asyncio.Future[bool]) -> None:
        """Fetch and convert one video. With its first picture it takes over from the one before."""
        me = asyncio.current_task()
        process: asyncio.subprocess.Process | None = None
        jobs: list[asyncio.Task[None]] = []

        async def share(output: asyncio.StreamReader) -> None:
            while data := await output.read(65536):
                if self._active is not me:
                    if came.done():
                        return  # too late
                    self._log("first video for the viewers")
                    before, self._active, self._cache = self._active, me, _TsCache()
                    came.set_result(True)
                    if before:
                        before.cancel()
                if not (packets := self._cache.add(data)):
                    continue
                for queue in tuple(self._viewers):
                    if queue.full():  # far behind: let it reconnect
                        self._end(queue)
                    else:
                        queue.put_nowait(packets)

        async def feed() -> None:
            nonlocal process
            self._log("connecting")
            async with self._open(self._channel) as stream:
                self._log("connected")
                async for frame in stream.frames():
                    if process is None:
                        if not frame.key:
                            continue
                        self._log("first picture: %s, %s fps", frame.codec, frame.fps)
                        process = await asyncio.create_subprocess_exec(
                            *self._command(frame.codec, frame.fps),
                            stdin=asyncio.subprocess.PIPE,
                            stdout=asyncio.subprocess.PIPE,
                            stderr=asyncio.subprocess.DEVNULL,
                        )
                        assert process.stdout
                        jobs.append(asyncio.create_task(share(process.stdout)))
                    assert process.stdin
                    process.stdin.write(frame.data)
                    await process.stdin.drain()

        jobs.append(asyncio.create_task(feed()))
        try:
            done: set[asyncio.Task[None]] = set()
            while not done:  # the second job joins later
                done, _ = await asyncio.wait(
                    set(jobs), timeout=1, return_when=asyncio.FIRST_COMPLETED
                )
            for job in done:
                job.result()
        finally:
            for job in jobs:
                job.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)
            if process is not None:
                with suppress(ProcessLookupError):
                    process.kill()
                await process.wait()

    async def _run(self) -> None:
        """Offer the video while there are viewers."""

        async def watch() -> None:
            idle = 0.0
            while idle < self.LINGER:
                await asyncio.sleep(0.5)
                idle = 0.0 if self._viewers else idle + 0.5

        self._started, self._videos = time.monotonic(), 0
        watcher = asyncio.create_task(watch())
        pipe = asyncio.create_task(self._pipe(asyncio.get_running_loop().create_future()))
        try:
            while True:
                await asyncio.wait({watcher, pipe}, return_when=asyncio.FIRST_COMPLETED)
                if watcher.done():
                    break
                if self._active is None or self._active is pipe:
                    pipe.result()
                    break
                pipe = self._active  # another quality has taken over
        except (Kp2pError, TimeoutError, OSError) as err:
            _LOGGER.debug("Live video of channel %s ended: %s", self._channel + 1, err)
        finally:
            jobs = [job for job in (watcher, pipe, self._active, self._next) if job]
            for job in jobs:
                job.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)
            self._active = None
            self._cache = _TsCache()
            self._source = None
            for queue in tuple(self._viewers):
                self._end(queue)
            if self._ended:
                self._ended()

    async def stop(self) -> None:
        """Close the port and every open live video."""
        if server := self._server:
            self._server = None
            server.close()
        tasks = [*self._clients, *([self._source] if self._source else [])]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
