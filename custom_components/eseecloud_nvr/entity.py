"""What all entities of a camera have in common."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import NvrCoordinator
from .netsdk import CameraInfo, default_name


def camera_device(coordinator: NvrCoordinator, camera: CameraInfo) -> DeviceInfo:
    """Describe the camera; the same for all its entities, whichever comes first."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"{coordinator.info.device_id}_{camera.channel}")},
        manufacturer=MANUFACTURER,
        model=camera.model,
        sw_version=camera.firmware,
        name=default_name(camera.title, coordinator.hass.config.language),
        via_device_id=coordinator.nvr_device_id,
    )


class MotionEntity(CoordinatorEntity[NvrCoordinator]):
    """Something about the motion one camera sees."""

    _attr_has_entity_name = True
    _what: str

    def __init__(self, coordinator: NvrCoordinator, camera: CameraInfo) -> None:
        super().__init__(coordinator)
        self._channel = camera.channel
        self._attr_unique_id = f"{coordinator.info.device_id}_{camera.channel}_{self._what}"
        self._attr_device_info = camera_device(coordinator, camera)

    async def async_added_to_hass(self) -> None:
        """Follow the motion of this camera."""
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.motion.listen(self._channel, self._changed))

    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Return whether the camera is connected to the recorder."""
        return super().available and self.coordinator.data.online.get(self._channel, False)
