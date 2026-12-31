"""Test the setup from the user interface."""

import pytest

from custom_components.kkt_kolbe_hekr.const import DOMAIN
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DATA

WISEN = "ESP_TEST\n{}\nDCInfoBean{{dc='null', fromDC='fra', domain='hekr.me'}}"


def form(key: str = "secret") -> dict[str, str]:
    """Return the form with the text of the Wisen app."""
    return {"host": " 127.0.0.1 ", "access_data": WISEN.format(key)}


async def test_user(hass, hood) -> None:
    """Wrong key, offline, then success; the same hood only once."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], form("wrong")
    )
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**form(), "access_data": "secret"}
    )
    assert result["errors"] == {"access_data": "invalid_access_data"}
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"host": "127.0.0.1", "device_id": "ESP_TEST"}
    )
    assert result["errors"] == {"base": "missing_access_data"}
    hood.online = False
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], form())
    assert result["errors"] == {"base": "cannot_connect"}
    hood.online = True
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**form(), "access_data": " ESP_TEST  secret "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    await hass.async_block_till_done()

    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], form())
    assert result["reason"] == "already_configured"


async def test_user_separate_fields(hass, hood) -> None:
    """Enter the device ID and the key by hand."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**DATA, "ctrl_key": " secret "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    await hass.async_block_till_done()


@pytest.mark.parametrize("start", ["start_reconfigure_flow", "start_reauth_flow"])
async def test_update(hass, hood, entry, start) -> None:
    """Change the key later."""
    flow = await getattr(entry, start)(hass)
    fields = {str(key) for key in flow["data_schema"].schema}

    async def send(text: str):
        data = {**form(), "access_data": text}
        return await hass.config_entries.flow.async_configure(
            flow["flow_id"], {key: data[key] for key in data if key in fields}
        )

    for text, errors in (
        (WISEN.format("wrong"), {"base": "invalid_auth"}),
        ("secret", {"access_data": "invalid_access_data"}),
        ("ESP_OTHER secret", {"access_data": "wrong_device"}),
    ):
        assert (await send(text))["errors"] == errors
    assert (await send(WISEN.format("secret")))["reason"].endswith("_successful")
    await hass.async_block_till_done()
    assert entry.data == DATA


async def test_reauth_key_only(hass, hood, entry) -> None:
    """Enter only the new key; an empty form is refused."""
    flow = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert result["errors"] == {"base": "missing_access_data"}
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"ctrl_key": "secret"}
    )
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data == DATA


async def test_reconfigure_address_only(hass, hood, entry) -> None:
    """Keep the stored key when only the address changes."""
    hass.config_entries.async_update_entry(entry, data={**DATA, "host": "192.0.2.1"})
    flow = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"host": DATA["host"]}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data == DATA


async def test_blank_address(hass, hood) -> None:
    """An address of only spaces is refused in the form."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**form(), "host": "  "}
    )
    assert result["errors"] == {"host": "cannot_connect"}


async def test_rejected_key_starts_reauth(hass, hood, entry) -> None:
    """A key that no longer works asks for a new one."""
    hass.config_entries.async_update_entry(entry, data={**DATA, "ctrl_key": "old"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [
        f["context"]["source"] for f in hass.config_entries.flow.async_progress()
    ] == ["reauth"]
