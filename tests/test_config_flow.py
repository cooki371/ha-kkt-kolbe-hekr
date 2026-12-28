"""Test the setup from the user interface."""

import pytest

from custom_components.kkt_kolbe_hekr.const import DOMAIN
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DATA


async def test_user(hass, hood) -> None:
    """Wrong key, offline, then success; the same hood only once."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**DATA, "ctrl_key": "wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    hood.online = False
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], DATA)
    assert result["errors"] == {"base": "cannot_connect"}
    hood.online = True
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**DATA, "ctrl_key": " secret "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    await hass.async_block_till_done()

    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], DATA)
    assert result["reason"] == "already_configured"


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
