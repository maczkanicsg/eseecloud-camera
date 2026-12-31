"""Motion, as the recorder reports it."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import NvrEntry
from .entity import MotionEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: NvrEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add a motion sensor for every camera whose recorder reports motion."""
    nvr = entry.runtime_data
    async_add_entities(MotionSensor(nvr, camera) for camera in nvr.motion_cameras())


class MotionSensor(MotionEntity, BinarySensorEntity):
    """On while the recorder records because something moves."""

    _what = "motion"
    _attr_device_class = BinarySensorDeviceClass.MOTION

    @property
    def is_on(self) -> bool:
        """Return whether something moves."""
        return self.coordinator.motion.moving.get(self._channel, False)
