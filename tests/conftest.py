import pytest
import pytest_socket
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eseecloud_nvr.const import DOMAIN

from .fake_nvr import PASSWORD, FakeNvr, make_pictures


@pytest.fixture(autouse=True)
def _auto(enable_custom_integrations, socket_enabled):
    pytest_socket.socket_allow_hosts(["127.0.0.0/8"], allow_unix_socket=True)


@pytest.fixture(scope="session")
def pictures():
    return make_pictures(count=150)  # ten seconds with a single key picture, like the real one


@pytest.fixture
async def nvr(pictures, socket_enabled):
    fake = FakeNvr(pictures)
    await fake.start()
    yield fake
    await fake.stop()


@pytest.fixture
def entry(nvr):
    import hashlib

    uid = hashlib.sha256(nvr.uid.encode()).hexdigest()[:24]
    return MockConfigEntry(
        domain=DOMAIN, unique_id=uid, title="Eseecloud K8510-W",
        data={"host": "127.0.0.1", "username": "admin", "password": PASSWORD,
              "http_port": nvr.port, "kp2p_port": nvr.port, "device_id": uid},
    )  # fmt: skip
