"""Buttons to reset the filter warning and to set the clock."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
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
    """Set up the buttons."""
    async_add_entities(
        [
            HoodFilterReset(
                entry.runtime_data,
                ButtonEntityDescription(
                    key="filter_reset",
                    translation_key="filter_reset",
                    entity_category=EntityCategory.CONFIG,
                ),
            ),
            HoodSetClock(
                entry.runtime_data,
                ButtonEntityDescription(
                    key="set_clock",
                    translation_key="set_clock",
                    entity_category=EntityCategory.CONFIG,
                ),
            ),
        ]
    )


class HoodFilterReset(HoodEntity, ButtonEntity):
    """Reset the filter warning after cleaning."""

    async def async_press(self) -> None:
        """Reset the warning."""
        await self.coordinator.async_send(self.coordinator.hood.reset_filter())


class HoodSetClock(HoodEntity, ButtonEntity):
    """Set the clock on the panel."""

    async def async_press(self) -> None:
        """Set the clock to the time of Home Assistant."""
        await self.coordinator.async_set_clock()
