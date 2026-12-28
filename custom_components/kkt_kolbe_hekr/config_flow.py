"""Set up a hood from the user interface."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import CONF_CTRL_KEY, CONF_DEVICE_ID, DOMAIN
from .hekr import HekrAuthError, HekrError, HekrHood

KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_DEVICE_ID): str,
        vol.Required(CONF_CTRL_KEY): KEY_SELECTOR,
    }
)
RECONFIGURE_SCHEMA = vol.Schema(
    {vol.Required(CONF_HOST): str, vol.Required(CONF_CTRL_KEY): KEY_SELECTOR}
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_CTRL_KEY): KEY_SELECTOR})


async def _async_check(data: Mapping[str, Any]) -> dict[str, str]:
    """Try to read the state and return the form errors."""
    hood = HekrHood(data[CONF_HOST], data[CONF_DEVICE_ID], data[CONF_CTRL_KEY])
    try:
        await hood.query()
    except HekrAuthError:
        return {"base": "invalid_auth"}
    except HekrError:
        return {"base": "cannot_connect"}
    finally:
        hood.close()
    return {}


class HoodConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for a hood."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address and the access data."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = {key: value.strip() for key, value in user_input.items()}
            await self.async_set_unique_id(user_input[CONF_DEVICE_ID])
            self._abort_if_unique_id_configured()
            errors = await _async_check(user_input)
            if not errors:
                return self.async_create_entry(title="KKT Kolbe", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address or the key."""
        return await self._async_step_update(
            "reconfigure", RECONFIGURE_SCHEMA, self._get_reconfigure_entry, user_input
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle a rejected key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new key."""
        return await self._async_step_update(
            "reauth_confirm", REAUTH_SCHEMA, self._get_reauth_entry, user_input
        )

    async def _async_step_update(
        self,
        step_id: str,
        schema: vol.Schema,
        get_entry: Any,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        """Check changed access data and store it."""
        entry = get_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = {key: value.strip() for key, value in user_input.items()}
            errors = await _async_check({**entry.data, **user_input})
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )
        suggested = user_input or {CONF_HOST: entry.data[CONF_HOST]}
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )
