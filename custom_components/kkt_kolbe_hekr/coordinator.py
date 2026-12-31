"""Polling and commands for one hood."""

from __future__ import annotations

from collections.abc import Awaitable
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SCAN_INTERVAL
from .hekr import HekrAuthError, HekrError, HekrHood, HoodState

_LOGGER = logging.getLogger(__name__)

type HoodConfigEntry = ConfigEntry[HoodCoordinator]


class HoodCoordinator(DataUpdateCoordinator[HoodState]):
    """Read the state regularly, so that key presses at the hood arrive too."""

    config_entry: HoodConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: HoodConfigEntry, hood: HekrHood
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
            always_update=False,
        )
        self.hood = hood

    async def _async_update_data(self) -> HoodState:
        try:
            return await self.hood.query()
        except HekrAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except HekrError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from err

    async def async_set_clock(self) -> None:
        """Set the clock of the hood to the time of Home Assistant."""
        await self.async_send(self.hood.set_clock(dt_util.now().time()))

    async def async_send(self, command: Awaitable[HoodState]) -> None:
        """Run a command and publish the state that the hood reports."""
        try:
            self.async_set_updated_data(await command)
        except HekrError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_failed"
            ) from err
