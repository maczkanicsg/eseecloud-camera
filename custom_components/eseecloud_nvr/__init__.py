"""EseeCloud / Juan (Hiseeu, Jooan and other brands) recorders in Home Assistant, locally."""

from __future__ import annotations

from pathlib import Path

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from . import api
from .album import album_store, folder, remove_all
from .alerts import store
from .const import CARD_URL, DOMAIN, FOLLOW_MOST, MANUFACTURER, SERVICE_FOLLOW, VERSION
from .coordinator import NvrCoordinator, NvrEntry
from .lessons import Lessons
from .turn import Turner

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.CAMERA,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.SENSOR,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Offer the dashboard card. It needs no separate download or resource entry."""
    card = Path(__file__).parent / "frontend" / "eseecloud-camera-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), True)])
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    api.register(hass)

    async def follow(call: ServiceCall) -> None:
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            nvr: NvrCoordinator = entry.runtime_data
            if call.data["channel"] - 1 in nvr.motion.moving:
                nvr.motion.follow(call.data["channel"] - 1, call.data["seconds"])

    hass.services.async_register(
        DOMAIN,
        SERVICE_FOLLOW,
        follow,
        vol.Schema(
            {
                vol.Required("channel"): cv.positive_int,
                vol.Required("seconds"): vol.All(vol.Coerce(int), vol.Range(0, FOLLOW_MOST)),
            }
        ),
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: NvrEntry) -> bool:
    """Set up one recorder."""
    coordinator = NvrCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    await coordinator.motion.first()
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
    gone = set() if coordinator.motion.eye else {Platform.EVENT, Platform.IMAGE}
    if not coordinator.alerts:
        gone.add(Platform.SENSOR)
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain in gone:  # switched off: its entities go as well
            registry.async_remove(entity.entity_id)
    entry.async_on_unload(await coordinator.album.start())
    for end in coordinator.album.listen():
        entry.async_on_unload(end)
    if coordinator.alerts:
        for end in await coordinator.alerts.start():
            entry.async_on_unload(end)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if coordinator.motion.moving:
        coordinator.background(coordinator.motion.watch(), "motion")
    entry.async_on_unload(entry.add_update_listener(_async_options_changed))
    return True


async def _async_options_changed(hass: HomeAssistant, entry: NvrEntry) -> None:
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: NvrEntry) -> bool:
    """Unload one recorder."""
    await entry.runtime_data.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: NvrEntry) -> None:
    """Forget what was saved for the recorder."""
    await store(hass, entry.entry_id).async_remove()
    await Turner(hass, entry.entry_id, None, None, None).forget()
    await Lessons(hass, entry.entry_id).forget()
    await album_store(hass, entry.entry_id).async_remove()
    await hass.async_add_executor_job(remove_all, folder(hass, entry.entry_id))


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
