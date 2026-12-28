"""Filter warning of the hood."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import HoodConfigEntry
from .entity import HoodEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HoodConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the filter warning."""
    async_add_entities(
        [
            HoodFilterWarning(
                entry.runtime_data,
                BinarySensorEntityDescription(
                    key="filter_warning",
                    translation_key="filter_warning",
                    device_class=BinarySensorDeviceClass.PROBLEM,
                    entity_category=EntityCategory.DIAGNOSTIC,
                ),
            )
        ]
    )


class HoodFilterWarning(HoodEntity, BinarySensorEntity):
    """On when the grease filter has to be cleaned."""

    @property
    def is_on(self) -> bool:
        """Return if the filter has to be cleaned."""
        return self.coordinator.data.filter_warning
