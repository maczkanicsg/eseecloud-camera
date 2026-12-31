import asyncio
import time

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.eseecloud_nvr import kp2p as k
from custom_components.eseecloud_nvr import coordinator, turn, video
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


async def test_the_picture_follows(hass, nvr, entry, monkeypatch):
    """After a turn the old picture does not count, however new it is."""
    monkeypatch.setattr(video, "IMAGE_OLD", 1.5)
    monkeypatch.setattr(coordinator, "TURN_SETTLE", 0.3)
    await setup(hass, entry)
    nvr_ = entry.runtime_data
    images = nvr_.images
    assert await images.get(2) and images.age(2) < 5
    before = images.taken(2)

    async def memory(channel, after):
        return [(time.monotonic(), b"small"), (time.monotonic() - 9, b"older")]

    monkeypatch.setattr(nvr_.memory, "pictures", memory)
    await do(hass, "turn", direction="left", seconds=0.2)
    assert images.age(2) == float("inf") and images.age(1) < 60
    await asyncio.sleep(0.5)  # small, from the running video
    assert await images.get(2) == await images.get(2, preview=True) == b"small"
    state = hass.states.get(CAMERA).attributes
    assert state["preview_time"] >= state["image_time"] == before.isoformat(timespec="seconds")
    await images.refresh(2)  # what the recorder has ready now may be from before
    assert images.taken(2) == before
    async with asyncio.timeout(5):
        while images.age(2) == float("inf"):
            await asyncio.sleep(0.05)
    assert images.taken(2) > before and await images.get(2) != b"small"


async def test_a_busy_recorder_is_asked_again(hass, nvr, entry, monkeypatch):
    monkeypatch.setattr(video, "IMAGE_OLD", 0.2)
    monkeypatch.setattr(video, "IMAGE_AGAIN", 0.2)
    monkeypatch.setattr(coordinator, "TURN_SETTLE", 0.1)
    await setup(hass, entry)
    images = entry.runtime_data.images
    await images.get(2)
    real, refused = k.LiveStream.picture, []

    async def picture(self, channel, stream):
        if channel == 2 and len(refused) < 3:
            refused.append(stream)
            raise k.Kp2pBusyError("busy")
        return await real(self, channel, stream)

    monkeypatch.setattr(k.LiveStream, "picture", picture)
    await do(hass, "turn", direction="left", seconds=0.2)
    async with asyncio.timeout(6):
        while images.age(2) == float("inf"):
            await asyncio.sleep(0.05)
    assert len(refused) == 3


async def test_live_video_in_hd_for_once(hass, nvr, entry, monkeypatch, tmp_path):
    monkeypatch.setattr(coordinator, "LIVE_CHOICE", 0.4)
    monkeypatch.setattr(video.LiveBridge, "LINGER", 0.5)
    await setup(hass, entry)
    nvr_ = entry.runtime_data

    def quality():
        return hass.states.get(CAMERA).attributes["live_quality"]

    assert quality() == "sd"
    await do(hass, "live_quality", quality="hd")
    assert quality() == "hd" and nvr_.live_quality(1) == "sd"
    await asyncio.sleep(0.6)
    await hass.async_block_till_done()
    assert quality() == "sd"  # nobody came
    # the same viewer goes on: first in the usual quality, then sharp, then as before
    host = (await nvr_.async_live_url(2)).removeprefix("tcp://").split(":")
    reader, writer = await asyncio.open_connection(*host)
    got = bytearray()

    async def read():
        while data := await reader.read(65536):
            got.extend(data)

    reading = asyncio.create_task(read())
    async with asyncio.timeout(10):
        while len(got) < 20000:
            await asyncio.sleep(0.05)
    await do(hass, "live_quality", quality="hd")
    assert quality() == "hd"
    await asyncio.sleep(1.5)
    await do(hass, "live_quality", quality="sd")
    await asyncio.sleep(1)
    assert quality() == "sd" and not reading.done()
    # what cannot be had changes nothing
    monkeypatch.setattr(video, "LIVE_SWITCH", 1.5)
    nvr.busy = {0}  # the sharp one
    with pytest.raises(HomeAssistantError):
        await do(hass, "live_quality", quality="hd")
    size = len(got)
    await asyncio.sleep(0.5)
    assert quality() == "sd" and len(got) > size
    nvr.busy = set()
    await do(hass, "live_quality", quality="hd")
    writer.close()
    await reading
    async with asyncio.timeout(5):
        while quality() == "hd":
            await asyncio.sleep(0.05)
    assert not nvr_._bridges[2].running
    (tmp_path / "all.ts").write_bytes(got)
    probe = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-show_entries", "frame=width,pts_time", "-of", "csv=p=0",
        str(tmp_path / "all.ts"), stdout=asyncio.subprocess.PIPE,
    )  # fmt: skip
    lines = [line.split(",")[:2] for line in (await probe.communicate())[0].decode().split()]
    widths = [width for _, width in lines]
    order = [w for n, w in enumerate(widths) if n == 0 or widths[n - 1] != w]
    assert order[:3] == ["640", "1280", "640"]
    times = [float(when) for when, _ in lines]
    assert all(0 < b - a < 2 for a, b in zip(times, times[1:], strict=False))
    with pytest.raises(vol.Invalid):
        await do(hass, "live_quality", quality="4k")
