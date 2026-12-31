"""What moved: a person, a vehicle, an animal, or nothing worth mentioning."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KINDS, NOTHING
from .coordinator import NvrEntry
from .entity import MotionEntity
from .motion import Seen

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: NvrEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the recognition of every camera, if it is wanted."""
    nvr = entry.runtime_data
    if nvr.motion.eye:
        async_add_entities(Recognition(nvr, camera) for camera in nvr.motion_cameras())


class Recognition(MotionEntity, EventEntity):
    """Fires once per motion, when it is known what moved."""

    _what = "recognition"
    _attr_translation_key = "recognition"
    _attr_event_types = KINDS
    _told: Seen | None = None

    @callback
    def _changed(self) -> None:
        seen = self.coordinator.motion.seen.get(self._channel)
        if seen and seen is not self._told:
            self._told = seen
            self._trigger_event(
                seen.kind, None if seen.kind == NOTHING else {"score": round(seen.score * 100)}
            )
            self.async_write_ha_state()
