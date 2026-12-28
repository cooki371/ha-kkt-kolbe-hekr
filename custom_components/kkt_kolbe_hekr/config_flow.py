"""Set up a hood from the user interface."""

from __future__ import annotations

from collections.abc import Mapping
import re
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

CONF_ACCESS_DATA = "access_data"

TEXT_SELECTOR = TextSelector(TextSelectorConfig(multiline=True))
KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_ACCESS_DATA): TEXT_SELECTOR,
        vol.Optional(CONF_DEVICE_ID): str,
        vol.Optional(CONF_CTRL_KEY): KEY_SELECTOR,
    }
)
RECONFIGURE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_ACCESS_DATA): TEXT_SELECTOR,
        vol.Optional(CONF_CTRL_KEY): KEY_SELECTOR,
    }
)
REAUTH_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_ACCESS_DATA): TEXT_SELECTOR,
        vol.Optional(CONF_CTRL_KEY): KEY_SELECTOR,
    }
)


def _parse(user_input: Mapping[str, str]) -> dict[str, str] | None:
    """Return the entry data of a form, None if the pasted text is not usable.

    The Wisen app copies the device ID, the control key and server details as
    one text. Only the first two are needed. The text wins over the single fields.
    """
    data = {
        key: value
        for key in (CONF_DEVICE_ID, CONF_CTRL_KEY)
        if (value := user_input.get(key, "").strip())
    }
    if CONF_HOST in user_input:
        data[CONF_HOST] = user_input[CONF_HOST].strip()
    if text := user_input.get(CONF_ACCESS_DATA, "").strip():
        if not (match := re.search(r"\b(ESP_\w+)\s+(\w+)", text)):
            return None
        data[CONF_DEVICE_ID], data[CONF_CTRL_KEY] = match.groups()
    return data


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
            data = _parse(user_input)
            if data is None:
                errors[CONF_ACCESS_DATA] = "invalid_access_data"
            elif CONF_DEVICE_ID not in data or CONF_CTRL_KEY not in data:
                errors["base"] = "missing_access_data"
            else:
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
            data = _parse(user_input)
            if data is None:
                errors[CONF_ACCESS_DATA] = "invalid_access_data"
            elif step_id == "reauth_confirm" and CONF_CTRL_KEY not in data:
                errors["base"] = "missing_key"
            elif data.get(CONF_DEVICE_ID, entry.unique_id) != entry.unique_id:
                errors[CONF_ACCESS_DATA] = "wrong_device"
            else:
                errors = await _async_check({**entry.data, **data})
                if not errors:
                    return self.async_update_reload_and_abort(entry, data_updates=data)
        suggested = user_input or {CONF_HOST: entry.data[CONF_HOST]}
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )
