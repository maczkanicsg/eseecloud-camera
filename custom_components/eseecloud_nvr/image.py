"""The picture of the last motion."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import NvrCoordinator, NvrEntry
from .entity import MotionEntity
from .netsdk import CameraInfo

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: NvrEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add a picture for every camera with recognition."""
    nvr = entry.runtime_data
    if nvr.motion.eye:
        async_add_entities(LastMotion(nvr, camera) for camera in nvr.motion_cameras())


class LastMotion(MotionEntity, ImageEntity):
    """What moved last, with a frame around it."""

    _what = "last_motion"
    _attr_translation_key = "last_motion"

    def __init__(self, coordinator: NvrCoordinator, camera: CameraInfo) -> None:
        MotionEntity.__init__(self, coordinator, camera)
        ImageEntity.__init__(self, coordinator.hass)

    @property
    def image_last_updated(self) -> datetime | None:
        """Return when the picture was taken."""
        seen = self.coordinator.motion.seen.get(self._channel)
        return seen.at if seen else None

    async def async_image(self) -> bytes | None:
        """Return the picture."""
        seen = self.coordinator.motion.seen.get(self._channel)
        return seen.image if seen else None
