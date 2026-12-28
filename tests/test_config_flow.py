"""Test the setup from the user interface."""

import pytest

from custom_components.kkt_kolbe_hekr.const import DOMAIN
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DATA

TEXT = """ESP_TEST
secret
DCInfoBean{dc='null', fromDC='fra', area='', domain='hekr.me'}"""
USER_INPUT = {"host": " 127.0.0.1 ", "access_data": TEXT}


async def test_user(hass, hood) -> None:
    """Wrong key, offline, then success; the same hood only once."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**USER_INPUT, "access_data": "ESP_TEST\nwrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    hood.online = False
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}
    hood.online = True
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    await hass.async_block_till_done()

    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], USER_INPUT)
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize("text", ["", "ESP_TEST", "secret", "secret\nESP_TEST"])
async def test_incomplete_text(hass, hood, text) -> None:
    """A text without ID and key is refused, then the whole text works."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**USER_INPUT, "access_data": text}
    )
    assert result["errors"] == {"access_data": "invalid_access_data"}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("start", "data"),
    [("start_reconfigure_flow", DATA), ("start_reauth_flow", DATA)],
)
async def test_update(hass, hood, entry, start, data) -> None:
    """Change the key later."""
    flow = await getattr(entry, start)(hass)
    fields = {str(key) for key in flow["data_schema"].schema}
    good = {key: value for key, value in data.items() if key in fields}
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**good, "ctrl_key": "wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], good)
    assert result["reason"].endswith("_successful")
    await hass.async_block_till_done()
    assert entry.data == DATA


async def test_rejected_key_starts_reauth(hass, hood, entry) -> None:
    """A key that no longer works asks for a new one."""
    hass.config_entries.async_update_entry(entry, data={**DATA, "ctrl_key": "old"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [
        f["context"]["source"] for f in hass.config_entries.flow.async_progress()
    ] == ["reauth"]
