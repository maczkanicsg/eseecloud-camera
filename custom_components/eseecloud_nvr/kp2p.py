"""Local "kp2p" video client (WebSocket, port 10000) for EseeCloud / Juan based recorders.

Python port of kp2p.js from dooxlait/hiseeu-kp2p (MIT); the session handling follows
meust3/home-assistant-jooan-nvr (MIT). Only talks to the recorder, never to a cloud.
"""

from __future__ import annotations

import asyncio
import secrets
import struct
from collections.abc import AsyncIterator
from contextlib import aclosing, suppress
from dataclasses import dataclass

from aiohttp import ClientError, ClientSession, ClientWebSocketResponse, ClientWSTimeout, WSMsgType
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

ARQ_OPEN = bytes.fromhex("d9ffcc028c38eed2d199ac6026947fae")
ARQ_OPEN_OK = bytes.fromhex("96d5390d12fcbe8f4790d932ccd849f3")
ARQ_DATA = bytes.fromhex("cefaeffe")
IOT_MAGIC = bytes.fromhex("abbccdde")
API_MAGIC = 0x4B503250
FRAME_MAGIC = 0x4652414D
FRAME_MAGIC_EXT = 0x4652414E
# Fixed wire-format key, the same in every recorder. It is not a password.
FIELD_KEY = b"~!JUAN*&Vision-="

IOT_PING, IOT_DATA, IOT_OPEN, IOT_OPEN_OK, IOT_DATA_PRIO = 17, 19, 20, 21, 43
API_LOGIN, API_LOGIN_OK, API_LIVE, API_LIVE_OK = 10, 11, 30, 31
API_TURN, API_TURN_OK = 20, 21
LIVE_STOP, LIVE_START = 1, 2
TURN_STOP, TURN_UP, TURN_DOWN, TURN_LEFT, TURN_RIGHT = 0, 2, 3, 4, 5
TURN_POSITION_SET, TURN_POSITION_GO, TURN_POSITION_CLEAR = 13, 14, 15
MAX_FRAME = 16 * 1024 * 1024


class Kp2pError(Exception):
    """The video connection failed."""


class Kp2pAuthError(Kp2pError):
    """The recorder rejected the password."""


class Kp2pBusyError(Kp2pError):
    """The recorder has no free slot, or there is no camera on this channel."""


@dataclass(frozen=True, slots=True)
class Frame:
    """One complete encoded picture."""

    key: bool
    codec: str  # "hevc" or "h264"
    fps: int
    data: bytes


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _field(value: str) -> bytes:
    raw = value.encode()[:31].ljust(32, b"\0")
    encryptor = Cipher(algorithms.AES(FIELD_KEY), modes.ECB()).encryptor()
    return encryptor.update(raw) + encryptor.finalize()


async def probe(session: ClientSession, host: str, port: int, wait: float = 3.0) -> bool:
    """Return True if a kp2p recorder answers at this address. Needs no password."""
    try:
        async with asyncio.timeout(wait):
            async with session.ws_connect(f"ws://{host}:{port}", autoping=False) as ws:
                await ws.send_bytes(ARQ_OPEN + struct.pack("<I", 1))
                message = await ws.receive()
                return message.type is WSMsgType.BINARY and bytes(message.data) == ARQ_OPEN_OK
    except (TimeoutError, ClientError, OSError, ValueError):
        return False


class LiveStream:
    """One video connection.

    Live video: `async with LiveStream(..., channel, stream) as s: async for frame in s.frames()`.
    Still pictures: leave the channel out, then call `picture()` for camera after camera.
    Turning a camera: leave the channel out as well, then call `turn()`.
    """

    def __init__(
        self,
        session: ClientSession,
        host: str,
        port: int,
        username: str,
        password: str,
        channel: int | None = None,
        stream: int = 0,
        *,
        wait: float = 8.0,
    ) -> None:
        self._session = session
        self._url = f"ws://{host}:{port}"
        self._login = _field(username) + _field(password)
        self._channel = channel
        self._stream = stream
        self._wait = wait
        self._sid = secrets.randbelow(9999) + 1
        self._ticket = 0
        self._ws: ClientWebSocketResponse | None = None
        self._ping: asyncio.Task[None] | None = None
        self._live = False

    async def _iot(self, command: int, payload: bytes = b"") -> None:
        assert self._ws is not None
        header = bytearray(32)
        header[0:4] = IOT_MAGIC
        header[4] = command
        header[11] = 1
        struct.pack_into("<I", header, 16, self._sid)
        struct.pack_into("<I", header, 28, len(payload))
        packet = bytes(header) + payload
        await self._ws.send_bytes(ARQ_DATA + struct.pack("<I", len(packet)))
        await self._ws.send_bytes(packet)

    async def _api(self, command: int, payload: bytes) -> None:
        self._ticket += 1
        header = struct.pack("<IIIIII", API_MAGIC, 1, self._ticket, command, 0, len(payload))
        await self._iot(IOT_DATA, header + payload)

    async def _receive(self) -> tuple[int, bytes]:
        """Return the next session packet as (command, payload)."""
        assert self._ws is not None
        while True:
            message = await self._ws.receive()
            if message.type in (WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED):
                raise Kp2pError("the recorder closed the connection")
            if message.type is WSMsgType.ERROR:
                raise Kp2pError("connection error")
            if message.type is not WSMsgType.BINARY:
                continue
            data = bytes(message.data)
            if len(data) < 32 or not data.startswith(IOT_MAGIC):
                continue  # length prefix of the next packet, or an unknown message
            return data[4], data[32 : 32 + _u32(data, 28)]

    async def _wait_api(self, wanted: int) -> int:
        """Wait for the answer to an API request and return its result code."""
        while True:
            command, payload = await self._receive()
            if (
                command in (IOT_DATA, IOT_DATA_PRIO)
                and len(payload) >= 24
                and _u32(payload, 0) == API_MAGIC
                and _u32(payload, 12) == wanted
            ):
                return struct.unpack_from("<i", payload, 16)[0]

    async def __aenter__(self) -> LiveStream:
        try:
            async with asyncio.timeout(self._wait):
                self._ws = await self._session.ws_connect(
                    self._url,
                    autoping=False,
                    max_msg_size=MAX_FRAME,
                    timeout=ClientWSTimeout(ws_close=1.0),
                )
                await self._ws.send_bytes(ARQ_OPEN + struct.pack("<I", self._sid))
                message = await self._ws.receive()
                if message.type is not WSMsgType.BINARY or bytes(message.data) != ARQ_OPEN_OK:
                    raise Kp2pError("this device does not speak kp2p")
                await self._iot(IOT_OPEN, struct.pack("<II", self._sid, 0))
                while (await self._receive())[0] != IOT_OPEN_OK:
                    pass
                await self._api(API_LOGIN, self._login)
                if result := await self._wait_api(API_LOGIN_OK):
                    raise Kp2pAuthError(f"login refused ({result})")
                if self._channel is not None:
                    await self._start()
        except (TimeoutError, ClientError, OSError, ValueError) as err:
            await self.close()
            raise Kp2pError(f"cannot connect: {type(err).__name__}") from err
        except BaseException:
            await self.close()
            raise
        self._ping = asyncio.create_task(self._keepalive())
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def _start(self) -> None:
        self._live = True
        await self._api(API_LIVE, struct.pack("<III", self._channel, self._stream, LIVE_START))
        if result := await self._wait_api(API_LIVE_OK):
            raise Kp2pBusyError(f"no free slot ({result})")

    async def _stop(self) -> None:
        await self._api(API_LIVE, struct.pack("<III", self._channel, self._stream, LIVE_STOP))
        self._live = False
        if self._stream == 0:  # HD has a single slot: give the recorder a moment to free it
            await asyncio.sleep(0.05)

    async def turn(self, channel: int, action: int, value: int = 0) -> int:
        """Start or stop a movement (the value is its speed), or use a saved position.

        Returns the answer of the recorder; 0 is good.
        """
        try:
            async with asyncio.timeout(self._wait):
                await self._api(API_TURN, struct.pack("<IIII", channel, action, value, 0))
                return await self._wait_api(API_TURN_OK)
        except (TimeoutError, ClientError, OSError) as err:
            raise Kp2pError(f"no answer: {type(err).__name__}") from err

    async def picture(self, channel: int, stream: int) -> Frame:
        """Return one key picture. The recorder has it ready, so this takes milliseconds."""
        self._channel, self._stream = channel, stream
        try:
            async with asyncio.timeout(self._wait):
                try:
                    await self._start()
                    async with aclosing(self.frames()) as frames:
                        async for frame in frames:
                            if frame.key:
                                return frame
                finally:
                    await self._stop()
        except (TimeoutError, ClientError, OSError) as err:
            raise Kp2pError(f"no picture: {type(err).__name__}") from err
        raise Kp2pError("no picture")

    async def _keepalive(self) -> None:
        with suppress(ClientError, OSError):
            while True:
                await asyncio.sleep(8)
                await self._iot(IOT_PING, str(self._sid).encode().ljust(96, b"\0"))

    async def frames(self, stall: float = 15.0) -> AsyncIterator[Frame]:
        """Yield complete pictures. Large pictures arrive in several packets."""
        parts: list[bytes] = []
        missing = 0
        head: tuple[bool, str, int] | None = None
        while True:
            try:
                async with asyncio.timeout(stall):
                    command, data = await self._receive()
            except TimeoutError as err:
                raise Kp2pError("the picture stopped") from err
            except (ClientError, OSError) as err:
                raise Kp2pError("connection lost") from err
            if command not in (IOT_DATA, IOT_DATA_PRIO) or len(data) < 4:
                continue
            magic = _u32(data, 0)
            is_api = len(data) >= 24 and magic == API_MAGIC and _u32(data, 20) == len(data) - 24
            if missing > 0 and not is_api:
                parts.append(data[:missing])
                missing -= len(parts[-1])
                if missing == 0 and head:
                    yield Frame(*head, b"".join(parts))
                continue
            if is_api:
                if _u32(data, 12) == API_LIVE_OK and _u32(data, 16):
                    raise Kp2pBusyError("the recorder stopped the stream")
                continue
            if magic == FRAME_MAGIC_EXT:
                data = data[40:]
            elif magic != FRAME_MAGIC:
                continue
            if len(data) < 64 or _u32(data, 8) != 0:
                continue
            size, kind, channel = _u32(data, 12), _u32(data, 24), _u32(data, 28)
            if kind not in (1, 2) or channel != self._channel or not 0 < size <= MAX_FRAME:
                # A packet we do not use (sound) can be split too: skip the rest of it.
                if 0 < size <= MAX_FRAME and size > len(data) - 64:
                    head, parts, missing = None, [], size - (len(data) - 64)
                continue
            name = data[32:40].split(b"\0", 1)[0].decode("ascii", "replace").upper()
            fps = _u32(data, 40)
            if fps == 0:
                raise Kp2pBusyError("the recorder sent its placeholder picture")
            codec = "hevc" if "265" in name else "h264" if "264" in name else None
            if codec is None:
                raise Kp2pError(f"unsupported codec {name}")
            head = (kind == 1, codec, min(fps, 60))
            parts = [data[64 : 64 + size]]
            missing = size - len(parts[0])
            if missing == 0:
                yield Frame(*head, parts[0])

    async def close(self) -> None:
        """Tell the recorder to stop, so that it frees the slot at once, then disconnect."""
        if self._ping:
            self._ping.cancel()
            await asyncio.gather(self._ping, return_exceptions=True)
            self._ping = None
        if (ws := self._ws) is None:
            return
        with suppress(TimeoutError, ClientError, OSError):
            async with asyncio.timeout(1.5):
                if self._live and not ws.closed:
                    await self._stop()
                await ws.close()
        self._ws = None
        self._live = False
