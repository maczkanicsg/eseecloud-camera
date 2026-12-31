import asyncio
import io
import json
import subprocess
import time
from unittest.mock import patch

from homeassistant.components.camera import async_get_image, async_get_stream_source
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from custom_components.eseecloud_nvr import config_flow, coordinator, netsdk, video
from custom_components.eseecloud_nvr.const import DOMAIN
from custom_components.eseecloud_nvr.kp2p import (
    Kp2pAuthError,
    Kp2pBusyError,
    LiveStream,
    probe,
)

from .fake_nvr import PASSWORD

import pytest
from PIL import Image


@pytest.fixture(autouse=True)
def _no_memory(request, monkeypatch):
    """These tests count connections; the memory has one of its own (see test_motion)."""
    if request.module.__name__.endswith("test_all"):

        async def nothing(self):
            pass

        monkeypatch.setattr(video.Memory, "run", nothing)


async def setup(hass, entry, language="hu"):
    hass.config.language = language
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def stream(hass, nvr, password=PASSWORD, channel=0):
    session = async_get_clientsession(hass)
    return LiveStream(session, "127.0.0.1", nvr.port, "admin", password, channel, 1, wait=2)


async def test_protocol(hass, nvr):
    assert await probe(async_get_clientsession(hass), "127.0.0.1", nvr.port)
    assert not await probe(async_get_clientsession(hass), "127.0.0.1", 1)
    got = []
    async with stream(hass, nvr) as live:
        async for frame in live.frames():
            got.append(frame)
            if len(got) == 5:
                break
    assert [f.data for f in got] == nvr.pictures[:5]  # put together again byte by byte
    assert got[0].key and not got[1].key and got[0].codec == "hevc" and got[0].fps == 15
    await asyncio.sleep(0.2)
    assert nvr.stops == 1 and nvr.open_now == 0
    with pytest.raises(Kp2pAuthError):
        async with stream(hass, nvr, "rossz"):
            pass
    with pytest.raises(Kp2pBusyError):  # empty channel: placeholder picture
        async with stream(hass, nvr, channel=7) as live:
            async for _ in live.frames():
                pass
    nvr.busy = {1}
    with pytest.raises(Kp2pBusyError):
        async with stream(hass, nvr):
            pass
    await asyncio.sleep(0.2)
    assert nvr.open_now == 0


async def test_finds_the_cameras_by_itself(hass, nvr, entry):
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    cameras = [e for e in entities if e.domain == "camera"]
    assert sorted(c.entity_id for c in cameras) == [f"camera.kamera_{n}" for n in (1, 2, 3, 4)]
    assert hass.states.get("camera.kamera_2").attributes["friendly_name"] == "Kamera 2"
    await rest(entry)
    # a fifth camera is paired later on: it appears without any setting
    nvr.enabled.add(6)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("camera.kamera_7")
    await rest(entry)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def rest(entry):
    """Wait until no picture is on its way and the picture connection is closed."""
    images = entry.runtime_data.images
    while images._jobs or not images._worker or not images._worker.done():
        await asyncio.sleep(0.02)


def width(image):
    return Image.open(io.BytesIO(image)).width


async def test_small_picture_at_once_then_hd(hass, nvr, entry):
    nvr.enabled = set(range(10))
    with patch.object(coordinator.NvrCoordinator, "_refresh_old"):
        await setup(hass, entry)
    names = sorted(hass.states.async_entity_ids("camera"))
    times = {}

    async def viewer(name):
        started = time.monotonic()
        small = await async_get_image(hass, name, width=800, height=448)
        times[name] = time.monotonic() - started
        final = await async_get_image(hass, name)
        return width(small.content), width(final.content)

    assert await asyncio.gather(*(viewer(n) for n in names)) == [(640, 1280)] * 10
    print("small pictures after", [round(t, 2) for t in sorted(times.values())])
    assert nvr.connections == 1  # ten cameras, twenty pictures, one connection
    state = hass.states.get(names[0]).attributes
    assert state["image_time"] >= state["preview_time"]
    before = nvr.lives
    await async_get_image(hass, names[0])  # still fresh: the recorder is not asked again
    again = await async_get_image(hass, names[0], width=800, height=448)
    assert nvr.lives == before and width(again.content) >= 640
    await rest(entry)
    assert nvr.open_now == 0 and nvr.stops == nvr.lives


async def test_hd_busy_shows_the_small_picture(hass, nvr, entry):
    nvr.busy = {0}
    with patch.object(coordinator.NvrCoordinator, "_refresh_old"):
        await setup(hass, entry)
    assert width((await async_get_image(hass, "camera.kamera_1", width=800, height=448)).content) == 640
    assert width((await async_get_image(hass, "camera.kamera_1")).content) == 640
    images = entry.runtime_data.images
    assert images.last_error.startswith("no free slot")
    nvr.busy = set()
    lives = nvr.lives
    await images.get(0)
    assert nvr.lives == lives  # HD is left alone for a minute


async def test_lost_connection_is_opened_again(hass, nvr, entry):
    nvr.drop_after = 2
    with patch.object(coordinator.NvrCoordinator, "_refresh_old"):
        await setup(hass, entry)
    names = sorted(hass.states.async_entity_ids("camera"))
    images = await asyncio.gather(*(async_get_image(hass, n) for n in names))
    assert [width(i.content) for i in images] == [1280] * 4 and nvr.connections == 2
    await rest(entry)
    await nvr.stop()  # the recorder is gone: the last picture stays, nothing hangs
    entry.runtime_data.images._images.clear()
    started = time.monotonic()
    assert await entry.runtime_data.images.get(0) is None
    assert time.monotonic() - started < 9


def look(url):
    started = time.monotonic()
    done = subprocess.run(
        ["ffprobe", "-v", "error", "-probesize", "100000", "-show_entries", "stream=codec_name,width",
         "-show_entries", "packet=pts_time,flags", "-read_intervals", "%+2", "-of", "json", url],
        capture_output=True, timeout=20, text=True)  # fmt: skip
    return json.loads(done.stdout), time.monotonic() - started


def first_picture(source):
    """Return the first picture as 32 x 18 grey values."""
    command = ["ffmpeg", "-v", "error", *source, "-frames:v", "1", "-vf", "scale=32:18",
               "-pix_fmt", "gray", "-f", "rawvideo", "-"]  # fmt: skip
    return subprocess.run(command, capture_output=True, timeout=20).stdout


async def test_first_live_picture_is_intact(hass, nvr, entry):
    with patch.object(video.LiveBridge, "LINGER", 0.5):
        await setup(hass, entry)
        await rest(entry)
        url = await async_get_stream_source(hass, "camera.kamera_1")
        got = await hass.async_add_executor_job(first_picture, ["-i", url])
        real = first_picture(["-f", "lavfi", "-i", "testsrc2=s=640x360:r=15"])
        assert len(got) == len(real) == 576
        assert sum(abs(a - b) for a, b in zip(got, real, strict=True)) / 576 < 6
        await hass.config_entries.async_unload(entry.entry_id)


async def test_live_video(hass, nvr, entry):
    with patch.object(video.LiveBridge, "LINGER", 1.0):
        await setup(hass, entry)
        await rest(entry)
        before = nvr.lives
        url = await async_get_stream_source(hass, "camera.kamera_1")
        assert url.startswith("tcp://127.0.0.1:")

        async def later():
            await asyncio.sleep(1.2)
            return await hass.async_add_executor_job(look, url)

        first, second = await asyncio.gather(hass.async_add_executor_job(look, url), later())
        assert nvr.lives == before + 1  # both viewers share one connection
        for result, seconds in (first, second):
            assert result["streams"][0] == {"codec_name": "h264", "width": 640}
            times = [float(p["pts_time"]) for p in result["packets"]]
            assert "K" in result["packets"][0]["flags"]  # starts with a complete picture
            assert times == sorted(times) and 1.5 < times[-1] - times[0] < 3
            assert seconds < 3.6  # two seconds of video, so it started at once
        await asyncio.sleep(2.2)
        assert nvr.open_now == 0  # nobody is watching any more
        bridge = entry.runtime_data._bridges[0]
        assert not bridge._clients and bridge._source is None
        # the recorder disappears while somebody watches: the viewer is released
        job = hass.async_add_executor_job(
            subprocess.run, ["ffmpeg", "-v", "quiet", "-i", url, "-f", "null", "-"]
        )
        await asyncio.sleep(2)
        await nvr.stop()
        await asyncio.wait_for(job, 10)
        await hass.config_entries.async_unload(entry.entry_id)
        assert bridge._server is None


@pytest.mark.parametrize("count", [1, 6, 10])
async def test_any_number_of_cameras(hass, nvr, entry, count):
    nvr.enabled = set(range(count))
    await setup(hass, entry)
    assert len(hass.states.async_entity_ids("camera")) == count
    await hass.config_entries.async_unload(entry.entry_id)


async def test_live_video_without_conversion(hass, nvr, entry):
    with patch.object(video.LiveBridge, "LINGER", 0.5):
        await setup(hass, entry)
        await rest(entry)
        hass.config_entries.async_update_entry(entry, options={"h264": False})
        await hass.async_block_till_done()
        url = await async_get_stream_source(hass, "camera.kamera_2")
        result, seconds = await hass.async_add_executor_job(look, url)
        assert result["streams"][0] == {"codec_name": "hevc", "width": 640}
        assert "K" in result["packets"][0]["flags"] and seconds < 3.6
        await hass.config_entries.async_unload(entry.entry_id)


async def test_setup_dialog(hass, nvr):
    port = nvr.port
    real = coordinator.client_for

    def client(hass, data, host=None):
        return real(hass, {**data, "http_port": port}, host)

    with (
        patch.object(config_flow, "async_find_recorders", return_value=["127.0.0.1"]),
        patch.object(config_flow, "client_for", client),
        patch("custom_components.eseecloud_nvr.async_setup_entry", return_value=True),
    ):
        flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert flow["step_id"] == "user"
        step = hass.config_entries.flow.async_configure
        flow = await step(flow["flow_id"], {"host": "127.0.0.1"})
        assert flow["step_id"] == "password"
        flow = await step(flow["flow_id"], {"password": "rossz", "username": "admin"})
        assert flow["errors"] == {"base": "invalid_auth"}
        flow = await step(flow["flow_id"], {"password": PASSWORD, "username": "admin"})
        assert flow["type"] == "create_entry" and flow["title"] == "EseeCloud K8510-W"
        assert flow["result"].data["host"] == "127.0.0.1"
        # the same recorder cannot be added twice; with nothing found the address is asked for
        flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert flow["step_id"] == "manual"
        with patch.object(config_flow, "probe", return_value=False):
            flow = await step(flow["flow_id"], {"host": "http://127.0.0.1/"})
        assert flow["errors"] == {"base": "cannot_connect"}
        with patch.object(config_flow, "probe", return_value=True):
            flow = await step(flow["flow_id"], {"host": "http://127.0.0.1/"})
        flow = await step(flow["flow_id"], {"password": PASSWORD, "username": "admin"})
        assert flow["reason"] == "already_configured"


async def test_new_address_and_new_password(hass, nvr, entry):
    data = {**entry.data}
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={**data, "host": "127.0.0.9"})

    async def find(hass):
        return ["127.0.0.1"]

    with patch.object(coordinator, "async_find_recorders", find):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.data["host"] == "127.0.0.1" and entry.state is ConfigEntryState.LOADED
    # known recorder announces itself through DHCP at the address we already have
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "dhcp"},
        data=DhcpServiceInfo(ip="127.0.0.1", hostname="", macaddress="9ca3a9000000"),
    )  # fmt: skip
    assert flow["reason"] == "already_configured"
    nvr.password = "uj-jelszo"
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    flow = hass.config_entries.flow.async_progress()[0]
    assert flow["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"password": "uj-jelszo"})
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful" and entry.state is ConfigEntryState.LOADED


async def test_options_and_diagnostics(hass, nvr, entry):
    from custom_components.eseecloud_nvr.diagnostics import async_get_config_entry_diagnostics

    await setup(hass, entry, "en")
    assert hass.states.get("camera.camera_1")
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    assert PASSWORD not in text and "127.0.0.1" not in text and nvr.uid not in text
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "picture"})
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"image_quality": "sd", "live_quality": "hd", "h264": False}
    )
    await hass.async_block_till_done()
    assert entry.options["live_quality"] == "hd" and entry.state is ConfigEntryState.LOADED
    assert len(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)) == 5


def test_versions_and_texts_agree():
    from pathlib import Path

    from custom_components.eseecloud_nvr import const

    here = Path(const.__file__).parent
    assert json.loads((here / "manifest.json").read_text())["version"] == const.VERSION

    def keys(value, path=""):
        if isinstance(value, dict):
            return {k for name in value for k in keys(value[name], f"{path}/{name}")}
        return {path}

    files = {p.stem: json.loads(p.read_text()) for p in (here / "translations").glob("*.json")}
    assert len(files) == 12
    for language, texts in files.items():
        assert keys(texts) == keys(files["en"]), language
    assert netsdk.default_name("CAM3", "es-419") == "Cámara 3"
    assert netsdk.default_name("CAM3", "sv") == "Camera 3"
    assert netsdk.default_name("Garage", "hu") == "Garage"


async def test_recorder_without_password(hass, nvr):
    nvr.password = ""
    real, port = coordinator.client_for, nvr.port
    with (
        patch.object(config_flow, "async_find_recorders", return_value=["127.0.0.1"]),
        patch.object(config_flow, "client_for", lambda h, d: real(h, {**d, "http_port": port})),
        patch("custom_components.eseecloud_nvr.async_setup_entry", return_value=True),
        patch("custom_components.eseecloud_nvr.async_unload_entry", return_value=True),
    ):
        flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        step = hass.config_entries.flow.async_configure
        flow = await step(flow["flow_id"], {"host": "127.0.0.1"})
        flow = await step(flow["flow_id"], {"username": "admin"})
        assert flow["type"] == "create_entry" and flow["result"].data["password"] == ""


async def test_scan(hass, nvr):
    from custom_components.eseecloud_nvr import scan

    adapters = [
        {"enabled": True, "ipv4": [{"address": "127.0.0.1", "network_prefix": 8}]},
        {"enabled": True, "ipv4": [{"address": "192.168.1.5", "network_prefix": 16}]},
        {"enabled": False, "ipv4": [{"address": "10.0.0.5", "network_prefix": 24}]},
    ]
    with patch.object(scan.network, "async_get_adapters", return_value=adapters):
        assert [str(n) for n in await scan._networks(hass)] == ["192.168.1.0/24"]
        with patch.object(scan, "_networks", return_value={__import__("ipaddress").ip_network("127.0.0.0/30")}):
            assert "127.0.0.1" in await scan.async_find_recorders(hass, nvr.port)
