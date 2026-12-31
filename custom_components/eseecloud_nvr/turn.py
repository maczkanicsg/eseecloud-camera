"""Turning a camera, and the positions that are saved for it."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from contextlib import suppress
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from .const import DOMAIN, POSITION_FIRST, POSITIONS_MOST, TURN_LEAST, TURN_SPEED, TURN_THERE
from .kp2p import (
    TURN_DOWN,
    TURN_LEFT,
    TURN_POSITION_CLEAR,
    TURN_POSITION_GO,
    TURN_POSITION_SET,
    TURN_RIGHT,
    TURN_STOP,
    TURN_UP,
    Kp2pError,
    LiveStream,
)

_LOGGER = logging.getLogger(__name__)
STOP = "stop"
DIRECTIONS = {"up": TURN_UP, "down": TURN_DOWN, "left": TURN_LEFT, "right": TURN_RIGHT}


class Turner:
    """Turns the cameras of one recorder.

    A camera turns until it is told to stop. So "stop" is sent whatever happens in between, on a
    second connection if the first one is lost, and nobody can let it turn for longer than asked.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        connect: Callable[[], LiveStream],
        turned: Callable[[int, str | None], None],
        named: Callable[[int, str], None],
    ) -> None:
        self._connect = connect
        self._turned = turned  # called with the channel and the position after every movement
        self._named = named  # called when the place where it looks now gets a name
        self._store: Store[dict[str, list[dict[str, Any]]]] = Store(
            hass, 1, f"{DOMAIN}.positions.{entry_id}"
        )
        self._positions: dict[int, list[dict[str, Any]]] = {}
        self._locks: dict[int, asyncio.Lock] = {}
        self._ends: dict[int, asyncio.Event] = {}  # the movement that was asked for last

    async def load(self) -> None:
        """Read the names of the saved positions."""
        self._positions = {int(k): v for k, v in (await self._store.async_load() or {}).items()}

    async def forget(self) -> None:
        """Remove the names, together with the recorder."""
        await self._store.async_remove()

    def positions(self, channel: int) -> list[str]:
        """Return the names of the saved positions of a camera."""
        return [position["name"] for position in self._positions.get(channel, [])]

    async def turn(self, channel: int, direction: str, seconds: float) -> None:
        """Turn for so long, or until the next request for this camera."""
        end = asyncio.Event()
        if previous := self._ends.get(channel):
            previous.set()
        self._ends[channel] = end
        async with self._locks.setdefault(channel, asyncio.Lock()):
            if direction == STOP:
                await self._send(channel, TURN_STOP)
                return
            try:
                async with self._connect() as line:
                    try:
                        self._check(await line.turn(channel, DIRECTIONS[direction], TURN_SPEED))
                        started = time.monotonic()
                        await asyncio.sleep(min(TURN_LEAST, seconds))
                        with suppress(TimeoutError):
                            async with asyncio.timeout(started + seconds - time.monotonic()):
                                await end.wait()
                    finally:
                        await self._stop(line, channel)
            except Kp2pError as err:
                raise HomeAssistantError(f"The camera could not be turned: {err}") from err
            finally:
                self._turned(channel, None)

    async def go(self, channel: int, name: str) -> None:
        """Turn to a saved position."""
        position = self._find(channel, name)
        if previous := self._ends.pop(channel, None):
            previous.set()
        async with self._locks.setdefault(channel, asyncio.Lock()):
            await self._send(channel, TURN_POSITION_GO, position["number"])
        self._turned(channel, position["name"])
        await asyncio.sleep(TURN_THERE)  # it is on its way now
        self._turned(channel, position["name"])

    async def save(self, channel: int, name: str) -> None:
        """Save where the camera looks now. A name that exists is saved again."""
        saved = self._positions.setdefault(channel, [])
        old = next((p for p in saved if p["name"].casefold() == name.casefold()), None)
        numbers = range(POSITION_FIRST, POSITION_FIRST + POSITIONS_MOST)
        free = [n for n in numbers if n not in {p["number"] for p in saved}]
        if not old and not free:
            raise ServiceValidationError(f"At most {POSITIONS_MOST} positions can be saved")
        number = old["number"] if old else free[0]
        async with self._locks.setdefault(channel, asyncio.Lock()):
            await self._send(channel, TURN_POSITION_SET, number)
        if not old:
            saved.append({"number": number, "name": name})
        self._named(channel, old["name"] if old else name)
        await self._keep()

    async def delete(self, channel: int, name: str) -> None:
        """Forget a saved position."""
        position = self._find(channel, name)
        async with self._locks.setdefault(channel, asyncio.Lock()):
            await self._send(channel, TURN_POSITION_CLEAR, position["number"])
        self._positions[channel].remove(position)
        await self._keep()

    async def _keep(self) -> None:
        await self._store.async_save({str(k): v for k, v in self._positions.items() if v})

    def _find(self, channel: int, name: str) -> dict[str, Any]:
        for position in self._positions.get(channel, []):
            if position["name"].casefold() == name.casefold():
                return position
        raise ServiceValidationError(f"There is no saved position called {name}")

    @staticmethod
    def _check(result: int) -> None:
        if result:
            raise Kp2pError(f"the recorder refused it ({result})")

    async def _send(self, channel: int, action: int, value: int = 0) -> None:
        try:
            async with self._connect() as line:
                self._check(await line.turn(channel, action, value))
        except Kp2pError as err:
            raise HomeAssistantError(f"The camera did not take the command: {err}") from err

    async def _stop(self, line: LiveStream, channel: int) -> None:
        try:
            await line.turn(channel, TURN_STOP)
        except Kp2pError as err:
            _LOGGER.debug("Stopping channel %s on a new connection: %s", channel + 1, err)
            async with self._connect() as other:
                await other.turn(channel, TURN_STOP)
