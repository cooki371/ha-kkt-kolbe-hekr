"""Base entity for the hood."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DEVICE_ID, DOMAIN
from .coordinator import HoodCoordinator


class HoodEntity(CoordinatorEntity[HoodCoordinator]):
    """An entity of the hood."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: HoodCoordinator, description: EntityDescription
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = description
        device_id = coordinator.config_entry.data[CONF_DEVICE_ID]
        self._attr_unique_id = f"{device_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="KKT Kolbe",
            name=coordinator.config_entry.title,
        )

    async def async_set_speed(self, speed: int) -> None:
        """Set the fan speed, 0 stops the fan."""
        state = self.coordinator.data
        hood = self.coordinator.hood
        if speed == 0 and not state.light and not state.color_on:
            await self.coordinator.async_send(hood.power_off())
        else:
            await self.coordinator.async_send(hood.set_speed(speed))
