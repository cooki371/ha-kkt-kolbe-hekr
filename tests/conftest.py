"""A simulated hood on a local UDP port."""

import asyncio
from collections.abc import AsyncGenerator
import json
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kkt_kolbe_hekr import hekr
from custom_components.kkt_kolbe_hekr.const import DOMAIN

DATA = {"host": "127.0.0.1", "device_id": "ESP_TEST", "ctrl_key": "secret"}


class FakeHood(asyncio.DatagramProtocol):
    """Behaves like the real hood: silent when a command changes nothing."""

    def __init__(self) -> None:
        self.frame = bytearray.fromhex("4811019901000000010001FF4E16010000")
        self.commands: list[str] = []
        self.lose = 0
        self.online = True
        self.sessions = 0
        self.known = False

    def connection_made(self, transport) -> None:
        self.transport = transport

    def datagram_received(self, data, addr) -> None:
        message = json.loads(data)
        if not self.online:
            return
        if message["action"] == "appDevAuth":
            ok = message["params"]["ctrlKey"] == DATA["ctrl_key"]
            self.known = ok
            self.sessions += ok
            self.answer(addr, action="appDevAuthResp", code=200 if ok else 1)
            return
        if not self.known:
            return
        command = bytes.fromhex(message["params"]["data"]["raw"])[4:-1]
        before = bytes(self.frame)
        if command[0]:
            self.commands.append(command.hex().upper())
            if self.lose:
                self.lose -= 1
                return
            self.apply(command)
        if not command[0] or bytes(self.frame) != before:
            self.answer(addr, action="devSend", params={"data": {"raw": self.status()}})

    def apply(self, command: bytes) -> None:
        frame = self.frame
        match command[0]:
            case 2:
                frame[5] = frame[6] = frame[7] = frame[15] = 0
            case 3:
                frame[6] = command[1]
            case 4:
                frame[7] = command[1]
            case 6:
                frame[10] = 0
            case 7:
                frame[15] = int(command[1] == 2)
                frame[11:14] = command[2:5]
            case 8:
                return
        if command[0] != 2 and (frame[6] or frame[7] or frame[15]):
            frame[5] = 1

    def status(self) -> str:
        self.frame[16] = sum(self.frame[:16]) % 256
        return self.frame.hex().upper()

    def answer(self, addr, **message) -> None:
        self.transport.sendto(json.dumps(message).encode(), addr)


@pytest.fixture(autouse=True)
def _integration(enable_custom_integrations, socket_enabled) -> None:
    """Load the integration and allow the local socket."""


@pytest.fixture
async def hood() -> AsyncGenerator[FakeHood]:
    """Start the simulated hood."""
    transport, fake = await asyncio.get_running_loop().create_datagram_endpoint(
        FakeHood, local_addr=("127.0.0.1", 0)
    )
    port = transport.get_extra_info("sockname")[1]
    with (
        patch.object(hekr.HekrHood.__init__, "__defaults__", (port,)),
        patch.object(hekr, "REPLY_TIMEOUT", 0.05),
        patch.object(hekr, "AUTH_TIMEOUT", 0.05),
    ):
        yield fake
    transport.close()


@pytest.fixture
async def entry(hass, hood) -> MockConfigEntry:
    """Set up the integration."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Hood", data=DATA, unique_id=DATA["device_id"]
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
