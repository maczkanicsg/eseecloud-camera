import asyncio
import time
from datetime import timedelta
from pathlib import Path

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.eseecloud_nvr import album, const, motion
from custom_components.eseecloud_nvr.const import (
    ANIMAL,
    CLEAR,
    NOTHING,
    PERSON,
    SURE,
    SURE_STEPS,
    VEHICLE,
)
from custom_components.eseecloud_nvr.lessons import Lessons

from .test_alerts import PICTURE, _quick, begin, phones, sees  # noqa: F401
from .test_motion import find, looks, moves, told, until  # noqa: F401


async def ask(hass, client, **message):
    await client.send_json_auto_id(message)
    return await client.receive_json()


async def pictures(hass, client, **more):
    answer = await ask(hass, client, type="eseecloud_nvr/album", **more)
    assert answer["success"], answer
    return answer["result"]


def files(hass, entry):
    where = album.folder(hass, entry.entry_id)
    return sorted(p.name for p in where.glob("*")) if where.is_dir() else []


@pytest.fixture(autouse=True)
def _own_cache(hass, tmp_path, monkeypatch):
    monkeypatch.setattr(hass.config, "cache_path", lambda *path: str(tmp_path.joinpath(*path)))


async def nothing_seen(hass, entry, channel=0, hint=None):
    await entry.runtime_data.motion._announce(channel, None, PICTURE, hint)
    await hass.async_block_till_done(wait_background_tasks=False)
    await asyncio.sleep(0.05)


async def test_quiet_message_if_nobody_is_recognised(hass, nvr, entry, phones):  # noqa: F811
    await begin(hass, entry, indoor=["3"])
    await nothing_seen(hass, entry)
    data = phones["a"][0].data
    assert data["title"] == "❔ Mozgás: Kamera 1"
    assert data["message"].endswith(". Nem tudom, mi volt. Senki nincs otthon.")
    assert data["data"]["push"] == {"interruption-level": "passive"} and data["data"]["image"]
    quiet = data["data"]["tag"]
    await sees(hass, entry, PERSON)  # a person right after it is told, loudly, and in its own place
    data = phones["a"][1].data["data"]
    assert data["push"] == {"interruption-level": "time-sensitive"} and data["tag"] != quiet
    await sees(hass, entry, ANIMAL, 1)
    assert phones["a"][2].data["message"].endswith("Állatnak látszik. Senki nincs otthon.")
    await sees(hass, entry, ANIMAL, 2)  # an animal indoors is at home there
    assert len(phones["a"]) == 3
    await nothing_seen(hass, entry, 1)  # but something else may be told
    await nothing_seen(hass, entry, 1)  # not again and again
    assert len(phones["a"]) == 4


async def test_quiet_message_can_be_switched_off(hass, nvr, entry, phones):  # noqa: F811
    await begin(hass, entry, unknown=False)
    await nothing_seen(hass, entry)
    await sees(hass, entry, ANIMAL)
    assert not phones["a"] and not files(hass, entry)


async def test_pictures_are_kept_and_shown(hass, nvr, entry, phones, hass_ws_client, hass_client, hass_client_no_auth):  # noqa: F811
    await begin(hass, entry)
    client = await hass_ws_client(hass)
    assert await pictures(hass, client) == {
        "today": (today := dt_util.now().date().isoformat()), "day": today, "days": [[today, 0]], "keeps": 7, "everything": False, "pictures": [],
    }  # fmt: skip
    await sees(hass, entry, PERSON)
    await nothing_seen(hass, entry, 1)
    await until(hass, lambda: len(files(hass, entry)) == 4)
    found = await pictures(hass, client)
    assert found["days"] == [[today, 2]]
    assert [(p["camera"], p["kind"], p["what"]) for p in found["pictures"]] == [
        ("camera.kamera_2", NOTHING, None), ("camera.kamera_1", PERSON, None),
    ]  # fmt: skip
    only = await pictures(hass, client, cameras=["camera.kamera_1"])
    assert [p["camera"] for p in only["pictures"]] == ["camera.kamera_1"]
    assert (await pictures(hass, client, day="2020-01-01"))["pictures"] == []
    url = f"/api/eseecloud_nvr/album/{entry.entry_id}/{only['pictures'][0]['id']}"
    web = await hass_client()
    big, small = await web.get(url), await web.get(f"{url}?small")
    assert big.status == small.status == 200 and await big.read() == entry.runtime_data.motion.seen[0].image
    assert small.headers["Cache-Control"].startswith("private")
    assert (await web.get(url.replace(entry.entry_id, "other"))).status == 404
    assert (await web.get(f"/api/eseecloud_nvr/album/{entry.entry_id}/..%2F..%2Fsecrets")).status in (400, 404)
    assert (await (await hass_client_no_auth()).get(url)).status == 401
    # still there after a restart; what nobody knows is deleted
    stray = album.folder(hass, entry.entry_id) / "1-1.jpg"
    stray.write_bytes(b"x")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len((await pictures(hass, client))["pictures"]) == 2 and not stray.exists()


async def test_nothing_is_kept_while_somebody_is_at_home_or_it_is_muted(hass, nvr, entry, phones):  # noqa: F811
    await begin(hass, entry)
    hass.states.async_set("person.anna", "home")
    await hass.async_block_till_done()
    await sees(hass, entry, PERSON)
    await nothing_seen(hass, entry, 1)
    assert not files(hass, entry) and not entry.runtime_data.album.all()


async def test_old_pictures_go(hass, nvr, entry, phones, monkeypatch):  # noqa: F811
    await begin(hass, entry, keep="3")
    await sees(hass, entry, PERSON)
    await until(hass, lambda: len(files(hass, entry)) == 2)
    kept = entry.runtime_data.album
    kept._pictures[kept.all()[0]["id"]]["at"] -= 3 * 86400 - 1800
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=1, seconds=2))
    await hass.async_block_till_done(wait_background_tasks=False)
    assert len(files(hass, entry)) == 2  # still half an hour, by the real clock
    kept._pictures[kept.all()[0]["id"]]["at"] -= 1801
    await kept.tidy()
    assert not files(hass, entry) and not kept.all()
    # too many: the oldest goes
    monkeypatch.setattr(album, "ALBUM_MOST", 2)
    for channel in (1, 2, 3):
        await nothing_seen(hass, entry, channel)
    await until(hass, lambda: len(files(hass, entry)) == 4)
    assert [p["channel"] for p in kept.all()] == [2, 3]
    # none at all: what was there goes too
    hass.config_entries.async_update_entry(entry, options={**entry.options, "keep": "0"})
    await hass.async_block_till_done()
    await until(hass, lambda: not files(hass, entry))
    monkeypatch.setattr(const, "ALERT_PAUSE", {})
    await sees(hass, entry, PERSON)
    assert not files(hass, entry)


async def test_everything_goes_with_the_recorder(hass, nvr, entry, phones, hass_storage):  # noqa: F811
    await begin(hass, entry)
    await sees(hass, entry, PERSON)
    await until(hass, lambda: len(files(hass, entry)) == 2)
    about = entry.runtime_data.album.all()[0]
    await entry.runtime_data.lessons.tell(about, PERSON)
    assert any("lessons" in key for key in hass_storage)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert not Path(album.folder(hass, entry.entry_id)).exists()
    assert not [key for key in hass_storage if key.startswith("eseecloud_nvr.")]


async def test_answers(hass, nvr, entry, phones, hass_ws_client):  # noqa: F811
    await begin(hass, entry)
    await sees(hass, entry, PERSON)
    await until(hass, lambda: len(files(hass, entry)) == 2)
    client = await hass_ws_client(hass)
    shot = (await pictures(hass, client))["pictures"][0]
    say = {"type": "eseecloud_nvr/album/what", "entry": shot["entry"], "picture": shot["id"]}
    for what in (ANIMAL, NOTHING, None):
        assert (await ask(hass, client, **say, what=what))["success"]
        assert (await pictures(hass, client))["pictures"][0]["what"] == what
    assert not (await ask(hass, client, **say, what="ghost"))["success"]
    assert not (await ask(hass, client, **{**say, "picture": "none"}, what=PERSON))["success"]


async def told_or_not(hass, client):
    return [(p["kind"], p["told"]) for p in (await pictures(hass, client))["pictures"]]


async def test_everything_is_kept_if_asked_for(hass, nvr, entry, phones, hass_ws_client):  # noqa: F811
    """Also what was silent: with somebody at home, muted, or just told."""
    await begin(hass, entry, keep_all=True)
    client = await hass_ws_client(hass)
    await sees(hass, entry, PERSON)
    await sees(hass, entry, PERSON)  # told a moment ago
    hass.states.async_set("person.anna", "home")
    await hass.async_block_till_done()
    await sees(hass, entry, VEHICLE, 1)
    await nothing_seen(hass, entry, 2)
    await until(hass, lambda: len(files(hass, entry)) == 8)
    assert len(phones["a"]) == 1
    assert (await pictures(hass, client))["everything"]
    assert await told_or_not(hass, client) == [
        (NOTHING, False), (VEHICLE, False), (PERSON, False), (PERSON, True),
    ]  # fmt: skip
    shot = (await pictures(hass, client))["pictures"][0]
    say = {"type": "eseecloud_nvr/album/what", "entry": shot["entry"], "picture": shot["id"]}
    assert (await ask(hass, client, **say, what=PERSON))["success"]  # it can be taught


async def test_everything_is_kept_without_any_alerts(hass, nvr, entry, phones, hass_ws_client):  # noqa: F811
    await begin(hass, entry, keep_all=True, alerts=False)
    assert entry.runtime_data.alerts is None
    await sees(hass, entry, PERSON)
    await until(hass, lambda: len(files(hass, entry)) == 2)
    assert await told_or_not(hass, await hass_ws_client(hass)) == [(PERSON, False)]
    assert not phones["a"]


@pytest.mark.parametrize("everything", [True, False])
async def test_who_was_nearly_recognised(hass, nvr, entry, looks, monkeypatch, everything):  # noqa: F811
    """The recorder said nothing and it was not sure: no event, but one picture to teach from."""
    from .test_all import setup

    await setup(hass, entry)
    hass.config_entries.async_update_entry(entry, options={**entry.options, "keep_all": everything})
    await hass.async_block_till_done()
    nvr_ = entry.runtime_data
    now = time.monotonic()

    async def past(channel, after):
        return [(now + 1, PICTURE), (now, PICTURE), (now - 1, PICTURE)] if after < now else []

    monkeypatch.setattr(nvr_.memory, "pictures", past)
    monkeypatch.setattr(motion, "STIR_WAIT", 0)
    monkeypatch.setattr(motion, "STIR_PAUSE", 0.01)
    looks.plan = [[], [find(PERSON, 0.28)], []]
    nvr_.motion.stirs[0] = type("Stir", (), {"at": float("-inf")})()
    await nvr_.motion._look(0, own=True)
    await asyncio.sleep(0.1)
    await hass.async_block_till_done(wait_background_tasks=False)
    kept = nvr_.album.all()
    assert 0 not in nvr_.motion.seen
    assert len(kept) == everything
    if everything:
        assert kept[0]["hint"]["score"] == 0.28 and not kept[0]["told"] and kept[0]["kind"] == NOTHING
        assert not nvr_.album.wants_near(0) and nvr_.album.wants_near(1)  # not one after the other


def shot(number, score, what=None, *, channel=0, kind=PERSON, box=None, hint=None, view=""):
    seen = None if kind == NOTHING else find(kind, score, box or [0.1 * number, 0.2, 0.1 * number + 0.05, 0.6])
    return {"id": f"{number}-{channel}", "channel": channel, "view": view, "find": seen, "hint": hint}


async def learn(hass, answers):
    lessons = Lessons(hass, "x")
    await lessons.load()
    for number, (score, what) in enumerate(answers):
        await lessons.tell(shot(number, score), what)
    return lessons


@pytest.mark.parametrize(
    ("answers", "sure"),
    [
        ([], 0.45),
        ([(0.5, NOTHING), (0.5, NOTHING)], 0.45),  # too few
        ([(0.52, ANIMAL)] * 4, 0.55),  # often wrong: stricter
        ([(0.52, ANIMAL)] * 4 + [(0.5, PERSON)] * 2, 0.45),  # but then people would be missed
        ([(0.36, PERSON)] * 3, 0.35),  # often missed: keener
        ([(0.8, PERSON)] * 9, 0.45),  # all is well
        ([(0.62, NOTHING)] * 150, 0.65),  # as strict as it can get
        ([(0.69, NOTHING)] * 150, 0.45),  # stricter would not help
        ([(0.05, PERSON)] * 150, 0.45),  # nothing would help
    ],
)
async def test_how_sure_it_has_to_be(hass, answers, sure):
    lessons = await learn(hass, answers)
    assert lessons.sure(0) == sure and lessons.sure(1) == SURE[PERSON]  # each camera for itself
    assert lessons.maybe(0) == round(sure - 0.15, 2)
    assert max(SURE_STEPS) < CLEAR


async def test_things_at_their_place(hass):
    lessons = await learn(hass, [])
    box = [0.5, 0.2, 0.6, 0.5]
    await lessons.tell(shot(1, 0.5, box=box), NOTHING)
    assert lessons.thing(0, find(PERSON, 0.55, box))
    assert not lessons.thing(0, find(PERSON, 0.68, box))  # surer than ever: somebody is there
    assert not lessons.thing(0, find(PERSON, 0.5, [0.2, 0.2, 0.3, 0.5]))
    assert not lessons.thing(1, find(PERSON, 0.5, box)) and not lessons.thing(0, find(VEHICLE, 0.5, box))
    # a camera that was turned looks at other things, until it is back at a saved position
    await lessons.named(0, "A")
    assert lessons.thing(0, find(PERSON, 0.55, box))
    await lessons.turned(0, None)
    assert not lessons.thing(0, find(PERSON, 0.55, box))
    await lessons.turned(0, "A")
    assert lessons.thing(0, find(PERSON, 0.55, box))
    # it is remembered, and can be taken back
    again = Lessons(hass, "x")
    await again.load()
    assert again.thing(0, find(PERSON, 0.55, box)) and again.what("1-0") == NOTHING
    # a real person was at this place once: nothing is left out there any more
    await again.tell(shot(2, 0.5, box=box, view="A"), PERSON)
    assert not again.thing(0, find(PERSON, 0.55, box))
    await again.tell(shot(2, 0.5), None)
    assert again.thing(0, find(PERSON, 0.55, box))


@pytest.mark.parametrize(("score", "expected"), [(0.5, NOTHING), (0.75, PERSON)])
async def test_learned_things_never_hide_who_is_clearly_there(hass, nvr, entry, looks, score, expected):  # noqa: F811
    from .test_all import setup

    await setup(hass, entry)
    box = [0.5, 0.2, 0.6, 0.5]
    await entry.runtime_data.lessons.tell(shot(1, 0.69, box=box), NOTHING)
    looks.plan = [[], [], [find(PERSON, score, box)]]
    await moves(hass, nvr)
    await moves(hass, nvr, value=1)
    await until(hass, lambda: told(hass)[0] == expected)


async def test_keener_after_missed_people(hass, nvr, entry, looks):  # noqa: F811
    from .test_all import setup

    await setup(hass, entry)
    weak = find(PERSON, 0.37)
    looks.plan = [[], [], [weak]]
    await moves(hass, nvr)
    await moves(hass, nvr, value=1)
    await until(hass, lambda: told(hass)[0] == NOTHING)
    seen = entry.runtime_data.motion.seen[0]
    assert seen.find is None and seen.hint["score"] == 0.37
    for number in range(3):
        await entry.runtime_data.lessons.tell(shot(number, 0, kind=NOTHING, hint=weak), PERSON)
    assert entry.runtime_data.lessons.sure(0) == 0.35
    entry.runtime_data.motion._still.clear()
    looks.plan = [[weak], []]  # the second one is the view from before
    await moves(hass, nvr)
    await until(hass, lambda: told(hass) == (PERSON, 37))
