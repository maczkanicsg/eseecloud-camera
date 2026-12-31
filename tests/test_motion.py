import asyncio
import io
import json
import os
import time
from pathlib import Path
from typing import ClassVar

from homeassistant.helpers import entity_registry as er
from homeassistant.requirements import RequirementsNotFound
from PIL import Image
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.eseecloud_nvr import motion, video
from custom_components.eseecloud_nvr.const import NOTHING, PERSON
from custom_components.eseecloud_nvr.diagnostics import async_get_config_entry_diagnostics
from custom_components.eseecloud_nvr.kp2p import Frame

from .test_all import setup

import pytest

BOX = [0.4, 0.3, 0.5, 0.8]


def find(kind, score, box=BOX):
    return {"kind": kind, "score": score, "box": box}


async def until(hass, check, limit=5):
    end = time.monotonic() + limit
    while not check():
        assert time.monotonic() < end, "did not happen"
        await asyncio.sleep(0.02)
        await hass.async_block_till_done()


@pytest.fixture
def looks(monkeypatch):
    """Replace the recognition program: `looks.plan` gives the answers, the last one stays."""

    class Looks:
        plan: ClassVar = [[]]
        count = 0

    async def look(self, image):
        Looks.count += 1
        assert Image.open(io.BytesIO(image)).format == "JPEG"
        return Looks.plan.pop(0) if len(Looks.plan) > 1 else Looks.plan[0]

    Looks.plan, Looks.count = [[]], 0
    monkeypatch.setattr(motion.Eye, "look", look)
    return Looks


def told(hass, number=1):
    state = hass.states.get(f"event.kamera_{number}_felismeres")
    return state.attributes.get("event_type"), state.attributes.get("score")


async def moves(hass, nvr, channel=0, value=2):
    nvr.recording[channel] = value
    await until(hass, lambda: hass.states.get(f"binary_sensor.kamera_{channel + 1}_mozgas").state == ("on" if value == 2 else "off"))


async def test_person(hass, nvr, entry, looks):
    await setup(hass, entry)
    assert hass.states.get("binary_sensor.kamera_1_mozgas").state == "off" and told(hass) == (None, None)
    looks.plan = [[], [], [find("person", 0.81, [0.4, 0.3, 0.45, 0.5])]]
    await moves(hass, nvr)
    await until(hass, lambda: told(hass) == ("person", 81))
    assert hass.states.get("binary_sensor.kamera_2_mozgas").state == "off" and told(hass, 2) == (None, None)
    picture = Image.open(io.BytesIO(entry.runtime_data.motion.seen[0].image))
    assert picture.format == "JPEG" and picture.width < 1280  # cut out around the person
    before = hass.states.get("event.kamera_1_felismeres").state
    count = looks.count
    await asyncio.sleep(0.6)
    assert looks.count == count and hass.states.get("event.kamera_1_felismeres").state == before  # once is enough
    await moves(hass, nvr, value=1)
    looks.plan = [[find("person", 0.7)], []]  # the second one is the view from before
    await moves(hass, nvr)  # the next motion is told again
    await until(hass, lambda: told(hass) == ("person", 70))
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_gone_before_the_recorder_told(hass, nvr, entry, monkeypatch):
    """The recorder is seconds late: the person is only in the kept, small video."""
    widths = []

    async def look(self, image):
        widths.append(Image.open(io.BytesIO(image)).width)
        return [find("person", 0.66)] if widths[-1] == 640 else []

    monkeypatch.setattr(motion.Eye, "look", look)
    await setup(hass, entry)
    memory = entry.runtime_data.memory
    await until(hass, lambda: memory.seconds(0) > 0.5 and memory.seconds(1) > 0.5)
    await moves(hass, nvr)
    await until(hass, lambda: told(hass) == ("person", 66))
    assert widths[:2] == [1280, 640]  # a new picture first, then the video from before
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_memory(hass, nvr, entry, looks):
    await setup(hass, entry)
    memory = entry.runtime_data.memory
    await until(hass, lambda: memory.seconds(0) > 1.5)
    now = time.monotonic()
    found = await memory.pictures(0, 0.0)
    times = [when for when, _ in found]
    assert len(found) >= 7 and times == sorted(times, reverse=True) and now - times[0] < 0.5
    assert all(0.1 < a - b < 0.4 for a, b in zip(times, times[1:]))
    images = [Image.open(io.BytesIO(image)) for _, image in found]
    for image in images:
        image.load()
    assert {image.size for image in images} == {(640, 360)} and len({image.tobytes() for image in images}) == len(images)
    assert all(when > times[3] for when, _ in await memory.pictures(0, times[3]))  # nothing twice
    assert await memory.pictures(0, time.monotonic() + 1) == [] == await memory.pictures(7, 0.0)
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data["cameras"][0]["remembered_seconds"] >= 1
    assert await hass.config_entries.async_unload(entry.entry_id)


def test_memory_forgets(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(video.time, "monotonic", lambda: clock[0])
    memory = video.Memory("ffmpeg", None, tuple)
    for second in range(120):
        memory._keep(0, Frame(second % 10 == 0, "hevc", 1, b"x" * 1000))
        clock[0] += 1
    assert 20 <= memory.seconds(0) <= 40 and all(group[0][1].key for group in memory._groups[0])
    monkeypatch.setattr(video, "MEMORY_MOST", 5000)
    memory._keep(0, Frame(True, "hevc", 1, b"x"))
    assert len(memory._groups[0]) == 1


def seconds(stir, sizes, start=0):
    """Feed one size per second, 15 pictures each; return the seconds in which something stirred."""
    out = []
    for second, size in enumerate([*sizes, 0], start):
        for part in range(15):
            if stir.add(second + part / 15, Frame(False, "hevc", 15, b"x" * size)):
                out.append(second - 1)
        stir.add(second + 0.99, Frame(True, "hevc", 15, b"x" * 9000))  # key pictures do not count
    return out


def test_stir():
    stir = motion.Stir()
    calm = [50, 70, 45, 80, 60] * 12
    assert seconds(stir, calm) == [] and 50 <= stir.usual <= 70
    assert seconds(stir, [*calm[:10], 300, 500, *calm[:10]], 100) == [110, 111] and stir.times == 2
    assert seconds(stir, [400] * 300, 200)[-1] < 400  # what moves for minutes becomes usual
    assert seconds(motion.Stir(), [50] * 20 + [900]) == []  # the usual size is not known yet


async def stirs(hass, entry, channel=0):
    """Make it look as if something has just moved, without a word from the recorder."""
    watched = entry.runtime_data.motion
    await until(hass, lambda: channel in watched.stirs and entry.runtime_data.memory.seconds(channel) > 1)
    watched.stirs[channel].at = time.monotonic()


async def test_recorder_says_nothing(hass, nvr, entry, monkeypatch):
    """A person comes in, and only the size of the pictures shows it."""
    plan, widths = [[]], []

    async def look(self, image):
        widths.append(Image.open(io.BytesIO(image)).width)
        return plan.pop(0) if len(plan) > 1 else plan[0]

    monkeypatch.setattr(motion.Eye, "look", look)
    await setup(hass, entry)
    there = find("person", 0.62, [0.6, 0.3, 0.7, 0.8])
    plan[:] = [[], [find("person", 0.62)], [], [there], []]  # the oldest, a new one, the one from before, a new one
    await stirs(hass, entry)
    await until(hass, lambda: told(hass) == ("person", 62))
    assert set(widths[:2]) == {640} and hass.states.get("binary_sensor.kamera_1_mozgas").state == "off"
    before, count = hass.states.get("event.kamera_1_felismeres").state, len(widths)
    await stirs(hass, entry)  # still there
    await moves(hass, nvr)  # and now the recorder says it too
    await asyncio.sleep(0.8)
    assert len(widths) == count and hass.states.get("event.kamera_1_felismeres").state == before
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("finds", [[], [find("vehicle", 0.9)], [find("person", 0.9)]])
async def test_stir_is_silent(hass, nvr, entry, looks, finds):
    """Nothing, a car that drives by, or somebody who has been standing there all the time."""
    await setup(hass, entry)
    looks.plan = [finds]
    await stirs(hass, entry)
    await until(hass, lambda: looks.count > 2)
    await until(hass, lambda: entry.runtime_data.motion._looks[0].done())
    assert told(hass) == (None, None) and 0 not in entry.runtime_data.motion.seen
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert {"stirs", "usual_size"} <= set(data["cameras"][0])
    looks.plan = [[find("person", 0.7, [0.1, 0.1, 0.2, 0.4])], []]
    await moves(hass, nvr)  # the recorder is still listened to
    await until(hass, lambda: told(hass) == ("person", 70))
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("by_recorder", [True, False])
async def test_the_way_of_a_person(hass, nvr, entry, monkeypatch, by_recorder):
    """On request it is told where somebody came from and where he went."""
    way = [[0.4, 0.5, 0.5, 0.95], [0.5, 0.45, 0.6, 0.85], [0.6, 0.3, 0.7, 0.6], [0.8, 0.1, 0.9, 0.35]]
    plan = []

    async def look(self, image):
        return [find("person", 0.7, plan.pop(0))] if plan else []

    monkeypatch.setattr(motion.Eye, "look", look)
    ways = async_capture_events(hass, "eseecloud_nvr_path")
    await setup(hass, entry)
    await hass.services.async_call("eseecloud_nvr", "follow", {"channel": 1, "seconds": 60}, blocking=True)
    plan[:] = way

    async def happens():
        if by_recorder:
            await moves(hass, nvr, value=1)
            await moves(hass, nvr)
        else:
            await stirs(hass, entry)

    await until(hass, lambda: entry.runtime_data.memory.seconds(0) > 1.2)
    await happens()
    await until(hass, lambda: ways)
    assert told(hass) == ("person", 70)
    data = ways[0].data
    assert data["channel"] == 1 and data["from"] == [0.45, 0.95] and data["to"] == [0.85, 0.35]
    assert data["way"] == [[0.45, 0.95, 0.7], [0.55, 0.85, 0.7], [0.65, 0.6, 0.7], [0.85, 0.35, 0.7]]
    plan[:] = way[:2]
    await happens()  # too short to say anything
    await asyncio.sleep(1.5)
    assert len(ways) == 1
    await hass.services.async_call("eseecloud_nvr", "follow", {"channel": 1, "seconds": 0}, blocking=True)
    assert not entry.runtime_data.motion._follows(0)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_harmless(hass, nvr, entry, looks):
    await setup(hass, entry)
    looks.plan = [[find("animal", 0.33)]]  # too unsure
    await moves(hass, nvr)
    await asyncio.sleep(0.8)
    assert told(hass) == (None, None)  # as long as it moves somebody may still come
    await moves(hass, nvr, value=1)
    await until(hass, lambda: told(hass) == (NOTHING, None))
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_what_always_stands_there_is_left_out(hass, nvr, entry, looks):
    await setup(hass, entry)
    await until(hass, lambda: entry.runtime_data.images.last(0))
    car = find("vehicle", 0.9)
    looks.plan = [[car], [car], [car]]  # the second one is the view from before
    await moves(hass, nvr)
    await asyncio.sleep(0.8)
    await moves(hass, nvr, value=1)
    await until(hass, lambda: told(hass) == (NOTHING, None))
    await asyncio.sleep(0.3)
    looks.plan = [[car, find("person", 0.6, [0.7, 0.3, 0.75, 0.6])], [car], [car]]
    await moves(hass, nvr)
    await until(hass, lambda: told(hass) == ("person", 60))
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_car_then_the_person_with_it(hass, nvr, entry, looks):
    await setup(hass, entry)
    looks.plan = [[find("vehicle", 0.8)]]
    await moves(hass, nvr)
    await until(hass, lambda: told(hass) == ("vehicle", 80))
    looks.plan = [[find("vehicle", 0.8), find("person", 0.5, [0.1, 0.3, 0.2, 0.7])]]
    await until(hass, lambda: told(hass) == ("person", 50))
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_unsure_person_needs_two_pictures(hass, nvr, entry, looks):
    await setup(hass, entry)
    looks.plan = [[find("person", 0.35)], []]
    await moves(hass, nvr)
    await asyncio.sleep(0.8)
    await moves(hass, nvr, value=1)
    await until(hass, lambda: told(hass)[0])
    assert told(hass)[0] == NOTHING
    looks.plan = [[find("person", 0.35)], [find("person", 0.38, [0.6, 0.3, 0.7, 0.8])]]
    await moves(hass, nvr)
    await until(hass, lambda: told(hass) == ("person", 38))
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(("follow", "score"), [(False, 0.35), (True, 0.35), (True, 0.55)])
async def test_a_fixed_thing_is_nobody(hass, nvr, entry, monkeypatch, follow, score):
    """What looks a little like a person and never moves is not told, a walker at the same time is."""
    box, plan = find("person", score, [0.1, 0.1, 0.2, 0.3]), []
    looked = []

    async def look(self, image):
        looked.append(image)
        return [box, *([plan.pop(0)] if plan else [])]

    monkeypatch.setattr(motion.Eye, "look", look)
    ways = async_capture_events(hass, "eseecloud_nvr_path")
    await setup(hass, entry)
    if follow:
        await hass.services.async_call("eseecloud_nvr", "follow", {"channel": 1, "seconds": 60}, blocking=True)
    await until(hass, lambda: entry.runtime_data.memory.seconds(0) > 1.2)
    looked.clear()
    await moves(hass, nvr)
    await until(hass, lambda: len(looked) > 5)
    assert told(hass)[0] != "person" and not ways
    plan[:] = [find("person", score + 0.07, [0.4 + n / 10, 0.4, 0.5 + n / 10, 0.9]) for n in range(4)]
    await until(hass, lambda: told(hass)[0] == "person")
    assert told(hass)[1] == round(100 * score + 7)
    await moves(hass, nvr, value=1)
    if follow:
        await until(hass, lambda: ways)
        assert all(place[2] == round(score + 0.07, 3) for place in ways[0].data["way"])
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    ("score", "shape", "bottom", "kind"),
    [
        (0.35, 1.3, 0.8, NOTHING),  # an animal in the dark
        (0.55, 1.5, 0.8, NOTHING),
        (0.55, 0.5, 0.8, PERSON),
        (0.5, 1.2, 1.0, PERSON),  # near the camera, cut off by the edge
        (0.8, 1.3, 0.8, PERSON),  # somebody bending down, clearly seen
    ],
)
@pytest.mark.parametrize("follow", [False, True])
async def test_an_animal_is_no_person(hass, nvr, entry, monkeypatch, follow, score, shape, bottom, kind):
    count = 0

    async def look(self, image):
        nonlocal count
        count += 1
        left = 0.1 + count % 4 / 5  # it walks
        return [find("person", score, [left, 0.6, left + 0.1, bottom]) | {"shape": shape}]

    monkeypatch.setattr(motion.Eye, "look", look)
    ways = async_capture_events(hass, "eseecloud_nvr_path")
    await setup(hass, entry)
    if follow:
        await hass.services.async_call("eseecloud_nvr", "follow", {"channel": 1, "seconds": 60}, blocking=True)
    await until(hass, lambda: entry.runtime_data.memory.seconds(0) > 1.2)
    count = 0
    await moves(hass, nvr)
    if kind == PERSON:
        await until(hass, lambda: told(hass)[0] == PERSON)
    else:
        await until(hass, lambda: count > 5)
        await moves(hass, nvr, value=1)
        await asyncio.sleep(1)
        await hass.async_block_till_done()
        assert told(hass)[0] in (None, NOTHING) and not ways
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_trial_in_the_diagnostics(hass, nvr, entry, looks):
    await setup(hass, entry)
    await until(hass, lambda: all(entry.runtime_data.images.last(n) for n in range(4)))
    looks.plan = [[find("animal", 0.5)]]
    report = await async_get_config_entry_diagnostics(hass, entry)
    assert [t["channel"] for t in report["recognition"]["trial"]] == [1, 2, 3, 4]
    assert report["recognition"]["trial"][0]["finds"][0]["kind"] == "animal" and report["recognition"]["usable"]
    assert report["cameras"][0]["motion"] is False
    json.dumps(report)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_recorder_does_not_answer(hass, nvr, entry, looks):
    await setup(hass, entry)
    await moves(hass, nvr)
    nvr.password = "mas"
    await until(hass, lambda: not entry.runtime_data.motion.moving[0])
    nvr.password = "titok123"
    await until(hass, lambda: entry.runtime_data.motion.moving[0])
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_recorder_without_motion_report(hass, nvr, entry, looks):
    nvr.recording = {}
    await setup(hass, entry)
    assert not hass.states.async_entity_ids("binary_sensor") and not hass.states.async_entity_ids("event")
    assert len(hass.states.async_entity_ids("camera")) == 4
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_recognition_off(hass, nvr, entry, looks):
    await setup(hass, entry)
    assert len(hass.states.async_entity_ids("event")) == len(hass.states.async_entity_ids("image")) == 4
    hass.config_entries.async_update_entry(entry, options={"detect": False})
    await until(hass, lambda: not hass.states.async_entity_ids("event"))
    names = [e.domain for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)]
    assert sorted(set(names)) == ["binary_sensor", "camera"]
    await until(hass, lambda: hass.states.get("binary_sensor.kamera_1_mozgas"))
    await moves(hass, nvr)
    await asyncio.sleep(0.3)
    assert looks.count == 0
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_library_cannot_be_installed(hass, nvr, entry, monkeypatch):
    async def missing(*_):
        raise RequirementsNotFound("eseecloud_nvr", ["ncnn"])

    monkeypatch.setattr(motion, "async_process_requirements", missing)
    await setup(hass, entry)
    await moves(hass, nvr)
    await moves(hass, nvr, value=1)  # motion works all the same
    assert not entry.runtime_data.motion.eye.usable and told(hass) == (None, None)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_real_program(hass, pictures_of_people):
    eye = motion.Eye(hass)
    for image, kinds in pictures_of_people:
        assert [f["kind"] for f in await eye.look(image) if f["score"] > 0.45] == kinds
    first = eye._process
    assert await eye.look(b"no picture") is None and eye.usable and first.returncode is not None
    assert await eye.look(pictures_of_people[0][0]) is not None  # starts again by itself
    eye._process.kill()  # crashes
    assert await eye.look(pictures_of_people[0][0]) is None
    assert await eye.look(pictures_of_people[0][0]) is not None
    running = eye._process
    await eye.stop()
    assert running.returncode is not None


@pytest.fixture
def pictures_of_people():
    """Optional sample pictures, not included."""
    folder = Path(os.environ.get("SAMPLE_PICTURES", "does-not-exist"))
    if not folder.is_dir():
        pytest.skip("no sample pictures")
    return [((folder / name).read_bytes(), kinds) for name, kinds in json.loads((folder / "list.json").read_text()).items()]


def test_cut_out_stays_inside():
    data = io.BytesIO()
    Image.new("RGB", (2880, 1620), "green").save(data, "JPEG")
    for box in ([0, 0, 0.05, 0.2], [0.95, 0.7, 1, 1], [0, 0, 1, 1], [0.5, 0.5, 0.501, 0.501]):
        width, height = Image.open(io.BytesIO(motion._picture(data.getvalue(), find(PERSON, 1, box)))).size
        assert width >= 1100 and abs(width / height - 16 / 9) < 0.02
    assert Image.open(io.BytesIO(motion._picture(data.getvalue(), None))).size == (1280, 720)
