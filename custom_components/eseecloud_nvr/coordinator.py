"""Keeps track of the recorder and its cameras."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from dataclasses import dataclass

from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .alerts import Alerts, alerts_wanted
from .const import (
    CONF_DEVICE_ID,
    CONF_HTTP_PORT,
    CONF_KP2P_PORT,
    DEFAULT_HTTP_PORT,
    DEFAULT_KP2P_PORT,
    DEFAULT_USERNAME,
    DOMAIN,
    IMAGE_IDLE_REFRESH,
    OPT_DETECT,
    OPT_H264,
    OPT_IMAGE_QUALITY,
    OPT_LIVE_QUALITY,
    POLL_INTERVAL,
    QUALITY_HD,
    QUALITY_SD,
    STREAM_IDS,
)
from .kp2p import LiveStream
from .motion import Motion
from .netsdk import (
    CameraInfo,
    NetsdkClient,
    NvrAuthError,
    NvrConnectionError,
    NvrError,
    NvrInfo,
)
from .scan import async_find_recorders
from .turn import Turner
from .video import Images, LiveBridge, Memory

_LOGGER = logging.getLogger(__name__)
RELOCATE_AFTER = 6  # failed polls

type NvrEntry = ConfigEntry[NvrCoordinator]


@dataclass(slots=True)
class NvrData:
    """What one poll returns."""

    cameras: tuple[CameraInfo, ...]
    online: dict[int, bool]


def client_for(hass: HomeAssistant, data: dict, host: str | None = None) -> NetsdkClient:
    """Return an API client for the stored settings."""
    return NetsdkClient(
        async_get_clientsession(hass),
        host or data[CONF_HOST],
        data.get(CONF_HTTP_PORT, DEFAULT_HTTP_PORT),
        data.get(CONF_USERNAME, DEFAULT_USERNAME),
        data[CONF_PASSWORD],
    )


async def async_is_same_recorder(hass: HomeAssistant, entry: ConfigEntry, host: str) -> bool:
    """Return True if the recorder of this entry answers at another address."""
    try:
        info = await client_for(hass, dict(entry.data), host).info()
    except NvrError:
        return False
    return info.device_id == entry.data[CONF_DEVICE_ID]


class NvrCoordinator(DataUpdateCoordinator[NvrData]):
    """Polls the recorder and owns its images and live videos."""

    config_entry: NvrEntry
    info: NvrInfo
    nvr_device_id: str  # in Home Assistant's device registry

    def __init__(self, hass: HomeAssistant, entry: NvrEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=POLL_INTERVAL
        )
        self.client = client_for(hass, dict(entry.data))
        self._failures = 0
        self._bridges: dict[int, LiveBridge] = {}
        self._known: frozenset[int] | None = None
        self._ffmpeg = get_ffmpeg_manager(hass).binary
        self.images = Images(
            self._ffmpeg,
            self._connection,
            lambda job, name: entry.async_create_background_task(hass, job, name),
            self._quality(OPT_IMAGE_QUALITY, QUALITY_HD),
        )
        self.motion = Motion(self, entry.options.get(OPT_DETECT, True))
        self.alerts = Alerts(self) if self.motion.eye and alerts_wanted(entry.options) else None
        self.memory = Memory(
            self._ffmpeg,
            self._connection,
            lambda: self.motion.moving,
            lambda channel, frame: self.motion.stir(channel, frame),
        )

        self.turner = Turner(hass, entry.entry_id, self._connection, self._turned)

    def _turned(self, channel: int) -> None:
        """The camera looks elsewhere: what was seen before does not count, a new image does."""
        self.motion.turned(channel)
        self.images.refresh(channel, preview=True)
        self.images.refresh(channel)

    def background[T](self, job: Coroutine[None, None, T], name: str) -> asyncio.Task[T]:
        """Run a job that ends with the integration."""
        return self.config_entry.async_create_background_task(
            self.hass, job, f"eseecloud_nvr {name}"
        )

    def motion_cameras(self) -> list[CameraInfo]:
        """Return the cameras whose motion is known."""
        return [camera for camera in self.data.cameras if camera.channel in self.motion.moving]

    def _quality(self, option: str, default: str) -> int:
        return STREAM_IDS[self.config_entry.options.get(option, default)]

    def _connection(self, channel: int | None = None, stream: int = 0) -> LiveStream:
        data = self.config_entry.data
        return LiveStream(
            async_get_clientsession(self.hass),
            data[CONF_HOST],
            data.get(CONF_KP2P_PORT, DEFAULT_KP2P_PORT),
            data.get(CONF_USERNAME, DEFAULT_USERNAME),
            data[CONF_PASSWORD],
            channel,
            stream,
        )

    async def async_live_url(self, channel: int) -> str:
        """Return the local address of a camera's live video."""
        if channel not in self._bridges:
            self._bridges[channel] = LiveBridge(
                self._ffmpeg,
                lambda ch: self._connection(ch, self._quality(OPT_LIVE_QUALITY, QUALITY_SD)),
                channel,
                self.config_entry.options.get(OPT_H264, True),
            )
        return await self._bridges[channel].url()

    async def async_stop(self) -> None:
        """Stop all live videos and the recognition."""
        await self.motion.stop()
        for bridge in tuple(self._bridges.values()):
            await bridge.stop()
        self._bridges.clear()

    async def _async_setup(self) -> None:
        entry = self.config_entry
        try:
            self.info = await self.client.info()
        except NvrAuthError as err:
            raise ConfigEntryAuthFailed("password rejected") from err
        except NvrConnectionError as err:
            await self._async_relocate()
            raise ConfigEntryNotReady(str(err)) from err
        except NvrError as err:
            raise ConfigEntryNotReady(str(err)) from err
        await self.turner.load()
        if self.info.device_id != entry.data[CONF_DEVICE_ID]:
            await self._async_relocate()
            raise ConfigEntryNotReady("another recorder answers at this address")

    async def _async_update_data(self) -> NvrData:
        try:
            data = NvrData(await self.client.cameras(), await self.client.online())
        except NvrAuthError as err:
            raise ConfigEntryAuthFailed("password rejected") from err
        except NvrError as err:
            self._failures += 1
            if self._failures % RELOCATE_AFTER == 0:
                self.config_entry.async_create_background_task(
                    self.hass, self._async_relocate(), "eseecloud_nvr relocate"
                )
            raise UpdateFailed(str(err)) from err
        self._failures = 0
        channels = frozenset(camera.channel for camera in data.cameras)
        if self._known is None:
            self._known = channels
        elif channels != self._known and channels:
            _LOGGER.info("The cameras of the recorder changed, reloading")
            self._known = channels
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
        self._refresh_old(data)
        return data

    def _refresh_old(self, data: NvrData) -> None:
        """Without viewers the images are renewed now and then, so there is always one to show."""
        online = [c.channel for c in data.cameras if data.online.get(c.channel)]
        if any(self.images.age(channel) > IMAGE_IDLE_REFRESH for channel in online):
            for channel in online:
                self.images.refresh(channel)

    async def _async_relocate(self) -> None:
        """The router may have given the recorder a new address: look for it."""
        entry = self.config_entry
        for host in await async_find_recorders(self.hass):
            if host != entry.data[CONF_HOST] and await async_is_same_recorder(
                self.hass, entry, host
            ):
                _LOGGER.info("The recorder moved to a new address")
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_HOST: host}
                )
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return
