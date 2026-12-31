"""Diagnostics without addresses, passwords or ids."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.core import HomeAssistant

from .const import OPT_OPEN, OPT_PHONES, OPT_PRESENCE, VERSION
from .coordinator import NvrCoordinator, NvrEntry

PRIVATE = {OPT_PHONES, OPT_PRESENCE, OPT_OPEN}


async def _recognition(nvr: NvrCoordinator) -> dict[str, Any] | None:
    """Try the recognition on the last images."""
    if not (eye := nvr.motion.eye):
        return None
    trial = []
    for camera in nvr.data.cameras:
        if last := nvr.images.last(camera.channel):
            started = time.monotonic()
            finds = await eye.look(last[0])
            trial.append(
                {
                    "channel": camera.channel + 1,
                    "seconds": round(time.monotonic() - started, 2),
                    "finds": finds,
                }
            )
    return {"usable": eye.usable, "last_error": eye.last_error, "trial": trial}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: NvrEntry
) -> dict[str, Any]:
    """Return what is needed to find a fault."""
    nvr = entry.runtime_data
    return {
        "version": VERSION,
        "options": {k: v for k, v in entry.options.items() if k not in PRIVATE},
        "alerts": nvr.alerts.state if nvr.alerts else None,
        "recorder": {
            "model": nvr.info.model,
            "firmware": nvr.info.firmware,
            "max_channels": nvr.info.max_channels,
        },
        "pictures_kept": len(nvr.album.all()),
        "learned": nvr.lessons.summary(),
        "last_poll_ok": nvr.last_update_success,
        "last_image_error": nvr.images.last_error,
        "recognition": await _recognition(nvr),
        "cameras": [
            {
                "channel": camera.channel + 1,
                "model": camera.model,
                "firmware": camera.firmware,
                "online": nvr.data.online.get(camera.channel),
                "motion": nvr.motion.moving.get(camera.channel),
                "remembered_seconds": round(nvr.memory.seconds(camera.channel)),
                "stirs": stir.times if (stir := nvr.motion.stirs.get(camera.channel)) else 0,
                "usual_size": round(stir.usual) if stir and stir.usual else None,
                "last_seen": seen.kind if (seen := nvr.motion.seen.get(camera.channel)) else None,
                "image_age": round(age) if (age := nvr.images.age(camera.channel)) < 1e9 else None,
            }
            for camera in nvr.data.cameras
        ],
    }
