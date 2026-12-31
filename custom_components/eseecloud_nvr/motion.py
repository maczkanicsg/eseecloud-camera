"""Motion reported by the recorder, and what it was: a person, a vehicle, an animal or nothing."""

from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import sys
import time
from collections import deque
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.requirements import RequirementsNotFound, async_process_requirements
from homeassistant.util import dt as dt_util
from PIL import Image, ImageDraw

from .const import (
    CLEAR,
    DETECT_BRISK,
    DETECT_GIVE_UP,
    DETECT_GRACE,
    DETECT_LEAST,
    DETECT_LINGER,
    DETECT_PAUSE,
    DETECT_SLOW_PAUSE,
    DETECT_TIMEOUT,
    DETECTOR,
    DOMAIN,
    EVENT_PATH,
    KINDS,
    LOW,
    MOTION_ERROR_PAUSE,
    MOTION_INTERVAL,
    MOTION_LOST_AFTER,
    NOTHING,
    PERSON,
    QUIET_AFTER,
    STIR_BREAK,
    STIR_CALM,
    STIR_EARLY,
    STIR_LEAST,
    STIR_PAUSE,
    STIR_REST,
    STIR_TIMES,
    STIR_USUAL,
    STIR_WAIT,
    SURE,
    TRACE_LEAST,
    TRACE_MOST,
    TRACE_PAUSE,
    TRACE_QUIET,
)
from .kp2p import Frame
from .lessons import same as _same
from .netsdk import NvrError

if TYPE_CHECKING:
    from .coordinator import NvrCoordinator

_LOGGER = logging.getLogger(__name__)
_HERE = Path(__file__).parent


@dataclass(frozen=True, slots=True)
class Seen:
    """What a motion turned out to be."""

    kind: str
    score: float
    at: datetime
    image: bytes
    find: dict[str, Any] | None = None
    hint: dict[str, Any] | None = None  # the surest of those that were not sure enough


class Eye:
    """The recognition program. It is a separate process, so a fault in it cannot harm the rest."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._lock = asyncio.Lock()
        self._process: asyncio.subprocess.Process | None = None
        self._bedtime: asyncio.TimerHandle | None = None
        self._installed = False
        self._failures = 0
        self.last_error: str | None = None

    @property
    def usable(self) -> bool:
        """Return False if it failed too often; reloading the integration gives it a new chance."""
        return self._failures < DETECT_GIVE_UP

    async def install(self) -> None:
        """Fetch the recognition library, once."""
        if self._installed:
            return
        try:
            await async_process_requirements(self._hass, DOMAIN, [DETECTOR])
        except RequirementsNotFound as err:
            self._failures = DETECT_GIVE_UP
            self.last_error = f"not installed: {err}"
            _LOGGER.warning(
                "Recognition is not available on this machine, motion still works: %s", err
            )
            return
        self._installed = True

    async def look(self, image: bytes) -> list[dict[str, Any]] | None:
        """Return what is in the image, or None if it cannot tell."""
        async with self._lock:
            if self._bedtime:
                self._bedtime.cancel()
                self._bedtime = None
            await self.install()
            if not self.usable:
                return None
            try:
                async with asyncio.timeout(DETECT_TIMEOUT):
                    process = self._process or await self._start()
                    process.stdin.write(b"%d\n" % len(image) + image)
                    await process.stdin.drain()
                    answer = json.loads(await process.stdout.readline())
                if isinstance(answer, dict):
                    raise OSError(answer.get("error"))
            except (OSError, ValueError, TimeoutError) as err:
                self._failures += 1
                self.last_error = str(err) or type(err).__name__
                _LOGGER.debug("Recognition failed: %s", self.last_error)
                if not self.usable:
                    _LOGGER.warning("Recognition keeps failing and is off: %s", self.last_error)
                await self._stop()
                return None
            self._failures = 0
            self._bedtime = self._hass.loop.call_later(DETECT_LINGER, self._sleep)
            return answer

    async def _start(self) -> asyncio.subprocess.Process:
        self._process = process = await asyncio.create_subprocess_exec(
            sys.executable, str(_HERE / "looker.py"), str(_HERE / "model" / "yolox_tiny"),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))},
        )  # fmt: skip
        if (await process.stdout.readline()).strip() != b"ready":
            raise OSError("the recognition program does not start")
        return process

    @callback
    def _sleep(self) -> None:
        """Give the memory back when nothing has moved for a while."""
        self._bedtime = None
        if not self._lock.locked():
            self._hass.async_create_background_task(self.stop(), "eseecloud_nvr eye")

    async def stop(self) -> None:
        """End the program."""
        async with self._lock:
            if self._bedtime:
                self._bedtime.cancel()
                self._bedtime = None
            await self._stop()

    async def _stop(self) -> None:
        process, self._process = self._process, None
        if process and process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()


def _low(find: dict[str, Any]) -> bool:
    """Return whether an unsure person is wider than tall, like an animal in the dark.

    Somebody cut off by the edge of the picture may be wide too, so that one is left alone.
    """
    if find["kind"] != PERSON or find["score"] >= CLEAR or find.get("shape", 0) < LOW:
        return False
    return min(find["box"][:2]) > 0.01 and max(find["box"][2:]) < 0.99


def _place(when: float, person: dict[str, Any]) -> tuple[float, float, float, float]:
    """Return when, where the feet are, and how sure it is."""
    left, _, right, bottom = person["box"]
    return when, (left + right) / 2, bottom, person["score"]


def _picture(data: bytes, found: dict[str, Any] | None) -> bytes:
    """Return a picture for a phone: the find with its surroundings, or the whole view."""
    image = Image.open(io.BytesIO(data)).convert("RGB")
    if found:
        left, top, right, bottom = (
            value * whole for value, whole in zip(found["box"], image.size * 2, strict=True)
        )
        draw = ImageDraw.Draw(image)
        edge = max(2, image.width // 500)
        draw.rectangle((left - edge, top - edge, right + edge, bottom + edge),
                       outline=(255, 170, 60), width=edge)  # fmt: skip
        ratio = image.height / image.width
        width = max((right - left) * 3, (bottom - top) * 2 / ratio, image.width * 0.4)
        width = min(width, image.width)
        x = min(max((left + right - width) / 2, 0), image.width - width)
        y = min(max((top + bottom - width * ratio) / 2, 0), image.height - width * ratio)
        image = image.crop((int(x), int(y), int(x + width), int(y + width * ratio)))
    image.thumbnail((1280, 1280))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=82)
    return out.getvalue()


class Stir:
    """Notices motion from the size of the encoded pictures of one camera."""

    def __init__(self) -> None:
        self._sizes: deque[float] = deque(maxlen=STIR_USUAL)  # the average of every second
        self._second = 0
        self._count = 0
        self._bytes = 0
        self.at = float("-inf")  # the last time something stirred
        self.times = 0

    @property
    def usual(self) -> float | None:
        """Return the size of a picture in which nothing moves."""
        return median(self._sizes) if len(self._sizes) >= STIR_LEAST else None

    def add(self, now: float, frame: Frame) -> bool:
        """Return True if something moved in the second that has just ended."""
        stirred = False
        if int(now) != self._second:
            if self._count > 2:
                size, usual = self._bytes / self._count, self.usual
                self._sizes.append(size)
                if stirred := usual is not None and size > usual * STIR_TIMES:
                    self.at = now
                    self.times += 1
            self._second, self._count, self._bytes = int(now), 0, 0
        if not frame.key:
            self._count += 1
            self._bytes += len(frame.data)
        return stirred


class Motion:
    """Asks the recorder every second, and looks at the pictures when something moves."""

    def __init__(self, coordinator: NvrCoordinator, detect: bool) -> None:
        self._nvr = coordinator
        self._hass = coordinator.hass
        self.eye = Eye(self._hass) if detect else None
        self.moving: dict[int, bool] = {}  # only cameras whose recorder reports motion
        self.seen: dict[int, Seen] = {}
        self._over: dict[int, float] = {}  # when the last motion ended
        self._looked: dict[int, float] = {}  # up to here the kept video was looked at
        self._looks: dict[int, asyncio.Task[None]] = {}
        self.stirs: dict[int, Stir] = {}
        self._found: dict[int, float] = {}  # when a person was told last
        self._early: dict[int, float] = {}  # the same, before the recorder said anything
        self._ready: dict[int, float] = {}  # not before this the next look because of a stir
        self._follow: dict[int, float] = {}  # until then the way of a person is noted
        self._still: dict[int, deque[dict[str, Any]]] = {}  # things that look like a person
        self._listeners: list[tuple[int, Callable[[], None]]] = []

    @callback
    def listen(self, channel: int, update: Callable[[], None]) -> Callable[[], None]:
        """Call `update` when something changes for the channel."""
        listener = (channel, update)
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _tell(self, channel: int) -> None:
        for wanted, update in tuple(self._listeners):
            if wanted == channel:
                update()

    async def first(self) -> None:
        """Find out which cameras report motion."""
        with suppress(NvrError):
            self.moving = dict.fromkeys(await self._nvr.client.moving(), False)

    async def watch(self) -> None:
        """Ask again and again."""
        failures = 0
        if self.eye:
            self._nvr.background(self.eye.install(), "install")
            self._nvr.background(self._nvr.memory.run(), "memory")
        while True:
            started = time.monotonic()
            try:
                self._update(await self._nvr.client.moving())
                failures = 0
            except NvrError:
                failures += 1
                if failures == MOTION_LOST_AFTER:
                    self._update({})
            pause = MOTION_INTERVAL if not failures else MOTION_ERROR_PAUSE
            await asyncio.sleep(max(started + pause - time.monotonic(), 0.1))

    @callback
    def _update(self, now: dict[int, bool]) -> None:
        for channel, before in tuple(self.moving.items()):
            moving = now.get(channel, False)
            if moving == before:
                continue
            self.moving[channel] = moving
            if not moving:
                self._over[channel] = time.monotonic()
            elif (
                self.eye
                and self.eye.usable
                and (
                    self._follows(channel)
                    or time.monotonic() > self._early.get(channel, float("-inf")) + STIR_EARLY
                )
            ):
                self._start(channel)
            self._tell(channel)

    @callback
    def _start(self, channel: int, own: bool = False) -> None:
        task = self._looks.get(channel)
        if task is None or task.done():
            job = self._trace(channel) if self._follows(channel) else self._look(channel, own)
            self._looks[channel] = self._nvr.background(job, "look")

    @callback
    def follow(self, channel: int, seconds: float) -> None:
        """Note for so long how people walk through the view of this camera."""
        self._follow[channel] = time.monotonic() + seconds

    def _follows(self, channel: int) -> bool:
        return self._follow.get(channel, 0.0) > time.monotonic()

    @callback
    def stir(self, channel: int, frame: Frame) -> None:
        """Take an encoded picture; look by ourselves if something moves and nobody told."""
        stir = self.stirs.setdefault(channel, Stir())
        now = time.monotonic()
        stir.add(now, frame)
        if (
            stir.at > self._looked.get(channel, float("-inf"))
            and stir.at > now - STIR_BREAK - 2
            and now > self._ready.get(channel, float("-inf"))
            and (
                self._follows(channel)
                or now > self._found.get(channel, float("-inf")) + STIR_REST
                and not self.moving.get(channel)
            )
            and self.eye
            and self.eye.usable
        ):
            self._start(channel, own=True)

    @callback
    def turned(self, channel: int) -> None:
        """Forget what stood where: the camera has been turned, that is not a motion."""
        now = time.monotonic()
        self._over[channel] = self._looked[channel] = now
        self._ready[channel] = max(self._ready.get(channel, 0.0), now + STIR_PAUSE)
        self._still.pop(channel, None)
        self.stirs.pop(channel, None)

    def _quiet_image(self, channel: int) -> bytes | None:
        """Return the view from before the motion, to leave out what always stands there."""
        last = self._nvr.images.last(channel)
        if last and last[1] > self._over.get(channel, float("-inf")) + QUIET_AFTER:
            return last[0]
        return None

    async def _look(self, channel: int, own: bool = False) -> None:
        """Look at pictures until a person is found or the motion is over.

        The recorder is slow to tell, and its new pictures can be 10 seconds old. So after each
        of these the last seconds of video are looked at too, but nothing twice.

        `own`: the recorder said nothing. Then the video is enough, and only a person is told.
        """
        started = time.monotonic()
        quiet, known = self._quiet_image(channel), []
        best: tuple[dict[str, Any], bytes] | None = None
        image: bytes | None = None
        found_at = 0.0
        told: str | None = None
        seen: list[dict[str, Any]] = []
        hint: dict[str, Any] | None = None
        near: tuple[dict[str, Any], bytes] | None = None  # hardly a person, but it was not there before
        lessons = self._nvr.lessons
        sure = {**SURE, PERSON: lessons.sure(channel)}
        maybe = lessons.maybe(channel)

        async def look_at(picture: bytes) -> bool:
            """Remember the best find so far. False: the recognition does not work."""
            nonlocal best, found_at, hint, known, near, quiet
            finds = await self.eye.look(picture)
            if finds is None:
                return False
            finds = [find for find in finds if not _low(find)]
            weak = [find for find in finds if find["kind"] == PERSON]
            finds = [find for find in finds if find["score"] >= min(sure[find["kind"]], maybe)]
            if finds and quiet:
                known, quiet = known + (await self.eye.look(quiet) or []), None
            finds = [find for find in finds if not any(_same(find, old) for old in known)]
            finds = [find for find in finds if not self._thing(channel, find)]
            for find in weak:
                if not hint or find["score"] > hint["score"]:
                    hint = find
                if any(_same(find, old) for old in known) or self._thing(channel, find):
                    continue
                if not near or find["score"] > near[0]["score"]:
                    near = find, picture
            limits = sure if self.moving.get(channel) else {**sure, PERSON: CLEAR}
            unsure = [find for find in finds if find["score"] < limits[find["kind"]]]
            people = [find for find in unsure if find["kind"] == PERSON]
            walkers = self._walkers(channel, people, seen)
            for find in finds:
                if find in unsure and find not in walkers:
                    continue
                rank = (-KINDS.index(find["kind"]), find["score"])
                if not best or rank > (-KINDS.index(best[0]["kind"]), best[0]["score"]):
                    found_at = found_at or time.monotonic()
                    best = (find, picture)
            return True

        if own:
            await asyncio.sleep(STIR_WAIT)
        while True:
            told_by_recorder = not own or self.moving.get(channel)
            if told_by_recorder and (fresh := await self._nvr.images.fetch(channel)):
                image = fresh
                if not await look_at(fresh):
                    break
            if not (best and best[0]["kind"] == PERSON):
                past = await self._nvr.memory.pictures(channel, self._looked.get(channel, 0.0))
                self._looked[channel] = past[0][0] if past else self._looked.get(channel, 0.0)
                if own and len(past) > 1 and not known:  # what stood there all the time
                    known = await self.eye.look(past.pop()[1]) or []
                for _, picture in past:
                    if not await look_at(picture) or best and best[0]["kind"] == PERSON:
                        break
            if best and best[0]["kind"] == PERSON:
                break
            now = time.monotonic()
            if best and image and told is None and now > found_at + DETECT_GRACE:
                told = best[0]["kind"]
                await self._announce(channel, best[0], best[1], hint)
            if own and not self.moving.get(channel):
                if now > self.stirs[channel].at + STIR_CALM or not self.eye.usable:
                    break
                await asyncio.sleep(STIR_PAUSE)
                continue
            if not self.moving.get(channel) and now > started + DETECT_LEAST:
                break
            await asyncio.sleep(DETECT_PAUSE if now < started + DETECT_BRISK else DETECT_SLOW_PAUSE)
        if own and image is None and not (best and best[0]["kind"] == PERSON):
            best = None
        if best and best[0]["kind"] != told:
            await self._announce(channel, best[0], best[1], hint)
        elif not best and image and self.eye.usable:
            await self._announce(channel, None, image, hint)
        elif near and self._nvr.album.wants_near(channel):  # not told, but one can look at it
            picture = await self._hass.async_add_executor_job(_picture, near[1], None)
            self._nvr.background(
                self._nvr.album.add(
                    channel, Seen(NOTHING, 0.0, dt_util.utcnow(), picture, None, near[0]), False
                ),
                "album",
            )
        if own:
            self._ready[channel] = time.monotonic() + STIR_BREAK
            if best and image is None:
                self._early[channel] = time.monotonic()

    def _thing(self, channel: int, find: dict[str, Any]) -> bool:
        """Return whether this is one of the things that were taken for a person before."""
        still = self._still.get(channel, ())
        return find["score"] < CLEAR and (
            any(_same(find, thing) for thing in still) or self._nvr.lessons.thing(channel, find)
        )

    def _walkers(
        self,
        channel: int,
        unsure: list[dict[str, Any]],
        seen: list[dict[str, Any]],
        certain: bool = False,
    ) -> list[dict[str, Any]]:
        """Return the unsure people who are elsewhere than in an earlier picture.

        What stays at its place is a thing, and is remembered as one.
        `certain`: a person is there for sure, so it may also be that person standing.
        """
        new = [find for find in unsure if not self._thing(channel, find)]
        if not certain:
            stay = [find for find in new if any(_same(find, old) for old in seen)]
            self._still.setdefault(channel, deque(maxlen=20)).extend(stay)
            new = [find for find in new if find not in stay]
        walkers = new if seen or certain else []
        seen.extend(new)
        return walkers

    async def _trace(self, channel: int) -> None:
        """Note where a person walks, from the kept video, until nobody is in sight."""
        started = last = time.monotonic()
        way: list[tuple[float, float, float, float]] = []  # when, where the feet are, how sure
        best: tuple[dict[str, Any], bytes] | None = None
        told = False
        seen: list[dict[str, Any]] = []
        first: list[tuple[float, dict[str, Any]]] = []  # perhaps the way began here
        maybe = self._nvr.lessons.maybe(channel)
        await asyncio.sleep(STIR_WAIT)
        while True:
            past = await self._nvr.memory.pictures(channel, self._looked.get(channel, 0.0))
            for when, picture in reversed(past):
                self._looked[channel] = when
                if (finds := await self.eye.look(picture)) is None:
                    return
                people = [f for f in finds if f["kind"] == PERSON and f["score"] >= maybe]
                people = [find for find in people if not _low(find)]
                sure = [find for find in people if find["score"] >= CLEAR]
                walkers = sure or self._walkers(channel, people, seen, certain=bool(way))
                if not walkers:
                    first = [(when, find) for find in people if find in seen][:1] or first
                    continue
                for then, find in first:
                    if when - then < TRACE_PAUSE and not self._thing(channel, find):
                        way.append(_place(then, find))
                first = []
                person = max(walkers, key=lambda find: find["score"])
                way.append(_place(when, person))
                last = time.monotonic()
                if not best or person["score"] > best[0]["score"]:
                    best = (person, picture)
            if best and not told:
                told = True
                await self._announce(channel, *best)
            now = time.monotonic()
            if now > last + TRACE_QUIET or now > started + TRACE_MOST:
                break
            await asyncio.sleep(TRACE_PAUSE)
        self._ready[channel] = time.monotonic()
        if len(way) >= TRACE_LEAST:
            places = [[round(value, 3) for value in place[1:]] for place in way]
            self._hass.bus.async_fire(
                EVENT_PATH,
                {
                    "channel": channel + 1,
                    "from": places[0][:2],
                    "to": places[-1][:2],
                    "seconds": round(way[-1][0] - way[0][0], 1),
                    "way": places,
                },
            )

    async def _announce(
        self,
        channel: int,
        find: dict[str, Any] | None,
        image: bytes,
        hint: dict[str, Any] | None = None,
    ) -> None:
        picture = await self._hass.async_add_executor_job(_picture, image, find)
        self.seen[channel] = Seen(
            find["kind"] if find else NOTHING,
            find["score"] if find else 0.0,
            dt_util.utcnow(),
            picture,
            find,
            hint,
        )
        if find and find["kind"] == PERSON:
            self._found[channel] = time.monotonic()
        _LOGGER.debug("Channel %s: %s", channel + 1, find or NOTHING)
        self._tell(channel)

    async def stop(self) -> None:
        """End the recognition program."""
        if self.eye:
            await self.eye.stop()
