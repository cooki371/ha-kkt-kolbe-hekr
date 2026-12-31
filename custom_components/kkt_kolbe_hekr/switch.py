"""Switch to keep the clock of the hood right."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import STATE_ON, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.restore_state import RestoreEntity

from .coordinator import HoodConfigEntry
from .entity import HoodEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HoodConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch."""
    async_add_entities(
        [
            HoodAutoClock(
                entry.runtime_data,
                SwitchEntityDescription(
                    key="auto_clock",
                    translation_key="auto_clock",
                    entity_category=EntityCategory.CONFIG,
                ),
            )
        ]
    )


class HoodAutoClock(HoodEntity, SwitchEntity, RestoreEntity):
    """Set the clock every night at four."""

    _attr_is_on = False

    async def async_added_to_hass(self) -> None:
        """Restore the switch and start the daily run."""
        await super().async_added_to_hass()
        if last := await self.async_get_last_state():
            self._attr_is_on = last.state == STATE_ON
        # Four o'clock is after the change to or from summer time.
        self.async_on_remove(
            async_track_time_change(
                self.hass, self._async_set_clock, hour=4, minute=0, second=0
            )
        )

    async def _async_set_clock(self, now: datetime | None = None) -> None:
        """Set the clock if the switch is on, the next run repairs a failure."""
        if not self.is_on or not self.coordinator.last_update_success:
            return
        try:
            await self.coordinator.async_set_clock()
        except HomeAssistantError:
            self.coordinator.logger.debug("The clock could not be set")

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Set the clock now and from now on."""
        await self.coordinator.async_set_clock()
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Leave the clock alone."""
        self._attr_is_on = False
        self.async_write_ha_state()
