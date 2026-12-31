"""A pretend recorder: 10 channels, 4 paired cameras, real H.265 pictures cut into packets."""

import asyncio
import base64
import struct
import subprocess
import time

from aiohttp import WSMsgType, web

from custom_components.eseecloud_nvr import kp2p as k

PASSWORD = "titok123"


def make_pictures(size="640x360", count=30) -> list[bytes]:
    """Return encoded pictures, the first one a key picture."""
    raw = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}:r=15",
         "-frames:v", str(count), "-c:v", "libx265", "-preset", "ultrafast", "-x265-params",
         "log-level=none:bframes=0:keyint=300:repeat-headers=1:aud=1", "-f", "hevc", "-"],
        check=True, capture_output=True).stdout  # fmt: skip
    marks = [i for i in range(len(raw)) if raw.startswith(b"\x00\x00\x00\x01\x46", i)]
    return [raw[a:b] for a, b in zip(marks, [*marks[1:], len(raw)], strict=True)]


class FakeNvr:
    def __init__(self, pictures: list[bytes], hd: list[bytes]) -> None:
        self.pictures = pictures
        self.hd = hd
        self.enabled = {0, 1, 2, 3}
        self.uid = "ABC123"
        self.password = PASSWORD
        self.busy: set[int] = set()  # streams without a free slot
        self.drop_after = 0  # close the connection after so many pictures
        self.connections = 0
        self.open_now = 0
        self.most_open = 0
        self.stops = 0
        self.lives = 0
        self.recording = dict.fromkeys(range(10), 1)  # 2: something moves
        self.turns: list[tuple[float, int, int, int]] = []  # when, channel, action, value
        self.turn_answer = 0
        self.turn_drops = False  # lose the connection right after a movement has begun

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/netsdk/{rest:.*}", self.http)
        app.router.add_get("/", self.ws)
        self.runner = web.AppRunner(app, shutdown_timeout=0.1)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        await self.runner.cleanup()

    async def http(self, request: web.Request) -> web.Response:
        wanted = "Basic " + base64.b64encode(f"admin:{self.password}".encode()).decode()
        if request.headers.get("Authorization") != wanted:
            return web.Response(status=401)
        channels = range(10)
        return web.json_response({
            "Stat/DeviceInfo": {"UID": self.uid, "MAX_CHN": "10", "DeviceModel": "K8510-W", "FWVersion": "1"},
            "Channel/IPCamInfo": [{"ID": c, "Enable": str(c in self.enabled), "Modelname": "X"} for c in channels],
            "Stream": {"Title": [{"ID": c, "Text": f"CAM{c + 1}"} for c in channels]},
            "Stat/IPC": [{"ID": c, "BcamOnline": str(c in self.enabled), "Status": "",
                          **({"RecordingState": str(self.recording[c])} if c in self.recording else {})} for c in channels],
        }[request.match_info["rest"]])  # fmt: skip

    async def ws(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(autoping=False)
        await ws.prepare(request)
        self.open_now += 1
        self.connections += 1
        served = 0
        self.most_open = max(self.most_open, self.open_now)
        sender = None

        async def iot(command, payload=b""):
            head = bytearray(32)
            head[0:4] = k.IOT_MAGIC
            head[4] = command
            struct.pack_into("<I", head, 28, len(payload))
            await ws.send_bytes(k.ARQ_DATA + struct.pack("<I", 32 + len(payload)))
            await ws.send_bytes(bytes(head) + payload)

        async def api(command, result):
            await iot(k.IOT_DATA, struct.pack("<IIIIiI", k.API_MAGIC, 1, 1, command, result, 0))

        async def picture(channel, data, kind=1, codec=b"H265", fps=15):
            head = bytearray(64)
            struct.pack_into("<III", head, 0, k.FRAME_MAGIC, 0, 0)
            struct.pack_into("<I", head, 12, len(data))
            struct.pack_into("<II", head, 24, kind, channel)
            head[32 : 32 + len(codec)] = codec
            struct.pack_into("<I", head, 40, fps)
            packet = bytes(head) + data
            for i in range(0, len(packet), 5000):
                await iot(k.IOT_DATA_PRIO, packet[i : i + 5000])

        async def live(channel, pictures):
            if channel not in self.enabled:
                await picture(channel, self.pictures[0], codec=b"H264", fps=0)
                return
            for number in range(100000):
                await picture(channel, b"s" * 320, kind=0, codec=b"G711A")
                index = number % len(pictures)
                await picture(channel, pictures[index], kind=2 if index else 1)
                await asyncio.sleep(1 / 15)

        try:
            async for message in ws:
                if message.type is not WSMsgType.BINARY:
                    continue
                data = message.data
                if data.startswith(k.ARQ_OPEN):
                    await ws.send_bytes(k.ARQ_OPEN_OK)
                elif data.startswith(k.IOT_MAGIC) and data[4] == k.IOT_OPEN:
                    await iot(k.IOT_OPEN_OK)
                elif data.startswith(k.IOT_MAGIC) and data[4] == k.IOT_DATA:
                    command = struct.unpack_from("<I", data, 32 + 12)[0]
                    if command == k.API_LOGIN:
                        good = data[56:] == k._field("admin") + k._field(self.password)
                        await api(k.API_LOGIN_OK, 0 if good else -20)
                    elif command == k.API_TURN:
                        channel, action, value, _ = struct.unpack_from("<IIII", data, 56)
                        self.turns.append((time.monotonic(), channel, action, value))
                        await api(k.API_TURN_OK, self.turn_answer)
                        if self.turn_drops and action:
                            await ws.close()
                    elif command == k.API_LIVE:
                        channel, stream, action = struct.unpack_from("<III", data, 56)
                        if sender:
                            sender.cancel()
                        if action == k.LIVE_STOP:
                            self.stops += 1
                        elif self.drop_after and served >= self.drop_after:
                            await ws.close()
                        elif stream in self.busy:
                            await api(k.API_LIVE_OK, -40)
                        else:
                            self.lives += 1
                            served += 1
                            await api(k.API_LIVE_OK, 0)
                            sender = asyncio.create_task(
                                live(channel, self.pictures if stream else self.hd)
                            )
        finally:
            if sender:
                sender.cancel()
            self.open_now -= 1
        return ws
