"""Local client for Hekr range hoods (JSON over UDP port 10000)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import time
import json
import logging
from typing import Any

_LOGGER = logging.getLogger(__name__)

PORT = 10000
APP_ID = "homeassistant"
FRAME_LENGTH = 17
REPLY_TIMEOUT = 1.0
AUTH_TIMEOUT = 1.5
ATTEMPTS = 4

CMD_QUERY = 0x00
CMD_POWER = 0x02
CMD_LIGHT = 0x03
CMD_SPEED = 0x04
CMD_FILTER = 0x06  # Clears the filter warning, only has an effect while it is on
CMD_COLOR = 0x07
CMD_CLOCK = 0x08

COLOR_OFF = 0x00
COLOR_ON = 0x02

type RGB = tuple[int, int, int]


class HekrError(Exception):
    """The hood did not do what was asked."""


class HekrConnectionError(HekrError):
    """The hood does not answer."""


class HekrAuthError(HekrError):
    """The hood rejected the device ID or control key."""


@dataclass(frozen=True, slots=True)
class HoodState:
    """State reported by the hood."""

    power: bool
    light: bool
    speed: int
    filter_warning: bool
    rgb: RGB
    color_on: bool

    @classmethod
    def from_frame(cls, raw: str) -> HoodState:
        """Decode a status frame, raise ValueError if it is not one."""
        data = bytes.fromhex(raw)
        if (
            len(data) != FRAME_LENGTH
            or data[0] != 0x48
            or data[1] != FRAME_LENGTH
            or sum(data[:-1]) % 256 != data[-1]
        ):
            raise ValueError(f"Not a status frame: {raw}")
        return cls(
            power=data[5] == 1,
            light=data[6] == 1,
            speed=data[7],
            filter_warning=data[10] == 1,
            rgb=(data[11], data[12], data[13]),
            color_on=data[15] == 1,
        )


def build_frame(command: bytes) -> str:
    """Wrap a command (ID and values) into a frame."""
    frame = bytes([0x48, len(command) + 5, 0x02, 0x00]) + command
    return (frame + bytes([sum(frame) % 256])).hex().upper()


class _Protocol(asyncio.DatagramProtocol):
    """Pass decoded messages on to the client."""

    def __init__(self, on_message: Callable[[dict[str, Any]], None]) -> None:
        self._on_message = on_message

    def datagram_received(self, data: bytes, addr: tuple[Any, ...]) -> None:
        """Handle a datagram."""
        try:
            message = json.loads(data.decode(errors="replace").strip("\x00\r\n "))
        except ValueError:
            return
        if isinstance(message, dict):
            self._on_message(message)

    def error_received(self, exc: Exception) -> None:
        """Ignore ICMP errors, the missing reply is handled as a timeout."""
        _LOGGER.debug("UDP error: %s", exc)


class HekrHood:
    """One hood in the local network."""

    def __init__(
        self, host: str, device_id: str, ctrl_key: str, port: int = PORT
    ) -> None:
        self._address = (host, port)
        self._device_id = device_id
        self._ctrl_key = ctrl_key
        self._transport: asyncio.DatagramTransport | None = None
        self._authenticated = False
        self._lock = asyncio.Lock()
        self._message_id = 0
        self._waiting: tuple[str, asyncio.Future[dict[str, Any]]] | None = None

    def close(self) -> None:
        """Close the socket."""
        if self._transport:
            self._transport.close()
        self._transport = None
        self._authenticated = False

    async def query(self) -> HoodState:
        """Read the current state."""
        async with self._lock:
            return await self._query()

    async def set_light(self, on: bool) -> HoodState:
        """Switch the white light."""
        return await self._command(
            bytes([CMD_LIGHT, on]), lambda state: state.light == on
        )

    async def set_speed(self, speed: int) -> HoodState:
        """Set the fan speed, 0 stops the fan."""
        return await self._command(
            bytes([CMD_SPEED, speed]), lambda state: state.speed == speed
        )

    async def power_off(self) -> HoodState:
        """Switch off the fan and all lights."""
        return await self._command(bytes([CMD_POWER, 0]), lambda state: not state.power)

    async def set_color(self, rgb: RGB) -> HoodState:
        """Switch the coloured light on with this colour."""
        return await self._command(
            bytes([CMD_COLOR, COLOR_ON, *rgb]),
            lambda state: state.color_on and state.rgb == rgb,
        )

    async def color_off(self, rgb: RGB) -> HoodState:
        """Switch the coloured light off, the hood keeps the colour."""
        return await self._command(
            bytes([CMD_COLOR, COLOR_OFF, *rgb]), lambda state: not state.color_on
        )

    async def reset_filter(self) -> HoodState:
        """Reset the filter warning."""
        return await self._command(
            bytes([CMD_FILTER, 0]), lambda state: not state.filter_warning
        )

    async def set_clock(self, now: time) -> HoodState:
        """Set the clock on the panel.

        The hood never reports its clock, so the effect cannot be checked. It
        beeps for each command, so there is no repeat.
        """
        async with self._lock:
            await self._connect()
            command = bytes([CMD_CLOCK, now.hour, now.minute, now.second])
            return await self._send(command) or await self._query()

    async def _command(
        self, command: bytes, done: Callable[[HoodState], bool]
    ) -> HoodState:
        """Send a command until the hood reports its effect.

        The hood only answers commands that change something and now and then
        loses one, so the state is read back and the command repeated.
        """
        async with self._lock:
            await self._connect()
            for _ in range(ATTEMPTS):
                state = await self._send(command) or await self._query()
                if done(state):
                    return state
        raise HekrError(f"The hood ignored the command {command.hex()}")

    async def _query(self) -> HoodState:
        """Read the state, sign in again if the hood has forgotten us."""
        await self._connect()
        for _ in range(2):
            if state := await self._send(bytes([CMD_QUERY])):
                return state
        self.close()
        await self._connect()
        if state := await self._send(bytes([CMD_QUERY])):
            return state
        self.close()
        raise HekrConnectionError("The hood does not report its state")

    async def _connect(self) -> None:
        """Open the socket and sign in."""
        if self._transport is None:
            loop = asyncio.get_running_loop()
            try:
                self._transport, _ = await loop.create_datagram_endpoint(
                    lambda: _Protocol(self._on_message), remote_addr=self._address
                )
            except OSError as err:
                raise HekrConnectionError(str(err)) from err
        if self._authenticated:
            return
        for _ in range(3):
            reply = await self._request("appDevAuth", "appDevAuthResp", AUTH_TIMEOUT)
            if reply is None:
                continue
            if reply.get("code") != 200:
                self.close()
                raise HekrAuthError(f"Sign-in rejected with code {reply.get('code')}")
            self._authenticated = True
            return
        self.close()
        raise HekrConnectionError("The hood does not answer")

    async def _send(self, command: bytes) -> HoodState | None:
        """Send a frame and return the state from the reply, if there is one."""
        reply = await self._request(
            "appSend", "devSend", REPLY_TIMEOUT, data={"raw": build_frame(command)}
        )
        if reply is None:
            return None
        try:
            return HoodState.from_frame(reply["params"]["data"]["raw"])
        except (KeyError, TypeError, ValueError) as err:
            _LOGGER.debug("Unexpected reply: %r", err)
            return None

    async def _request(
        self, action: str, reply_action: str, seconds: float, **params: Any
    ) -> dict[str, Any] | None:
        """Send a message and wait for the matching kind of reply."""
        if self._transport is None:
            return None
        self._message_id = self._message_id % 65535 + 1
        message = {
            "msgId": self._message_id,
            "action": action,
            "params": {
                "devTid": self._device_id,
                "ctrlKey": self._ctrl_key,
                "appTid": APP_ID,
                **params,
            },
        }
        future: asyncio.Future[dict[str, Any]] = (
            asyncio.get_running_loop().create_future()
        )
        self._waiting = (reply_action, future)
        self._transport.sendto(json.dumps(message).encode())
        try:
            async with asyncio.timeout(seconds):
                return await future
        except TimeoutError:
            return None
        finally:
            self._waiting = None

    def _on_message(self, message: dict[str, Any]) -> None:
        """Hand a reply to the request that waits for it."""
        if self._waiting is None:
            return
        action, future = self._waiting
        if message.get("action") == action and not future.done():
            future.set_result(message)
