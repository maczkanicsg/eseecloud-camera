"""Camera entities."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_IMAGE_TIME,
    ATTR_LIVE_QUALITY,
    ATTR_POSITIONS,
    ATTR_PREVIEW_TIME,
    MANUFACTURER,
    PREVIEW_WIDTH,
    STREAM_IDS,
    TURN_MOST,
)
from .coordinator import NvrCoordinator, NvrEntry
from .entity import camera_device
from .netsdk import CameraInfo
from .turn import DIRECTIONS, STOP

PARALLEL_UPDATES = 0
NAME = vol.All(cv.string, vol.Strip, vol.Length(1, 24))


async def async_setup_entry(
    hass: HomeAssistant, entry: NvrEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add every camera that is paired with the recorder."""
    async_add_entities(
        NvrCamera(entry.runtime_data, camera) for camera in entry.runtime_data.data.cameras
    )
    actions = entity_platform.async_get_current_platform()
    actions.async_register_entity_service(
        "turn",
        {
            vol.Required("direction"): vol.In([*DIRECTIONS, STOP]),
            vol.Optional("seconds", default=0.3): vol.All(
                vol.Coerce(float), vol.Range(0.1, TURN_MOST)
            ),
        },
        "async_turn",
    )
    actions.async_register_entity_service(
        "live_quality", {vol.Required("quality"): vol.In(STREAM_IDS)}, "async_live_quality"
    )
    for action in ("go_to_position", "save_position", "delete_position"):
        actions.async_register_entity_service(
            action, {vol.Required("name"): NAME}, f"async_{action}"
        )


class NvrCamera(CoordinatorEntity[NvrCoordinator], Camera):
    """One camera: HD still images, and live video while somebody watches."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = CameraEntityFeature.STREAM
    _attr_brand = MANUFACTURER
    _unrecorded_attributes = frozenset(
        {ATTR_IMAGE_TIME, ATTR_PREVIEW_TIME, ATTR_POSITIONS, ATTR_LIVE_QUALITY}
    )

    def __init__(self, coordinator: NvrCoordinator, camera: CameraInfo) -> None:
        CoordinatorEntity.__init__(self, coordinator)
        Camera.__init__(self)
        nvr = coordinator.info.device_id
        self._channel = camera.channel
        self._attr_model = camera.model
        self._attr_unique_id = f"{nvr}_{camera.channel}"
        self._attr_device_info = camera_device(coordinator, camera)

    async def async_added_to_hass(self) -> None:
        """Announce new images, so that the card can show them at once."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.images.listen(self._channel, self.async_write_ha_state)
        )

    @property
    def available(self) -> bool:
        """Return whether the camera is connected to the recorder."""
        return super().available and self.coordinator.data.online.get(self._channel, False)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return when the still images were taken, and the saved positions."""
        images = self.coordinator.images
        final = images.taken(self._channel)
        small = images.taken(self._channel, preview=True)
        return {
            ATTR_IMAGE_TIME: final.isoformat(timespec="seconds") if final else None,
            ATTR_PREVIEW_TIME: small.isoformat(timespec="seconds") if small else None,
            ATTR_POSITIONS: self.coordinator.turner.positions(self._channel),
            ATTR_LIVE_QUALITY: self.coordinator.live_quality(self._channel),
        }

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return the still image: at once and small if that is enough, else the final one."""
        preview = width is not None and width <= PREVIEW_WIDTH
        return await self.coordinator.images.get(self._channel, preview=preview)

    async def async_turn(self, direction: str, seconds: float) -> None:
        """Turn for so long, or stop."""
        await self.coordinator.turner.turn(self._channel, direction, seconds)

    async def async_live_quality(self, quality: str) -> None:
        """Offer the live video in this quality while somebody watches."""
        if quality == self.coordinator.live_quality(self._channel):
            return
        await self.coordinator.async_set_live_quality(self._channel, quality)
        if self.stream:  # this kind of video (HLS) cannot change while it runs
            await self.stream.stop()
            self.stream = None

    async def async_go_to_position(self, name: str) -> None:
        """Turn to a saved position."""
        await self.coordinator.turner.go(self._channel, name)

    async def async_save_position(self, name: str) -> None:
        """Save where the camera looks now."""
        await self.coordinator.turner.save(self._channel, name)
        self.async_write_ha_state()

    async def async_delete_position(self, name: str) -> None:
        """Forget a saved position."""
        await self.coordinator.turner.delete(self._channel, name)
        self.async_write_ha_state()

    async def stream_source(self) -> str | None:
        """Return the local address of the live video."""
        return await self.coordinator.async_live_url(self._channel)
