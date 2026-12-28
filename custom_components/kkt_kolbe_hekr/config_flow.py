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

from .const import CONF_ACCESS_DATA, CONF_CTRL_KEY, CONF_DEVICE_ID, DOMAIN
from .hekr import HekrAuthError, HekrError, HekrHood

KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_ACCESS_DATA): TextSelector(
            TextSelectorConfig(multiline=True)
        ),
    }
)
RECONFIGURE_SCHEMA = vol.Schema(
    {vol.Required(CONF_HOST): str, vol.Required(CONF_CTRL_KEY): KEY_SELECTOR}
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_CTRL_KEY): KEY_SELECTOR})


def _parse_access_data(text: str) -> dict[str, str] | None:
    """Find the device ID and the key after it in the text from the Wisen app."""
    words = text.split()
    for device_id, ctrl_key in zip(words, words[1:], strict=False):
        if device_id.startswith("ESP_"):
            return {CONF_DEVICE_ID: device_id, CONF_CTRL_KEY: ctrl_key}
    return None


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
            access = _parse_access_data(user_input[CONF_ACCESS_DATA])
            if access is None:
                errors = {CONF_ACCESS_DATA: "invalid_access_data"}
            else:
                data = {CONF_HOST: user_input[CONF_HOST].strip(), **access}
                await self.async_set_unique_id(data[CONF_DEVICE_ID])
                self._abort_if_unique_id_configured()
                errors = await _async_check(data)
                if not errors:
                    return self.async_create_entry(title="KKT Kolbe", data=data)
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
