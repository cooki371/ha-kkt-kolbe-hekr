"""Fan of the hood."""

from __future__ import annotations

import math
from typing import Any

from homeassistant.components.fan import (
    FanEntity,
    FanEntityDescription,
    FanEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.percentage import (
    percentage_to_ranged_value,
    ranged_value_to_percentage,
)

from .const import SPEED_COUNT
from .coordinator import HoodConfigEntry
from .entity import HoodEntity

PARALLEL_UPDATES = 0
SPEED_RANGE = (1, SPEED_COUNT)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HoodConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the fan."""
    async_add_entities(
        [
            HoodFan(
                entry.runtime_data,
                FanEntityDescription(key="fan", translation_key="fan"),
            )
        ]
    )


class HoodFan(HoodEntity, FanEntity):
    """The fan with four speeds."""

    _attr_speed_count = SPEED_COUNT
    _attr_supported_features = (
        FanEntityFeature.SET_SPEED
        | FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
    )

    @property
    def percentage(self) -> int:
        """Return the speed as a percentage."""
        speed = self.coordinator.data.speed
        return ranged_value_to_percentage(SPEED_RANGE, speed) if speed else 0

    async def async_set_percentage(self, percentage: int) -> None:
        """Set the speed."""
        await self.async_set_speed(
            math.ceil(percentage_to_ranged_value(SPEED_RANGE, percentage))
            if percentage
            else 0
        )

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Switch on, without a speed at the lowest one."""
        if percentage is None:
            await self.async_set_speed(max(self.coordinator.data.speed, 1))
        else:
            await self.async_set_percentage(percentage)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch off."""
        await self.async_set_speed(0)
