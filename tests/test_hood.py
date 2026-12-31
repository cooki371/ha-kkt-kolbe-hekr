"""Test the entities against the simulated hood."""

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    mock_restore_cache,
)

from custom_components.kkt_kolbe_hekr.color import from_hood, to_hood
from custom_components.kkt_kolbe_hekr.const import DOMAIN
from custom_components.kkt_kolbe_hekr.hekr import HoodState, build_frame
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .conftest import DATA

COORDINATOR = "custom_components.kkt_kolbe_hekr.coordinator"
FAN = "fan.hood_fan"
LIGHT = "light.hood_light"
AMBIENT = "light.hood_ambient_light"


async def call(hass, service: str, entity_id: str, **data) -> None:
    """Call a service of the entity's domain."""
    await hass.services.async_call(
        entity_id.split(".")[0],
        service,
        {"entity_id": entity_id, **data},
        blocking=True,
    )


async def poll(hass) -> None:
    """Let the next poll happen."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done(wait_background_tasks=True)


def test_frames() -> None:
    """Frames of the real hood."""
    assert build_frame(b"\x04\x02") == "480702000402" + "57"
    state = HoodState.from_frame("481101AC01000000010001FF540A010067")
    assert state == HoodState(False, False, 0, True, (255, 84, 10), False)
    for wrong in ("481101AC01000000010001FF540A010068", "4811", "zz"):
        with pytest.raises(ValueError):
            HoodState.from_frame(wrong)


@pytest.mark.parametrize(
    ("color", "raw"),
    [
        ((255, 255, 255), (255, 85, 55)),
        ((255, 241, 138), (255, 78, 22)),
        ((255, 253, 82), (255, 84, 10)),
        ((255, 0, 0), (255, 0, 0)),
        ((0, 0, 255), (0, 0, 255)),
    ],
)
def test_color(color, raw) -> None:
    """The colours matched on the real hood, there and back."""
    assert to_hood(color, 255) == raw
    back, brightness = from_hood(raw)
    assert brightness == 255
    assert all(abs(a - b) <= 4 for a, b in zip(back, color, strict=True))
    assert max(to_hood(color, 128)) == 128


async def test_fan(hass, hood, entry) -> None:
    """All speeds, and off keeps the lights."""
    assert hass.states.get(FAN).state == "off"
    await call(hass, "turn_on", FAN)
    assert hass.states.get(FAN).attributes["percentage"] == 25
    for percentage, speed in ((50, 2), (75, 3), (100, 4), (1, 1)):
        await call(hass, "set_percentage", FAN, percentage=percentage)
        assert hood.frame[7] == speed
    await call(hass, "turn_on", LIGHT)
    await call(hass, "turn_off", FAN)
    assert hood.commands[-1] == "0400"
    assert hass.states.get(LIGHT).state == "on"
    await call(hass, "turn_off", LIGHT)
    await call(hass, "turn_on", FAN, percentage=50)
    await call(hass, "turn_off", FAN)
    assert hood.commands[-1] == "0200"
    assert hass.states.get(FAN).state == "off"


async def test_ambient_light(hass, hood, entry) -> None:
    """Colour, brightness, and the last colour after off."""
    await call(hass, "turn_on", AMBIENT)
    assert hood.commands[-1] == "0702FF4E16"
    await call(hass, "turn_on", AMBIENT, rgb_color=[255, 255, 255], brightness=255)
    assert hood.commands[-1] == "0702FF5537"
    await call(hass, "turn_on", AMBIENT, brightness=128)
    state = hass.states.get(AMBIENT)
    assert state.attributes["brightness"] == 128
    assert min(state.attributes["rgb_color"]) > 245
    await call(hass, "turn_off", AMBIENT)
    assert hass.states.get(AMBIENT).state == "off"
    assert hass.states.get(LIGHT).state == "off"
    hood.frame[11:14] = bytes(3)
    await poll(hass)
    await call(hass, "turn_on", AMBIENT)
    assert hood.commands[-1] == "0702FF5537"


async def test_fan_as_light(hass, hood, entry) -> None:
    """Disabled by default, sets the speed when enabled."""
    registry = er.async_get(hass)
    entity_id = "light.hood_fan_as_light"
    assert registry.async_get(entity_id).disabled
    registry.async_update_entity(entity_id, disabled_by=None)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await call(hass, "turn_on", entity_id)
    assert hood.frame[7] == 1
    for brightness, speed in ((127, 2), (191, 3), (255, 4), (10, 1)):
        await call(hass, "turn_on", entity_id, brightness=brightness)
        assert hood.frame[7] == speed
    assert hass.states.get(entity_id).attributes["brightness"] == 64
    await call(hass, "turn_off", entity_id)
    assert hass.states.get(FAN).state == "off"


async def test_filter(hass, hood, entry) -> None:
    """The warning and its reset."""
    warning = "binary_sensor.hood_clean_filter"
    assert hass.states.get(warning).state == "on"
    await call(hass, "press", "button.hood_reset_filter_warning")
    assert hood.commands[-1] == "0600"
    assert hass.states.get(warning).state == "off"


async def test_set_clock(hass, hood, entry) -> None:
    """The button sends the local time once, as the hood beeps each time."""
    now = datetime(2026, 12, 31, 15, 13, 23)
    with patch(f"{COORDINATOR}.dt_util.now", return_value=now):
        await call(hass, "press", "button.hood_set_clock")
    assert hood.commands == ["080F0D17"]
    assert hass.states.get(LIGHT).state == "off"
    hood.online = False
    with pytest.raises(HomeAssistantError):
        await call(hass, "press", "button.hood_set_clock")


async def test_auto_clock(hass, hood, entry) -> None:
    """Off by default, sets the clock every night at four when it is on."""
    switch = "switch.hood_set_clock_automatically"

    async def night(days: int) -> None:
        at = dt_util.start_of_local_day() + timedelta(days=days, hours=4)
        async_fire_time_changed(hass, at)
        await hass.async_block_till_done(wait_background_tasks=True)

    assert hass.states.get(switch).state == "off"
    await night(1)
    assert hood.commands == []

    await call(hass, "turn_on", switch)
    assert hass.states.get(switch).state == "on"
    assert len(hood.commands) == 1
    await night(2)
    assert len(hood.commands) == 2

    await call(hass, "turn_off", switch)
    await night(3)
    assert len(hood.commands) == 2


async def test_auto_clock_restored(hass, hood) -> None:
    """The switch is still on after a restart."""
    switch = "switch.hood_set_clock_automatically"
    mock_restore_cache(hass, [State(switch, "on")])
    entry = MockConfigEntry(
        domain=DOMAIN, title="Hood", data=DATA, unique_id=DATA["device_id"]
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(switch).state == "on"
    assert hood.commands == []


async def test_panel(hass, hood, entry) -> None:
    """A key press at the hood arrives with the next poll."""
    hood.apply(bytes([3, 1]))
    await poll(hass)
    assert hass.states.get(LIGHT).state == "on"


async def test_lost_commands(hass, hood, entry) -> None:
    """Lost commands are repeated, and failing ones reported."""
    hood.lose = 3
    await call(hass, "turn_on", LIGHT)
    assert hood.commands == ["0301"] * 4
    assert hass.states.get(LIGHT).state == "on"
    hood.lose = 9
    with pytest.raises(HomeAssistantError):
        await call(hass, "turn_off", LIGHT)
    assert hass.states.get(LIGHT).state == "on"


async def test_offline_and_restart(hass, hood, entry) -> None:
    """Unavailable while offline, signs in again after a restart of the hood."""
    hood.online = False
    await poll(hass)
    assert hass.states.get(FAN).state == "unavailable"
    hood.online = True
    hood.known = False
    await poll(hass)
    assert hass.states.get(FAN).state == "off"
    hood.known = False
    await poll(hass)
    assert hass.states.get(FAN).state == "off"
    assert hood.sessions == 3
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
