"""Lights of the hood."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .color import from_hood, to_hood
from .const import SPEED_COUNT
from .coordinator import HoodConfigEntry
from .entity import HoodEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HoodConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the lights."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            HoodLight(
                coordinator,
                LightEntityDescription(key="light", translation_key="light"),
            ),
            HoodAmbientLight(
                coordinator,
                LightEntityDescription(
                    key="ambient_light", translation_key="ambient_light"
                ),
            ),
            HoodFanAsLight(
                coordinator,
                LightEntityDescription(
                    key="fan_as_light",
                    translation_key="fan_as_light",
                    entity_registry_enabled_default=False,
                ),
            ),
        ]
    )


class HoodLight(HoodEntity, LightEntity):
    """The white light above the hob."""

    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}

    @property
    def is_on(self) -> bool:
        """Return if the light is on."""
        return self.coordinator.data.light

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Switch on."""
        await self.coordinator.async_send(self.coordinator.hood.set_light(True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch off."""
        await self.coordinator.async_send(self.coordinator.hood.set_light(False))


class HoodAmbientLight(HoodEntity, LightEntity):
    """The coloured light."""

    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}

    @property
    def is_on(self) -> bool:
        """Return if the light is on."""
        return self.coordinator.data.color_on

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        """Return the colour."""
        return from_hood(self.coordinator.data.rgb)[0]

    @property
    def brightness(self) -> int:
        """Return the brightness."""
        return from_hood(self.coordinator.data.rgb)[1]

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Switch on, by default with the last colour."""
        raw = self.coordinator.data.rgb
        if kwargs or not any(raw):
            color, brightness = from_hood(raw) if any(raw) else ((255, 255, 255), 255)
            raw = to_hood(
                kwargs.get(ATTR_RGB_COLOR, color),
                kwargs.get(ATTR_BRIGHTNESS, brightness),
            )
        await self.coordinator.async_send(self.coordinator.hood.set_color(raw))

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch off."""
        await self.coordinator.async_send(
            self.coordinator.hood.color_off(self.coordinator.data.rgb)
        )


class HoodFanAsLight(HoodEntity, LightEntity):
    """The fan as a dimmable light.

    Some voice assistants can dim a light but cannot set the speed of a fan.
    """

    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    @property
    def is_on(self) -> bool:
        """Return if the fan runs."""
        return self.coordinator.data.speed > 0

    @property
    def brightness(self) -> int:
        """Return the speed as a brightness."""
        return round(self.coordinator.data.speed * 255 / SPEED_COUNT)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Set the speed, without a brightness the lowest one."""
        if ATTR_BRIGHTNESS in kwargs:
            speed = round(kwargs[ATTR_BRIGHTNESS] * SPEED_COUNT / 255)
        else:
            speed = self.coordinator.data.speed
        await self.async_set_speed(max(speed, 1))

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch the fan off."""
        await self.async_set_speed(0)
