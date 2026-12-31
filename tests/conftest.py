import pytest
import pytest_socket
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eseecloud_nvr import motion, video
from custom_components.eseecloud_nvr.const import DOMAIN

from .fake_nvr import PASSWORD, FakeNvr, make_pictures


@pytest.fixture(autouse=True)
def _auto(enable_custom_integrations, socket_enabled, monkeypatch):
    monkeypatch.setattr(video, "IMAGE_LINGER", 0.3)
    monkeypatch.setattr(video, "IMAGE_PAUSE", 0.05)
    monkeypatch.setattr(video, "MEMORY_STEP", 0.2)
    monkeypatch.setattr(video, "MEMORY_ERROR_PAUSE", 0.3)
    for name, value in {"MOTION_INTERVAL": 0.1, "MOTION_ERROR_PAUSE": 0.1, "DETECT_BRISK": 1.5, "DETECT_PAUSE": 0.05,
                        "DETECT_SLOW_PAUSE": 0.3, "DETECT_LEAST": 0.6, "DETECT_GRACE": 0.5, "QUIET_AFTER": 0.2,
                        "STIR_WAIT": 0.05, "STIR_PAUSE": 0.2, "STIR_CALM": 0.3, "STIR_BREAK": 0.5,
                        "TRACE_PAUSE": 0.2, "TRACE_QUIET": 0.7}.items():
        monkeypatch.setattr(motion, name, value)

    async def there(*_):  # the library is part of the test environment
        pass

    monkeypatch.setattr(motion, "async_process_requirements", there)
    pytest_socket.socket_allow_hosts(["127.0.0.0/8"], allow_unix_socket=True)


@pytest.fixture(autouse=True)
async def _end(hass, _auto):
    yield
    for loaded in hass.config_entries.async_loaded_entries(DOMAIN):  # no question is on its way any more
        await hass.config_entries.async_unload(loaded.entry_id)
    await hass.async_block_till_done()


@pytest.fixture(scope="session")
def pictures():
    return make_pictures(count=150)  # ten seconds with a single key picture, like the real one


@pytest.fixture(scope="session")
def hd():
    return make_pictures("1280x720", 3)


@pytest.fixture
async def nvr(pictures, hd, socket_enabled):
    fake = FakeNvr(pictures, hd)
    await fake.start()
    yield fake
    await fake.stop()


@pytest.fixture
def entry(nvr):
    import hashlib

    uid = hashlib.sha256(nvr.uid.encode()).hexdigest()[:24]
    return MockConfigEntry(
        domain=DOMAIN, unique_id=uid, title="EseeCloud K8510-W",
        data={"host": "127.0.0.1", "username": "admin", "password": PASSWORD,
              "http_port": nvr.port, "kp2p_port": nvr.port, "device_id": uid},
    )  # fmt: skip
