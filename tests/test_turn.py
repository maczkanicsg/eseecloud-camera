import asyncio
import time

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.eseecloud_nvr import kp2p as k
from custom_components.eseecloud_nvr import turn, video
from custom_components.eseecloud_nvr.const import DOMAIN, POSITION_FIRST, POSITIONS_MOST

import pytest
import voluptuous as vol

from .test_all import setup

CAMERA = "camera.kamera_3"


@pytest.fixture(autouse=True)
def _no_memory(monkeypatch):
    async def nothing(self):
        pass

    monkeypatch.setattr(video.Memory, "run", nothing)
    monkeypatch.setattr(turn, "TURN_THERE", 0.1)


async def do(hass, action, **data):
    await hass.services.async_call(DOMAIN, action, {"entity_id": CAMERA, **data}, blocking=True)


def told(nvr):
    return [turn[1:] for turn in nvr.turns]


async def test_a_short_turn(hass, nvr, entry):
    await setup(hass, entry)
    await do(hass, "turn", direction="left", seconds=0.5)
    assert told(nvr) == [(2, k.TURN_LEFT, 4), (2, k.TURN_STOP, 0)]
    assert 0.45 < nvr.turns[1][0] - nvr.turns[0][0] < 0.8


async def test_a_finger_that_is_lifted_ends_it(hass, nvr, entry):
    await setup(hass, entry)
    held = hass.async_create_task(do(hass, "turn", direction="up", seconds=5))
    await asyncio.sleep(0.6)
    await do(hass, "turn", direction="stop")
    await held
    assert told(nvr)[0] == (2, k.TURN_UP, 4) and {t[1] for t in told(nvr)[1:]} == {k.TURN_STOP}
    assert nvr.turns[1][0] - nvr.turns[0][0] < 1


async def test_a_quick_tap_still_moves_a_little(hass, nvr, entry):
    await setup(hass, entry)
    held = hass.async_create_task(do(hass, "turn", direction="right", seconds=5))
    lifted = hass.async_create_task(do(hass, "turn", direction="stop"))
    await asyncio.gather(held, lifted)
    assert told(nvr)[:2] == [(2, k.TURN_RIGHT, 4), (2, k.TURN_STOP, 0)]
    assert 0.18 < nvr.turns[1][0] - nvr.turns[0][0] < 0.45


async def test_another_direction_takes_over(hass, nvr, entry):
    await setup(hass, entry)
    first = hass.async_create_task(do(hass, "turn", direction="left", seconds=5))
    await asyncio.sleep(0.4)
    await do(hass, "turn", direction="down", seconds=0.3)
    await first
    assert [t[1] for t in told(nvr)] == [k.TURN_LEFT, k.TURN_STOP, k.TURN_DOWN, k.TURN_STOP]


async def test_a_lost_connection_still_stops_the_camera(hass, nvr, entry):
    await setup(hass, entry)
    nvr.turn_drops = True
    await do(hass, "turn", direction="left", seconds=0.4)
    assert told(nvr) == [(2, k.TURN_LEFT, 4), (2, k.TURN_STOP, 0)]


async def test_an_unload_stops_the_camera(hass, nvr, entry):
    await setup(hass, entry)
    held = hass.async_create_task(do(hass, "turn", direction="left", seconds=5))
    await asyncio.sleep(0.4)
    held.cancel()
    await asyncio.gather(held, return_exceptions=True)
    assert told(nvr)[-1] == (2, k.TURN_STOP, 0)


async def test_refused_or_impossible(hass, nvr, entry):
    await setup(hass, entry)
    nvr.turn_answer = -5
    with pytest.raises(HomeAssistantError, match="refused"):
        await do(hass, "turn", direction="left")
    with pytest.raises(HomeAssistantError):
        await do(hass, "save_position", name="Egyik")
    assert hass.states.get(CAMERA).attributes["positions"] == []
    for wrong in ({"direction": "back"}, {"direction": "left", "seconds": 60}):
        with pytest.raises(vol.Invalid):
            await do(hass, "turn", **wrong)


async def test_positions(hass, nvr, entry, hass_storage):
    await setup(hass, entry)
    await do(hass, "save_position", name=" Alaphelyzet ")
    await do(hass, "save_position", name="Egyik")
    await do(hass, "save_position", name="egyik")  # again: the same place is used
    assert hass.states.get(CAMERA).attributes["positions"] == ["Alaphelyzet", "Egyik"]
    await do(hass, "go_to_position", name="EGYIK")
    first = POSITION_FIRST
    assert told(nvr) == [
        (2, k.TURN_POSITION_SET, first), (2, k.TURN_POSITION_SET, first + 1),
        (2, k.TURN_POSITION_SET, first + 1), (2, k.TURN_POSITION_GO, first + 1),
    ]  # fmt: skip
    with pytest.raises(ServiceValidationError):
        await do(hass, "go_to_position", name="Másik")
    assert await hass.config_entries.async_reload(entry.entry_id)  # they are still there
    await hass.async_block_till_done()
    assert hass.states.get(CAMERA).attributes["positions"] == ["Alaphelyzet", "Egyik"]
    await do(hass, "delete_position", name="Alaphelyzet")
    assert told(nvr)[-1] == (2, k.TURN_POSITION_CLEAR, first)
    await do(hass, "save_position", name="Másik")
    assert told(nvr)[-1] == (2, k.TURN_POSITION_SET, first)  # the free number again
    for n in range(POSITIONS_MOST - 2):
        await do(hass, "save_position", name=f"Hely {n}")
    with pytest.raises(ServiceValidationError):
        await do(hass, "save_position", name="Egy sok")
    key = f"{DOMAIN}.positions.{entry.entry_id}"
    assert key in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_a_turn_is_not_a_motion(hass, nvr, entry):
    await setup(hass, entry)
    motion = entry.runtime_data.motion
    motion._still[2] = object()
    motion.stirs[2] = object()
    before = time.monotonic()
    await do(hass, "turn", direction="left", seconds=0.2)
    assert 2 not in motion._still and 2 not in motion.stirs
    assert motion._looked[2] > before and motion._ready[2] > before
    assert motion._quiet_image(2) is None
