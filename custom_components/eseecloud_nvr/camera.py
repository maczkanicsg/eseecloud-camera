"""Camera entities."""

from __future__ import annotations

from typing import Any

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTR_IMAGE_TIME, ATTR_PREVIEW_TIME, DOMAIN, MANUFACTURER, PREVIEW_WIDTH
from .coordinator import NvrCoordinator, NvrEntry
from .netsdk import CameraInfo, default_name

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: NvrEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add every camera that is paired with the recorder."""
    async_add_entities(
        NvrCamera(entry.runtime_data, camera, default_name(camera.title, hass.config.language))
        for camera in entry.runtime_data.data.cameras
    )


class NvrCamera(CoordinatorEntity[NvrCoordinator], Camera):
    """One camera: HD still images, and live video while somebody watches."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = CameraEntityFeature.STREAM
    _attr_brand = MANUFACTURER
    _unrecorded_attributes = frozenset({ATTR_IMAGE_TIME, ATTR_PREVIEW_TIME})

    def __init__(self, coordinator: NvrCoordinator, camera: CameraInfo, name: str) -> None:
        CoordinatorEntity.__init__(self, coordinator)
        Camera.__init__(self)
        nvr = coordinator.info.device_id
        self._channel = camera.channel
        self._attr_model = camera.model
        self._attr_unique_id = f"{nvr}_{camera.channel}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{nvr}_{camera.channel}")},
            manufacturer=MANUFACTURER,
            model=camera.model,
            sw_version=camera.firmware,
            name=name,
            via_device_id=coordinator.nvr_device_id,
        )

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
        """Return when the still images were taken."""
        images = self.coordinator.images
        final = images.taken(self._channel)
        small = images.taken(self._channel, preview=True)
        return {
            ATTR_IMAGE_TIME: final.isoformat(timespec="seconds") if final else None,
            ATTR_PREVIEW_TIME: small.isoformat(timespec="seconds") if small else None,
        }

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return the still image: at once and small if that is enough, else the final one."""
        preview = width is not None and width <= PREVIEW_WIDTH
        return await self.coordinator.images.get(self._channel, preview=preview)

    async def stream_source(self) -> str | None:
        """Return the local address of the live video."""
        return await self.coordinator.async_live_url(self._channel)
