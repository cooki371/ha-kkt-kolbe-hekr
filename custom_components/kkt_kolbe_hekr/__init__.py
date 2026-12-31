"""KKT Kolbe range hoods with a Hekr module (Wisen app), controlled locally."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant

from .const import CONF_CTRL_KEY, CONF_DEVICE_ID
from .coordinator import HoodConfigEntry, HoodCoordinator
from .hekr import HekrHood

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.FAN,
    Platform.LIGHT,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: HoodConfigEntry) -> bool:
    """Set up a hood."""
    hood = HekrHood(
        entry.data[CONF_HOST], entry.data[CONF_DEVICE_ID], entry.data[CONF_CTRL_KEY]
    )
    entry.async_on_unload(hood.close)
    coordinator = HoodCoordinator(hass, entry, hood)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HoodConfigEntry) -> bool:
    """Unload a hood."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
