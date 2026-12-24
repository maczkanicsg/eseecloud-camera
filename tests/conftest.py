import pytest
import pytest_socket
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eseecloud_nvr import video
from custom_components.eseecloud_nvr.const import DOMAIN

from .fake_nvr import PASSWORD, FakeNvr, make_pictures


@pytest.fixture(autouse=True)
def _auto(enable_custom_integrations, socket_enabled, monkeypatch):
    monkeypatch.setattr(video, "IMAGE_LINGER", 0.3)
    monkeypatch.setattr(video, "IMAGE_PAUSE", 0.05)
    pytest_socket.socket_allow_hosts(["127.0.0.0/8"], allow_unix_socket=True)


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
