"""Tells the chosen phones who is at the house, unless somebody is at home or it is muted."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_HOME, STATE_ON, Platform
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import (
    async_track_point_in_time,
    async_track_state_change_event,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from voluptuous import Invalid

from .const import (
    ALERT_LEFT,
    ALERT_PAUSE,
    ANIMAL,
    DOMAIN,
    KINDS_TOLD,
    MUTE_HOURS,
    NOTHING,
    OPT_ALERTS,
    OPT_CAMERAS,
    OPT_INDOOR,
    OPT_KINDS,
    OPT_OPEN,
    OPT_PHONES,
    OPT_PRESENCE,
    OPT_UNKNOWN,
    PERSON,
)
from .words import words

if TYPE_CHECKING:
    from .coordinator import NvrCoordinator

_LOGGER = logging.getLogger(__name__)
MOBILE_APP = "mobile_app"
ACTIVE, MUTED, HOME = "active", "muted", "home"
STATES = [ACTIVE, MUTED, HOME]
PRESSED = "mobile_app_notification_action"
UNMUTE = "UNMUTE"


def alerts_wanted(options: dict[str, Any]) -> bool:
    """Return whether alerts are switched on."""
    return bool(options.get(OPT_ALERTS))


def store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, float]]:
    """Return where it is kept how long it is muted."""
    return Store(hass, 1, f"{DOMAIN}.alerts.{entry_id}")


def _occupied(entity_id: str, state: str) -> bool:
    """Return whether this person, phone, car, switch or zone says that somebody is there."""
    if entity_id.startswith("zone."):
        return state.isdecimal() and int(state) > 0
    return state in (STATE_HOME, STATE_ON)


def _service(hass: HomeAssistant, phone: str) -> str | None:
    """Return the name of the action that notifies this phone."""
    if MOBILE_APP not in hass.config.components:
        return None
    # not at the top: without phones it does not have to be there
    from homeassistant.components.mobile_app.util import (  # noqa: PLC0415
        get_notify_service,
        webhook_id_from_device_id,
    )

    webhook = webhook_id_from_device_id(hass, phone)
    return get_notify_service(hass, webhook) if webhook else None


class Alerts:
    """The alerts of one recorder. One mute counts for everybody who gets them."""

    def __init__(self, nvr: NvrCoordinator) -> None:
        self._nvr = nvr
        self._hass = nvr.hass
        options = nvr.config_entry.options
        self._phones: list[str] = options.get(OPT_PHONES, [])
        self._presence: list[str] = options.get(OPT_PRESENCE, [])
        self._kinds: list[str] = options.get(OPT_KINDS, KINDS_TOLD)
        self._cameras: list[str] = options.get(OPT_CAMERAS, [])  # empty: all
        self._indoor: list[str] = options.get(OPT_INDOOR, [])
        self._open: str = options.get(OPT_OPEN, "")
        self._unknown: bool = options.get(OPT_UNKNOWN, True)
        self._words = words(self._hass.config.language)
        self._store = store(self._hass, nvr.config_entry.entry_id)
        self._prefix = f"ESEECLOUD_{nvr.config_entry.entry_id}_".upper()
        self._until: datetime | None = None
        self._timer: CALLBACK_TYPE | None = None
        self._last: dict[tuple[int, str], float] = {}  # when it was told
        self._handled: dict[int, datetime] = {}
        self._somebody = False
        self._left = float("-inf")
        self._listeners: list[Callable[[], None]] = []

    async def start(self) -> list[CALLBACK_TYPE]:
        """Begin; returns what ends it."""
        kept = (await self._store.async_load() or {}).get("until", 0)
        if kept > dt_util.utcnow().timestamp():
            self._set(dt_util.utc_from_timestamp(kept))
        self._somebody = bool(self.at_home)
        ends: list[CALLBACK_TYPE] = [
            self._nvr.motion.listen(camera.channel, lambda ch=camera.channel: self._seen(ch))
            for camera in self._nvr.motion_cameras()
        ]
        ends.append(self._hass.bus.async_listen(PRESSED, self._pressed))
        if self._presence:
            ends.append(
                async_track_state_change_event(self._hass, self._presence, self._presence_changed)
            )
        ends.append(self._stop_timer)
        return ends

    @callback
    def listen(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `update` when the state changes."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def _tell_state(self) -> None:
        for update in tuple(self._listeners):
            update()

    @property
    def at_home(self) -> list[str]:
        """Return the names of those who are there. Who is unknown does not count as there."""
        return [
            state.name
            for entity_id in self._presence
            if (state := self._hass.states.get(entity_id)) and _occupied(entity_id, state.state)
        ]

    @property
    def until(self) -> datetime | None:
        """Return until when it is muted."""
        return self._until

    @property
    def state(self) -> str:
        """Return why it is silent, or that it is not."""
        return MUTED if self._until else HOME if self.at_home else ACTIVE

    @callback
    def _presence_changed(self, _: Event) -> None:
        somebody = bool(self.at_home)
        if self._somebody and not somebody:
            self._left = time.monotonic()  # the last one may still be on the way out
        self._somebody = somebody
        self._tell_state()

    async def mute(self, minutes: float, message: str | None = None) -> None:
        """Be silent for so long."""
        await self._change(dt_util.utcnow() + timedelta(minutes=minutes))
        until = dt_util.as_local(self._until).strftime("%H:%M") if self._until else ""
        self._send(
            self._words["muted"].format(time=until),
            message or self._words["everybody"],
            tag="state",
            level="passive",
            actions=[{"action": self._prefix + UNMUTE, "title": self._words["unmute"]}],
        )

    async def unmute(self, message: str | None = None) -> None:
        """Tell again."""
        was = self._until
        await self._change(None)
        if was:
            self._send(
                self._words["unmuted"],
                message or self._words["everybody"],
                tag="state",
                level="passive",
            )

    async def _change(self, until: datetime | None) -> None:
        self._set(until)
        self._tell_state()
        await self._store.async_save({"until": until.timestamp() if until else 0})

    @callback
    def _set(self, until: datetime | None) -> None:
        self._stop_timer()
        self._until = until
        if until:
            self._timer = async_track_point_in_time(self._hass, self._over, until)

    @callback
    def _over(self, _: datetime) -> None:
        self._timer = self._until = None
        self._tell_state()

    @callback
    def _stop_timer(self) -> None:
        if self._timer:
            self._timer()
            self._timer = None

    async def _pressed(self, event: Event) -> None:
        """Somebody pressed a button of a notification."""
        action = str(event.data.get("action", "")).upper()
        if not action.startswith(self._prefix):
            return
        what = action.removeprefix(self._prefix)
        if what == UNMUTE:
            await self.unmute()
        for hours in MUTE_HOURS:
            if what == f"MUTE_{hours}":
                await self.mute(hours * 60)

    @callback
    def _seen(self, channel: int) -> None:
        """Something changed for a camera; tell it if it is news and wanted."""
        seen = self._nvr.motion.seen.get(channel)
        if not seen or self._handled.get(channel) == seen.at:
            return
        self._handled[channel] = seen.at
        # perhaps a person was not recognised: tell it quietly
        quiet = seen.kind not in self._kinds
        told = self._wanted(channel, seen.kind, quiet)
        if told or self._nvr.album.everything:
            self._nvr.background(self._nvr.album.add(channel, seen, told), "album")
        if told:
            self._alert(channel, seen.kind, seen.at, quiet)

    def _wanted(self, channel: int, kind: str, quiet: bool) -> bool:
        """Return whether to tell this now, and remember that it is told."""
        number = str(channel + 1)
        if quiet and not (self._unknown and kind in (NOTHING, ANIMAL)):
            return False
        if self._cameras and number not in self._cameras:
            return False
        if kind not in (PERSON, NOTHING) and number in self._indoor:
            return False
        now = time.monotonic()
        if self.state != ACTIVE or now < self._left + ALERT_LEFT:
            return False
        for before in {PERSON, kind}:  # after a person, the car of that person is no news
            if now < self._last.get((channel, before), float("-inf")) + ALERT_PAUSE[before]:
                return False
        self._last[channel, kind] = now
        return True

    @callback
    def _alert(self, channel: int, kind: str, at: datetime, quiet: bool) -> None:
        w = self._words
        text = dt_util.as_local(at).strftime("%H:%M")
        if quiet:
            text = f"{text}. {w['like_animal' if kind == ANIMAL else 'unsure']}"
        if self._presence:
            text = f"{text}. {w['nobody']}".replace("..", ".")
        self._send(
            f"{w['motion' if quiet else kind]}: {self._camera_name(channel)}",
            text,
            tag=f"{channel + 1}_quiet" if quiet else str(channel + 1),
            level="passive" if quiet else "time-sensitive" if kind == PERSON else "active",
            image=self._entity(Platform.IMAGE, f"{channel}_last_motion"),
            camera=self._entity(Platform.CAMERA, str(channel)),
            actions=[
                {"action": f"{self._prefix}MUTE_{hours}", "title": w[f"mute_{hours}"]}
                for hours in MUTE_HOURS
            ],
        )

    def _entity(self, domain: Platform, end: str) -> str | None:
        return er.async_get(self._hass).async_get_entity_id(
            domain, DOMAIN, f"{self._nvr.info.device_id}_{end}"
        )

    def _camera_name(self, channel: int) -> str:
        wanted = (DOMAIN, f"{self._nvr.info.device_id}_{channel}")
        for device in dr.async_entries_for_config_entry(
            dr.async_get(self._hass), self._nvr.config_entry.entry_id
        ):
            if wanted in device.identifiers:
                return device.name_by_user or device.name or str(channel + 1)
        return str(channel + 1)

    @callback
    def _send(
        self,
        title: str,
        text: str,
        *,
        tag: str,
        level: str,
        image: str | None = None,
        camera: str | None = None,
        actions: list[dict[str, str]] | None = None,
    ) -> None:
        where = self._open or (f"/?more-info-entity-id={camera}" if camera else "")
        urgent = level != "passive"
        data: dict[str, Any] = {
            "tag": f"{DOMAIN}_{self._nvr.config_entry.entry_id}_{tag}",
            "group": DOMAIN,
            "push": {"interruption-level": level},
            # the same for Android
            "channel": "EseeCloud Camera" if urgent else "EseeCloud Camera, info",
            "importance": "high" if urgent else "low",
        }
        if urgent:
            data |= {"ttl": 0, "priority": "high"}
        if where:
            data |= {"url": where, "clickAction": where}
        if image:
            data["image"] = f"/api/image_proxy/{image}"
        if actions:
            data["actions"] = actions
        for phone in self._phones:
            self._nvr.background(self._notify(phone, title, text, data), "alert")

    async def _notify(self, phone: str, title: str, text: str, data: dict[str, Any]) -> None:
        """Send to one phone; the others get theirs even if this one fails."""
        service = _service(self._hass, phone)
        if not service:
            _LOGGER.warning("One of the chosen phones can no longer be notified; see the options")
            return
        try:
            await self._hass.services.async_call(
                "notify", service, {"title": title, "message": text, "data": data}, blocking=True
            )
        except (HomeAssistantError, Invalid) as err:
            _LOGGER.warning("A phone could not be notified: %s", err)
