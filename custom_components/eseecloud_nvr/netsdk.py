"""Read-only client for the recorder's local HTTP API ("netsdk").

The resource paths were documented by meust3/home-assistant-jooan-nvr (MIT).
"""

from __future__ import annotations

import base64
import hashlib
import re
from dataclasses import dataclass
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout
from yarl import URL

from .const import REQUEST_TIMEOUT

RECORDING_EVENT = 2


class NvrError(Exception):
    """Base error."""


class NvrAuthError(NvrError):
    """The recorder rejected the password."""


class NvrConnectionError(NvrError):
    """The recorder could not be reached."""


class NvrProtocolError(NvrError):
    """The device answered, but not like a supported recorder."""


@dataclass(frozen=True, slots=True)
class NvrInfo:
    """Identity of a recorder."""

    device_id: str
    model: str
    firmware: str | None
    max_channels: int


@dataclass(frozen=True, slots=True)
class CameraInfo:
    """One camera that is paired with the recorder."""

    channel: int
    title: str
    model: str | None
    firmware: str | None


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _text(value: Any) -> str | None:
    return str(value or "").strip() or None


def _items(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict) and _int(item.get("ID")) is not None]


class NetsdkClient:
    """Reads the recorder; never changes a setting on it."""

    def __init__(
        self, session: ClientSession, host: str, port: int, username: str, password: str
    ) -> None:
        self._session = session
        self._host = host
        self._port = port
        self._auth = base64.b64encode(f"{username}:{password}".encode()).decode("ascii")

    async def _get(self, path: str) -> Any:
        url = URL.build(scheme="http", host=self._host, port=self._port, path=path)
        try:
            async with self._session.get(
                url,
                headers={"Authorization": f"Basic {self._auth}"},
                timeout=ClientTimeout(total=REQUEST_TIMEOUT),
                allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    raise NvrAuthError("password rejected")
                if response.status != 200:
                    raise NvrProtocolError(f"{path}: HTTP {response.status}")
                try:
                    return await response.json(content_type=None)
                except ValueError as err:
                    raise NvrProtocolError(f"{path}: no JSON") from err
        except (TimeoutError, ClientError, OSError) as err:
            raise NvrConnectionError(f"no answer from {self._host}") from err

    async def info(self) -> NvrInfo:
        """Return the identity of the recorder."""
        data = await self._get("/netsdk/Stat/DeviceInfo")
        if not isinstance(data, dict):
            raise NvrProtocolError("unexpected device info")
        hardware = _text(data.get("UID")) or _text(data.get("HWID"))
        channels = _int(data.get("MAX_CHN"))
        if not hardware or not channels:
            raise NvrProtocolError("unexpected device info")
        return NvrInfo(
            # hashed: the raw id is what the vendor's cloud uses to find the recorder
            device_id=hashlib.sha256(hardware.encode()).hexdigest()[:24],
            model=_text(data.get("DeviceModel")) or "NVR",
            firmware=_text(data.get("FWVersion")),
            max_channels=channels,
        )

    async def cameras(self) -> tuple[CameraInfo, ...]:
        """Return the paired cameras; empty channels are left out."""
        channels = _items(await self._get("/netsdk/Channel/IPCamInfo"))
        try:
            stream = await self._get("/netsdk/Stream")
            titles = {
                _int(item["ID"]): _text(item.get("Text"))
                for item in _items(stream.get("Title") if isinstance(stream, dict) else None)
            }
        except NvrProtocolError:
            titles = {}
        return tuple(
            CameraInfo(
                channel=channel,
                title=titles.get(channel) or f"CAM{channel + 1}",
                model=_text(item.get("Modelname")),
                firmware=_text(item.get("SWVersion")),
            )
            for item in sorted(channels, key=lambda item: int(item["ID"]))
            if _bool(item.get("Enable")) and (channel := int(item["ID"])) >= 0
        )

    async def online(self) -> dict[int, bool]:
        """Return which channels are connected to the recorder right now."""
        return {
            int(item["ID"]): _bool(item.get("BcamOnline"))
            or "success" in str(item.get("Status", "")).lower()
            for item in _items(await self._get("/netsdk/Stat/IPC"))
        }

    async def moving(self) -> dict[int, bool]:
        """Return for which channels something moves, according to the recorder.

        RecordingState: 0 no recording, 1 continuous recording, 2 recording because of an event.
        Recorders that do not report it are left out.
        """
        return {
            int(item["ID"]): _int(item["RecordingState"]) == RECORDING_EVENT
            for item in _items(await self._get("/netsdk/Stat/IPC"))
            if item.get("RecordingState") not in (None, "")
        }


CAMERA = {
    "hu": "Kamera",
    "de": "Kamera",
    "pl": "Kamera",
    "cs": "Kamera",
    "sk": "Kamera",
    "fr": "Caméra",
    "es": "Cámara",
    "it": "Telecamera",
    "pt": "Câmara",
    "ro": "Cameră",
}


def default_name(title: str, language: str) -> str:
    """Turn the factory title "CAM1" into something friendlier."""
    if match := re.fullmatch(r"CAM\s*0*(\d+)", title, re.IGNORECASE):
        return f"{CAMERA.get(language[:2], 'Camera')} {match.group(1)}"
    return title
