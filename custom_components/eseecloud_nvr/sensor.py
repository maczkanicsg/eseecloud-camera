"""Whether the phones are told now, and if not, why."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .alerts import STATES, Alerts
from .const import DOMAIN, MUTE_MOST
from .coordinator import NvrCoordinator, NvrEntry

PARALLEL_UPDATES = 0
MESSAGE = {vol.Optional("message"): cv.string}


async def async_setup_entry(
    hass: HomeAssistant, entry: NvrEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the state of the alerts, if they are wanted."""
    actions = entity_platform.async_get_current_platform()
    actions.async_register_entity_service(
        "mute",
        {
            vol.Required("minutes"): vol.All(vol.Coerce(float), vol.Range(1, MUTE_MOST)),
            **MESSAGE,
        },
        "async_mute",
    )
    actions.async_register_entity_service("unmute", MESSAGE, "async_unmute")
    if alerts := entry.runtime_data.alerts:
        async_add_entities([AlertState(entry.runtime_data, alerts)])


class AlertState(CoordinatorEntity[NvrCoordinator], SensorEntity):
    """Active, muted, or silent because somebody is at home."""

    _attr_has_entity_name = True
    _attr_translation_key = "alerts"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATES

    def __init__(self, nvr: NvrCoordinator, alerts: Alerts) -> None:
        super().__init__(nvr)
        self._alerts = alerts
        self._attr_unique_id = f"{nvr.info.device_id}_alerts"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, nvr.info.device_id)})

    async def async_added_to_hass(self) -> None:
        """Follow the alerts."""
        await super().async_added_to_hass()
        self.async_on_remove(self._alerts.listen(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        """Return False if nothing can be told: no recorder, or the recognition does not work."""
        eye = self.coordinator.motion.eye
        return super().available and bool(eye and eye.usable)

    @property
    def native_value(self) -> str:
        """Return the state."""
        return self._alerts.state

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return until when it is muted, and who is at home."""
        until = self._alerts.until
        return {
            "until": until.isoformat(timespec="seconds") if until else None,
            "at_home": self._alerts.at_home,
        }

    async def async_mute(self, minutes: float, message: str | None = None) -> None:
        """Be silent for so long."""
        await self._alerts.mute(minutes, message)

    async def async_unmute(self, message: str | None = None) -> None:
        """Tell again."""
        await self._alerts.unmute(message)
