"""Still images and live video of the recorder's cameras."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime

from .const import BUSY_PAUSE, IMAGE_FRESH, IMAGE_PAUSE, IMAGE_WAIT
from .kp2p import Kp2pBusyError, Kp2pError, LiveStream

_LOGGER = logging.getLogger(__name__)

type OpenStream = Callable[[int], LiveStream]
_QUIET = ("-hide_banner", "-loglevel", "error", "-nostdin")


async def _to_jpeg(ffmpeg: str, codec: str, picture: bytes) -> bytes:
    process = await asyncio.create_subprocess_exec(
        ffmpeg, *_QUIET, "-f", codec, "-i", "pipe:0", "-frames:v", "1", "-q:v", "4",
        "-f", "mjpeg", "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    try:
        async with asyncio.timeout(15):
            image, error = await process.communicate(picture)
    except BaseException:
        with suppress(ProcessLookupError):
            process.kill()
        await process.wait()
        raise
    if not image.startswith(b"\xff\xd8"):
        raise Kp2pError(f"ffmpeg made no image: {error.decode(errors='replace')[:200]}")
    return image


class Images:
    """Keeps the last still image of each camera; asks the recorder for one at a time."""

    def __init__(
        self,
        ffmpeg: str,
        open_stream: OpenStream,
        create_task: Callable[..., asyncio.Task[None]],
    ) -> None:
        self._ffmpeg = ffmpeg
        self._open = open_stream
        self._create_task = create_task
        self._lock = asyncio.Lock()
        self._tasks: dict[int, asyncio.Task[None]] = {}
        self._images: dict[int, tuple[bytes, float, datetime]] = {}
        self._listeners: dict[int, Callable[[], None]] = {}
        self._next_allowed = 0.0
        self.last_error: str | None = None

    def listen(self, channel: int, update: Callable[[], None]) -> Callable[[], None]:
        """Call `update` after each new image of the channel."""
        self._listeners[channel] = update
        return lambda: self._listeners.pop(channel, None) and None

    def age(self, channel: int) -> float:
        """Return the age of the last image in seconds."""
        image = self._images.get(channel)
        return time.monotonic() - image[1] if image else float("inf")

    def taken(self, channel: int) -> datetime | None:
        """Return when the last image was taken."""
        image = self._images.get(channel)
        return image[2] if image else None

    def refresh(self, channel: int) -> asyncio.Task[None]:
        """Start a new image unless one is under way already."""
        task = self._tasks.get(channel)
        if task is None or task.done():
            task = self._create_task(self._fetch(channel), f"eseecloud_nvr image {channel}")
            self._tasks[channel] = task
        return task

    async def get(self, channel: int) -> bytes | None:
        """Return a fresh image, or the last one if the recorder is slow or busy."""
        if self.age(channel) > IMAGE_FRESH:
            await asyncio.wait({self.refresh(channel)}, timeout=IMAGE_WAIT)
        image = self._images.get(channel)
        return image[0] if image else None

    async def _fetch(self, channel: int) -> None:
        async with self._lock:
            pause = self._next_allowed - time.monotonic()
            if pause > IMAGE_WAIT:
                return  # the recorder said "busy" a moment ago: leave it alone
            await asyncio.sleep(max(pause, 0))
            rest = IMAGE_PAUSE
            try:
                async with asyncio.timeout(20):
                    async with self._open(channel) as stream:
                        async for frame in stream.frames():
                            if frame.key:
                                break
                image = await _to_jpeg(self._ffmpeg, frame.codec, frame.data)
            except Kp2pBusyError as err:
                rest = BUSY_PAUSE
                self.last_error = str(err)
                _LOGGER.debug("Channel %s: %s", channel + 1, err)
                return
            except (Kp2pError, TimeoutError, OSError) as err:
                self.last_error = str(err) or type(err).__name__
                _LOGGER.debug("Channel %s: no image (%s)", channel + 1, self.last_error)
                return
            finally:
                self._next_allowed = time.monotonic() + rest
            self.last_error = None
            self._images[channel] = (image, time.monotonic(), datetime.now(UTC))
        if update := self._listeners.get(channel):
            update()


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

    def __init__(self, ffmpeg: str, open_stream: OpenStream, channel: int, h264: bool) -> None:
        self._ffmpeg = ffmpeg
        self._open = open_stream
        self._channel = channel
        self._h264 = h264
        self._server: asyncio.Server | None = None
        self._start_lock = asyncio.Lock()
        self._viewers: set[asyncio.Queue[bytes | None]] = set()
        self._clients: set[asyncio.Task[None]] = set()
        self._source: asyncio.Task[None] | None = None
        self._cache = _TsCache()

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
                       "-pix_fmt", "yuv420p", "-crf", "26", "-g", str(fps * 2)]  # fmt: skip
        return [
            self._ffmpeg, "-hide_banner", "-loglevel", "error",
            # Not "nobuffer": it drops the first key picture, and what follows is garbled.
            "-fflags", "+genpts", "-flags", "low_delay",
            "-probesize", "5000", "-analyzeduration", "0", "-fpsprobesize", "0",
            "-use_wallclock_as_timestamps", "1", "-framerate", str(fps),
            "-f", codec, "-i", "pipe:0", "-an", *convert,
            "-fps_mode", "passthrough", "-muxdelay", "0", "-flush_packets", "1",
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

    async def _run(self) -> None:
        """Fetch the video while there are viewers."""
        process: asyncio.subprocess.Process | None = None
        jobs: list[asyncio.Task[None]] = []

        async def share(output: asyncio.StreamReader) -> None:
            while data := await output.read(65536):
                if not self._cache.data:
                    self._log("first video for the viewers")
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

        async def watch() -> None:
            idle = 0.0
            while idle < self.LINGER:
                await asyncio.sleep(0.5)
                idle = 0.0 if self._viewers else idle + 0.5

        jobs += [asyncio.create_task(watch()), asyncio.create_task(feed())]
        try:
            finished = False
            while not finished:
                done, _ = await asyncio.wait(
                    set(jobs), timeout=5, return_when=asyncio.FIRST_COMPLETED
                )
                for job in done:
                    job.result()
                    finished = True
        except (Kp2pError, TimeoutError, OSError) as err:
            _LOGGER.debug("Live video of channel %s ended: %s", self._channel + 1, err)
        finally:
            for job in jobs:
                job.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)
            if process is not None:
                with suppress(ProcessLookupError):
                    process.kill()
                await process.wait()
            self._cache = _TsCache()
            self._source = None
            for queue in tuple(self._viewers):
                self._end(queue)

    async def stop(self) -> None:
        """Close the port and every open live video."""
        if server := self._server:
            self._server = None
            server.close()
        tasks = [*self._clients, *([self._source] if self._source else [])]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
