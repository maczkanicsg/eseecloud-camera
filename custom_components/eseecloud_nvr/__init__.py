"""Eseecloud / Juan (Hiseeu, Jooan and other brands) recorders in Home Assistant, locally."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import CARD_URL, DOMAIN, MANUFACTURER, VERSION
from .coordinator import NvrCoordinator, NvrEntry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.CAMERA]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Offer the dashboard card. It needs no separate download or resource entry."""
    card = Path(__file__).parent / "frontend" / "eseecloud-kamera-kartya.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), True)])
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: NvrEntry) -> bool:
    """Set up one recorder."""
    coordinator = NvrCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, coordinator.info.device_id)},
        manufacturer=MANUFACTURER,
        model=coordinator.info.model,
        name=entry.title,
        sw_version=coordinator.info.firmware,
        configuration_url=f"http://{entry.data[CONF_HOST]}",
    )
    coordinator.nvr_device_id = device.id
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_changed))
    return True


async def _async_options_changed(hass: HomeAssistant, entry: NvrEntry) -> None:
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: NvrEntry) -> bool:
    """Unload one recorder."""
    await entry.runtime_data.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: NvrEntry, device: dr.DeviceEntry
) -> bool:
    """Allow deleting a camera that is no longer paired with the recorder."""
    coordinator = entry.runtime_data
    used = {(DOMAIN, coordinator.info.device_id)} | {
        (DOMAIN, f"{coordinator.info.device_id}_{camera.channel}")
        for camera in coordinator.data.cameras
    }
    return not device.identifiers & used
