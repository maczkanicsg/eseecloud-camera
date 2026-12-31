import asyncio
import json
from datetime import timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.selector import DeviceSelector
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.eseecloud_nvr import alerts, video
from custom_components.eseecloud_nvr.const import DOMAIN
from custom_components.eseecloud_nvr.diagnostics import async_get_config_entry_diagnostics
from custom_components.eseecloud_nvr.words import WORDS

from .test_all import setup
from .test_motion import find, looks, until  # noqa: F401

import pytest

SENSOR = "sensor.eseecloud_k8510_w_kamerak_jelzese"
WHO = ["person.anna", "device_tracker.auto"]
BASE = {"alerts": True, "phones": ["a", "b"], "presence": WHO}


@pytest.fixture(autouse=True)
def _quick(monkeypatch):
    async def nothing(self):
        pass

    monkeypatch.setattr(video.Memory, "run", nothing)
    monkeypatch.setattr(alerts, "ALERT_LEFT", 0.0)


@pytest.fixture
def phones(hass, monkeypatch):
    monkeypatch.setattr(alerts, "_service", lambda _, phone: None if phone == "gone" else f"mobile_app_{phone}")
    return {name: async_mock_service(hass, "notify", f"mobile_app_{name}") for name in "ab"}


async def begin(hass, entry, **options):
    for who in WHO:
        hass.states.async_set(who, "not_home", {"friendly_name": who.split(".")[1].title()})
    hass.config.components.add("mobile_app")
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={**BASE, **options})
    hass.config.language = "hu"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def sees(hass, entry, kind, channel=0):
    """The recognition found something."""
    await entry.runtime_data.motion._announce(channel, find(kind, 0.8), PICTURE)
    await hass.async_block_till_done(wait_background_tasks=False)
    await asyncio.sleep(0.05)


def _picture():
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (320, 180)).save(out, "JPEG")
    return out.getvalue()


PICTURE = _picture()


def state(hass):
    return hass.states.get(SENSOR)


async def press(hass, action):
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await until(hass, lambda: True)
    await hass.async_block_till_done()


async def test_everybody_is_told_with_picture_and_buttons(hass, nvr, entry, phones):
    await begin(hass, entry)
    assert state(hass).state == "active" and state(hass).attributes["at_home"] == []
    await sees(hass, entry, "person")
    assert len(phones["a"]) == len(phones["b"]) == 1
    told = phones["a"][0].data
    assert told["title"] == "🚨 Ember: Kamera 1" and told["message"].endswith(". Senki nincs otthon.")
    data = told["data"]
    assert data["image"] == "/api/image_proxy/image.kamera_1_utolso_mozgas"
    assert data["url"] == "/?more-info-entity-id=camera.kamera_1" and data["push"] == {"interruption-level": "time-sensitive"}
    assert [a["title"] for a in data["actions"]] == ["Ismerős, némítás 1 órára", "Ismerős, némítás 3 órára"]


async def test_silent_while_one_of_them_is_at_home(hass, nvr, entry, phones):
    await begin(hass, entry)
    hass.states.async_set("device_tracker.auto", "home", {"friendly_name": "Auto"})
    await hass.async_block_till_done()
    assert state(hass).state == "home" and state(hass).attributes["at_home"] == ["Auto"]
    await sees(hass, entry, "person")
    assert not phones["a"]
    hass.states.async_set("device_tracker.auto", "unavailable")  # unknown is not at home
    await hass.async_block_till_done()
    assert state(hass).state == "active"
    await sees(hass, entry, "person", 1)
    assert len(phones["a"]) == 1


async def test_who_has_just_left_is_not_told(hass, nvr, entry, phones, monkeypatch):
    await begin(hass, entry)
    monkeypatch.setattr(alerts, "ALERT_LEFT", 60.0)
    await sees(hass, entry, "person")
    assert len(phones["a"]) == 1  # nobody has left yet
    hass.states.async_set("person.anna", "home")
    await hass.async_block_till_done()
    hass.states.async_set("person.anna", "not_home")
    await hass.async_block_till_done()
    await sees(hass, entry, "person", 1)
    assert len(phones["a"]) == 1


@pytest.mark.parametrize(
    ("entity", "there", "away"),
    [("zone.haz", "1", "0"), ("input_boolean.vendeg", "on", "off"), ("binary_sensor.wifi", "on", "unknown")],
)
async def test_zone_and_switch(hass, nvr, entry, phones, entity, there, away):
    hass.states.async_set(entity, there)
    await begin(hass, entry, presence=[entity])
    assert state(hass).state == "home"
    hass.states.async_set(entity, away)
    await hass.async_block_till_done()
    assert state(hass).state == "active"


async def test_without_presence_it_always_tells(hass, nvr, entry, phones):
    await begin(hass, entry, presence=[])
    await sees(hass, entry, "person")
    assert "otthon" not in phones["a"][0].data["message"]


async def test_kinds_cameras_and_indoor(hass, nvr, entry, phones):
    await begin(hass, entry, cameras=["1", "3"], indoor=["3"], open="/lovelace/kamerak", unknown=False)
    await sees(hass, entry, "animal")  # not wanted
    await sees(hass, entry, "person", 1)  # not this camera
    await sees(hass, entry, "vehicle", 2)  # indoors: people only
    assert not phones["a"]
    await sees(hass, entry, "person", 2)
    await sees(hass, entry, "vehicle")
    assert [c.data["title"] for c in phones["a"]] == ["🚨 Ember: Kamera 3", "🚗 Jármű: Kamera 1"]
    assert phones["a"][0].data["data"]["url"] == "/lovelace/kamerak"


async def test_not_again_and_again(hass, nvr, entry, phones, monkeypatch):
    await begin(hass, entry)
    await sees(hass, entry, "vehicle")
    await sees(hass, entry, "vehicle")
    await sees(hass, entry, "person")  # more important than the car: told
    await sees(hass, entry, "person")
    await sees(hass, entry, "vehicle")
    assert len(phones["a"]) == 2
    monkeypatch.setitem(alerts.ALERT_PAUSE, "person", 0.0)
    await sees(hass, entry, "person")
    assert len(phones["a"]) == 3


async def test_mute_by_button_for_everybody(hass, nvr, entry, phones):
    await begin(hass, entry)
    await sees(hass, entry, "person")
    one, three = (a["action"] for a in phones["a"][0].data["data"]["actions"])
    await press(hass, "SOMETHING_ELSE")
    assert state(hass).state == "active"
    await press(hass, three)
    assert state(hass).state == "muted" and phones["b"][-1].data["title"].startswith("🔕 Kamerák némítva ")
    left = dt_util.parse_datetime(state(hass).attributes["until"]) - dt_util.utcnow()
    assert timedelta(hours=2, minutes=59) < left <= timedelta(hours=3)
    count = len(phones["a"])
    await sees(hass, entry, "person", 1)
    assert len(phones["a"]) == count
    await press(hass, phones["b"][-1].data["data"]["actions"][0]["action"])
    assert state(hass).state == "active" and phones["a"][-1].data["title"] == "🔔 A kamerák újra jeleznek"
    await press(hass, one)

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=1, seconds=2))
    await hass.async_block_till_done()
    assert state(hass).state == "active"  # over by itself, without a notification
    await asyncio.sleep(0.5)  # the clock also started a poll


async def test_mute_survives_a_restart_and_the_actions(hass, nvr, entry, phones):
    await begin(hass, entry)
    await hass.services.async_call(DOMAIN, "mute", {"entity_id": SENSOR, "minutes": 60, "message": "Vendég jön"}, blocking=True)
    assert phones["a"][-1].data["message"] == "Vendég jön"
    before = state(hass).attributes["until"]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert state(hass).state == "muted" and state(hass).attributes["until"] == before
    await hass.services.async_call(DOMAIN, "unmute", {"entity_id": SENSOR}, blocking=True)
    assert state(hass).state == "active"
    count = len(phones["a"])
    await hass.services.async_call(DOMAIN, "unmute", {"entity_id": SENSOR}, blocking=True)
    assert len(phones["a"]) == count  # it was not muted


async def test_a_lost_phone_does_not_stop_the_others(hass, nvr, entry, phones, caplog):
    await begin(hass, entry, phones=["gone", "b"])
    await sees(hass, entry, "person")
    assert len(phones["b"]) == 1 and "can no longer be notified" in caplog.text


async def test_broken_recognition_is_shown(hass, nvr, entry, phones):
    await begin(hass, entry)
    entry.runtime_data.motion.eye._failures = 99
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state(hass).state == "unavailable"


async def test_real_phone_is_found(hass, nvr, entry):
    from types import SimpleNamespace

    hass.config.components.add("mobile_app")
    hass.data["mobile_app"] = {
        "devices": {"hook": SimpleNamespace(id="device")},
        "notify": SimpleNamespace(registered_targets={"mobile_app_x": "hook"}),
    }
    assert alerts._service(hass, "device") == "mobile_app_x" and alerts._service(hass, "other") is None


async def test_settings(hass, nvr, entry, phones):
    await setup(hass, entry)
    assert state(hass) is None
    phone = MockConfigEntry(domain="mobile_app")
    phone.add_to_hass(hass)
    options = hass.config_entries.options

    async def form(**data):
        flow = await options.async_init(entry.entry_id)
        assert flow["type"] is FlowResultType.MENU
        flow = await options.async_configure(flow["flow_id"], {"next_step_id": "alerts"})
        shown = {str(k): (k.description or {}).get("suggested_value") for k in flow["data_schema"].schema}
        flow = await options.async_configure(flow["flow_id"], data) if data else flow
        await hass.async_block_till_done()
        return shown, flow

    shown, flow = await form(alerts=True, kinds=["person"], cameras=["1", "2", "3", "4"][: len(entry.runtime_data.data.cameras)])
    assert flow["errors"] == {"phones": "no_phone"} and shown["kinds"] == ["person", "vehicle"]
    every = shown["cameras"]
    assert (await form(alerts=True, phones=["a"], cameras=every))[1]["errors"] == {"kinds": "no_kind"}
    assert (await form(alerts=True, phones=["a"], kinds=["person"]))[1]["errors"] == {"cameras": "no_camera"}
    _, flow = await form(alerts=True, phones=["a"], kinds=["person"], cameras=every, presence=WHO, indoor=["3"], open=" /x ")
    assert flow["type"] is FlowResultType.CREATE_ENTRY and entry.state is ConfigEntryState.LOADED
    assert entry.options == {"alerts": True, "phones": ["a"], "kinds": ["person"], "cameras": [], "presence": WHO, "indoor": ["3"], "open": "/x", "detect": True, "unknown": True, "keep": "7", "keep_all": False}
    assert state(hass)
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    assert "anna" not in text and '"a"' not in text
    # emptied fields are not sent by the dialog
    _, flow = await form(alerts=True, phones=["a"], kinds=["person"], cameras=["1"])
    assert entry.options["presence"] == [] and entry.options["cameras"] == ["1"] and entry.options["open"] == ""
    # the other page keeps these; without recognition there are no alerts
    flow = await options.async_init(entry.entry_id)
    flow = await options.async_configure(flow["flow_id"], {"next_step_id": "picture"})
    await options.async_configure(flow["flow_id"], {"image_quality": "hd", "live_quality": "sd", "h264": True, "detect": False})
    await hass.async_block_till_done()
    assert entry.options["phones"] == ["a"] and entry.options["alerts"] is False and state(hass) is None
    assert DeviceSelector and dr


def test_words():
    assert len(WORDS) == 12
    for language, texts in WORDS.items():
        assert texts.keys() == WORDS["en"].keys() and "{time}" in texts["muted"], language
