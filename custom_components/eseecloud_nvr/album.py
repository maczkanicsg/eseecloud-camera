"""Keeps the pictures of the alerts, or of all motions, for some days, on this machine only."""

from __future__ import annotations

import time
import io
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from PIL import Image

from .const import (
    ALBUM_MOST,
    ALBUM_NEAR,
    ALBUM_SMALL,
    DOMAIN,
    KEEP_USUAL,
    OPT_KEEP,
    OPT_KEEP_ALL,
)

if TYPE_CHECKING:
    from .coordinator import NvrCoordinator
    from .motion import Seen

_LOGGER = logging.getLogger(__name__)
TIDY = timedelta(hours=1)


def folder(hass: HomeAssistant, entry_id: str) -> Path:
    """Return where the pictures are: in the cache, which is left out of backups."""
    return Path(hass.config.cache_path(DOMAIN, entry_id))


def _write(where: Path, name: str, picture: bytes) -> None:
    where.mkdir(parents=True, exist_ok=True)
    small = Image.open(io.BytesIO(picture))
    small.thumbnail((ALBUM_SMALL, ALBUM_SMALL))
    out = io.BytesIO()
    small.save(out, "JPEG", quality=75)
    (where / f"{name}.jpg").write_bytes(picture)
    (where / f"{name}_small.jpg").write_bytes(out.getvalue())


def _remove(where: Path, names: list[str]) -> None:
    for name in names:
        for file in (f"{name}.jpg", f"{name}_small.jpg"):
            (where / file).unlink(missing_ok=True)


def _compare(where: Path, known: set[str]) -> set[str]:
    """Delete what nobody knows any more; return the pictures that are there."""
    if not where.is_dir():
        return set()
    for file in where.glob("*.jpg"):
        if file.stem.removesuffix("_small") not in known:
            file.unlink(missing_ok=True)
    return {name for name in known if (where / f"{name}.jpg").is_file()}


def remove_all(where: Path) -> None:
    """Delete all pictures of a recorder."""
    _compare(where, set())
    if where.is_dir() and not any(where.iterdir()):
        where.rmdir()


class Album:
    """The pictures of one recorder, the newest last."""

    def __init__(self, nvr: NvrCoordinator) -> None:
        self._nvr = nvr
        self._hass = nvr.hass
        entry = nvr.config_entry
        self.days = int(entry.options.get(OPT_KEEP, KEEP_USUAL))
        # also while it is silent, because somebody is at home for example
        self.everything = bool(self.days and entry.options.get(OPT_KEEP_ALL, False))
        self._near: dict[int, float] = {}
        self._handled: dict[int, datetime] = {}
        self._where = folder(self._hass, entry.entry_id)
        self._store: Store[dict[str, Any]] = album_store(self._hass, entry.entry_id)
        self._pictures: dict[str, dict[str, Any]] = {}

    async def start(self) -> CALLBACK_TYPE:
        """Read what is there; returns what ends the tidying."""
        kept = (await self._store.async_load() or {}).get("pictures", [])
        there = await self._hass.async_add_executor_job(
            _compare, self._where, {picture["id"] for picture in kept}
        )
        self._pictures = {p["id"]: p for p in kept if p["id"] in there}
        await self.tidy()
        return async_track_time_interval(self._hass, self.tidy, TIDY)

    @callback
    def listen(self) -> list[CALLBACK_TYPE]:
        """Keep everything without the help of the alerts; returns what ends it."""
        if not self.everything or self._nvr.alerts:
            return []

        @callback
        def seen(channel: int) -> None:
            what = self._nvr.motion.seen.get(channel)
            if what and self._handled.get(channel) != what.at:
                self._handled[channel] = what.at
                self._nvr.background(self.add(channel, what, False), "album")

        return [
            self._nvr.motion.listen(camera.channel, lambda ch=camera.channel: seen(ch))
            for camera in self._nvr.motion_cameras()
        ]

    @callback
    def wants_near(self, channel: int) -> bool:
        """Return whether to keep a picture on which somebody was nearly recognised."""
        now = time.monotonic()
        if not self.everything or now < self._near.get(channel, float("-inf")) + ALBUM_NEAR:
            return False
        self._near[channel] = now
        return True

    async def tidy(self, _: datetime | None = None) -> None:
        """Delete what is too old, or too much."""
        oldest = dt_util.utcnow().timestamp() - self.days * 86400
        gone = [name for name, p in self._pictures.items() if p["at"] <= oldest]
        gone += [name for name in self._pictures if name not in gone][:-ALBUM_MOST]
        if not gone:
            return
        for name in gone:
            del self._pictures[name]
        await self._hass.async_add_executor_job(_remove, self._where, gone)
        await self._keep()

    async def _keep(self) -> None:
        await self._store.async_save({"pictures": list(self._pictures.values())})

    async def add(self, channel: int, seen: Seen, told: bool) -> None:
        """Keep a picture."""
        if not self.days:
            return
        name = f"{int(seen.at.timestamp() * 1000)}-{channel + 1}"
        try:
            await self._hass.async_add_executor_job(_write, self._where, name, seen.image)
        except OSError as err:
            _LOGGER.warning("The picture of an alert could not be saved: %s", err)
            return
        self._pictures[name] = {
            "id": name,
            "channel": channel,
            "at": seen.at.timestamp(),
            "kind": seen.kind,
            "score": seen.score,
            "find": seen.find,
            "hint": seen.hint,
            "view": self._nvr.lessons.view(channel),
            "told": told,
        }
        await self.tidy()
        await self._keep()

    @callback
    def all(self) -> list[dict[str, Any]]:
        """Return what is known about the pictures, the newest last."""
        return list(self._pictures.values())

    @callback
    def get(self, name: str) -> dict[str, Any] | None:
        """Return what is known about one picture."""
        return self._pictures.get(name)

    async def read(self, name: str, small: bool) -> bytes | None:
        """Return the picture itself."""
        if name not in self._pictures:
            return None
        file = self._where / (f"{name}_small.jpg" if small else f"{name}.jpg")
        try:
            return await self._hass.async_add_executor_job(file.read_bytes)
        except OSError:
            return None


def album_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return where the list of the pictures is kept."""
    return Store(hass, 1, f"{DOMAIN}.album.{entry_id}")
