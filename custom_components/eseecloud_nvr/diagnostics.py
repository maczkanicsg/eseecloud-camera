"""Diagnostics without addresses, passwords or ids."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION
from .coordinator import NvrEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: NvrEntry
) -> dict[str, Any]:
    """Return what is needed to find a fault."""
    nvr = entry.runtime_data
    return {
        "version": VERSION,
        "options": dict(entry.options),
        "recorder": {
            "model": nvr.info.model,
            "firmware": nvr.info.firmware,
            "max_channels": nvr.info.max_channels,
        },
        "last_poll_ok": nvr.last_update_success,
        "last_image_error": nvr.images.last_error,
        "cameras": [
            {
                "channel": camera.channel + 1,
                "model": camera.model,
                "firmware": camera.firmware,
                "online": nvr.data.online.get(camera.channel),
                "image_age": round(age) if (age := nvr.images.age(camera.channel)) < 1e9 else None,
            }
            for camera in nvr.data.cameras
        ],
    }
