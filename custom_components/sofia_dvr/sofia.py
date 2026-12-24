"""Async client for XiongMai "Sofia" DVR/NVR/IPC devices (CMS/DVRIP protocol, port 34567).

Original protocol implementation: sofiactl, Copyright (C) 2014-2021 667bdrm,
https://gitlab.com/667bdrm/sofiactl (GPL-2.0). This file is a Python port of it.

Packet layout (little endian, 20 byte header):
    B  head_flag (0xFF)
    B  version
    B  reserved
    B  reserved
    I  session id
    I  sequence number
    B  channel
    B  end flag
    H  message id
    I  payload length
followed by payload (JSON terminated with "\\n" for requests).
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import struct
from collections.abc import Callable
from datetime import datetime
from typing import Any

_LOGGER = logging.getLogger(__name__)

HEADER = struct.Struct("<BBBBIIBBHI")

# Message ids (from sofiactl.pl)
LOGIN_REQ = 1000
LOGIN_RSP = 1001
LOGOUT_REQ = 1001
KEEPALIVE_REQ = 1006
SYSINFO_REQ = 1020
LOGSEARCH_REQ = 1442
CONFIG_GET = 1042
CONFIG_CHANNELTITLE_GET = 1048
ABILITY_GET = 1360
PTZ_REQ = 1400
SYSMANAGER_REQ = 1450
TIMEQUERY_REQ = 1452
GUARD_REQ = 1500
UNGUARD_REQ = 1502
ALARM_REQ = 1504
NET_SNAP_REQ = 1560
SYNC_TIME_REQ = 1590

RET_OK = (100, 515)

ERROR_CODES: dict[int, str] = {
    100: "OK",
    101: "Unknown error",
    102: "Version not supported",
    103: "Illegal request",
    104: "The user has logged in",
    105: "The user is not logged in",
    106: "Username or password is wrong",
    107: "No permission",
    108: "Timeout",
    117: "Wrong message format",
    118: "PTZ protocol not set",
    150: "Successful, the device needs to be restarted",
    202: "User not logged in",
    203: "The password is incorrect",
    204: "User illegal",
    205: "User is locked",
    206: "User is on the blacklist",
    207: "Username is already logged in",
    503: "Intercom has been turned on",
    605: "Feature not supported",
    607: "Configuration does not exist",
}

PTZ_DIRECTION_COMMANDS = (
    "DirectionUp",
    "DirectionDown",
    "DirectionLeft",
    "DirectionRight",
    "DirectionLeftUp",
    "DirectionLeftDown",
    "DirectionRightUp",
    "DirectionRightDown",
    "ZoomTile",
    "ZoomWide",
    "FocusNear",
    "FocusFar",
    "IrisLarge",
    "IrisSmall",
)
PTZ_PRESET_COMMANDS = ("GotoPreset", "SetPreset", "ClearPreset")


class SofiaError(Exception):
    """Generic protocol error."""


class SofiaConnectionError(SofiaError):
    """Cannot reach the device / connection dropped."""


class SofiaAuthError(SofiaError):
    """Wrong credentials."""


def sofia_hash(password: str) -> str:
    """XiongMai 'MD5' password hash (8 chars), same as md5basedHash in sofiactl."""
    digest = hashlib.md5(password.encode("utf-8")).digest()
    out = []
    for i in range(8):
        n = (digest[2 * i] + digest[2 * i + 1]) % 0x3E
        if n > 9:
            n += 61 if n > 35 else 55
        else:
            n += 0x30
        out.append(chr(n))
    return "".join(out)


def parse_int(value: Any) -> int | None:
    """Device returns numbers as ints or hex strings like '0x0001F3A0'."""
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        value = value.strip()
        try:
            if value.lower().startswith("0x"):
                return int(value, 16)
            return int(value)
        except ValueError:
            return None
    return None


def _decode_json(raw: bytes) -> dict[str, Any]:
    text = raw.rstrip(b"\x00\n\r ").decode("utf-8", errors="replace")
    if not text:
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Some firmwares put garbage / control chars into the reply
        cleaned = "".join(ch for ch in text if ch.isprintable())
        data = json.loads(cleaned)
    return data if isinstance(data, dict) else {"data": data}


AlarmCallback = Callable[[dict[str, Any]], None]
DisconnectCallback = Callable[[], None]


class SofiaClient:
    """Single persistent session with a Sofia device.

    One reader task demultiplexes the socket: replies go to the waiting request,
    unsolicited AlarmInfo packets (msg 1504, after GUARD) go to the alarm callback.
    """

    def __init__(
        self,
        host: str,
        port: int = 34567,
        username: str = "admin",
        password: str = "",
        hash_type: str = "md5",
        timeout: float = 10.0,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.hash_type = hash_type
        self.timeout = timeout

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._read_task: asyncio.Task | None = None
        self._keepalive_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._pending: asyncio.Future[tuple[int, bytes]] | None = None
        self._session = 0
        self._sequence = 0

        self.alive_interval = 20
        self.channel_count: int = 0
        self.device_type: str | None = None
        self.connected = False

        self.alarm_callback: AlarmCallback | None = None
        self.disconnect_callback: DisconnectCallback | None = None

    # ------------------------------------------------------------------ io

    @property
    def session_hex(self) -> str:
        return f"0x{self._session:08X}"

    def _build(self, msgid: int, payload: bytes) -> bytes:
        header = HEADER.pack(
            0xFF, 0, 0, 0, self._session, self._sequence, 0, 0, msgid, len(payload)
        )
        self._sequence += 1
        return header + payload

    async def _read_packet(self) -> tuple[dict[str, int], bytes]:
        assert self._reader is not None
        raw = await self._reader.readexactly(HEADER.size)
        head, ver, _r1, _r2, sid, seq, chan, endf, msgid, size = HEADER.unpack(raw)
        if head != 0xFF:
            raise SofiaError(f"Bad packet head 0x{head:02x}")
        payload = await self._reader.readexactly(size) if size else b""
        return (
            {"session": sid, "sequence": seq, "channel": chan, "end": endf, "msgid": msgid},
            payload,
        )

    async def _reader_loop(self) -> None:
        try:
            while True:
                head, payload = await self._read_packet()
                if head["session"]:
                    self._session = head["session"]
                msgid = head["msgid"]
                if msgid == ALARM_REQ:
                    self._handle_alarm(payload)
                    continue
                fut = self._pending
                if fut is not None and not fut.done():
                    fut.set_result((msgid, payload))
                else:
                    _LOGGER.debug("Unexpected packet msgid=%s len=%s", msgid, len(payload))
        except asyncio.CancelledError:
            raise
        except (asyncio.IncompleteReadError, ConnectionError, OSError, SofiaError) as err:
            _LOGGER.debug("Connection to %s lost: %s", self.host, err)
        finally:
            self._mark_disconnected()

    def _handle_alarm(self, payload: bytes) -> None:
        try:
            data = _decode_json(payload)
        except (ValueError, UnicodeDecodeError):
            _LOGGER.debug("Cannot decode alarm payload %r", payload[:200])
            return
        info = data.get("AlarmInfo", data)
        _LOGGER.debug("Alarm from %s: %s", self.host, info)
        if self.alarm_callback:
            try:
                self.alarm_callback(info)
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Error in alarm callback")

    def _mark_disconnected(self) -> None:
        was_connected = self.connected
        self.connected = False
        if self._pending is not None and not self._pending.done():
            self._pending.set_exception(SofiaConnectionError("Connection closed"))
        if self._writer is not None:
            with contextlib.suppress(Exception):
                self._writer.close()
        self._writer = None
        self._reader = None
        if was_connected and self.disconnect_callback:
            self.disconnect_callback()

    async def _request_raw(self, msgid: int, body: dict[str, Any] | None) -> tuple[int, bytes]:
        if not self.connected or self._writer is None:
            raise SofiaConnectionError("Not connected")
        async with self._lock:
            # The connection may have dropped while we waited for the lock
            # (e.g. the recorder's nightly auto-reboot).
            writer = self._writer
            if not self.connected or writer is None:
                raise SofiaConnectionError("Not connected")
            payload = b""
            if body is not None:
                if msgid != LOGIN_REQ:
                    body.setdefault("SessionID", self.session_hex)
                payload = json.dumps(body, separators=(",", ":")).encode("utf-8") + b"\n"
            loop = asyncio.get_running_loop()
            self._pending = loop.create_future()
            try:
                writer.write(self._build(msgid, payload))
                await writer.drain()
                return await asyncio.wait_for(self._pending, self.timeout)
            except asyncio.TimeoutError as err:
                raise SofiaConnectionError(f"Timeout waiting for reply to {msgid}") from err
            except (ConnectionError, OSError, RuntimeError) as err:
                raise SofiaConnectionError(str(err)) from err
            finally:
                self._pending = None

    async def request(self, msgid: int, body: dict[str, Any] | None = None) -> dict[str, Any]:
        _rid, payload = await self._request_raw(msgid, body)
        data = _decode_json(payload)
        ret = parse_int(data.get("Ret"))
        if ret is not None:
            data["Ret"] = ret
            data.setdefault("RetMessage", ERROR_CODES.get(ret, f"Error {ret}"))
        return data

    async def command(self, msgid: int, name: str, params: Any = None) -> dict[str, Any]:
        body: dict[str, Any] = {"Name": name}
        if params is not None:
            body[name] = params
        data = await self.request(msgid, body)
        ret = data.get("Ret")
        if ret is not None and ret not in RET_OK and ret != 150:
            raise SofiaError(f"{name} failed: {ret} {data.get('RetMessage')}")
        return data

    # ------------------------------------------------------------ session

    async def connect(self) -> dict[str, Any]:
        """Open TCP connection and log in. Raises SofiaAuthError / SofiaConnectionError."""
        await self.close()
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), self.timeout
            )
        except (OSError, asyncio.TimeoutError) as err:
            raise SofiaConnectionError(f"Cannot connect to {self.host}:{self.port}: {err}") from err

        self._session = 0
        self._sequence = 0
        self.connected = True
        self._read_task = asyncio.create_task(self._reader_loop(), name=f"sofia-reader-{self.host}")

        password = sofia_hash(self.password) if self.hash_type == "md5" else self.password
        try:
            reply = await self.request(
                LOGIN_REQ,
                {
                    "EncryptType": "MD5",
                    "LoginType": "DVRIP-Web",
                    "PassWord": password,
                    "UserName": self.username,
                },
            )
        except SofiaError:
            await self.close()
            raise

        ret = reply.get("Ret")
        if ret not in RET_OK:
            await self.close()
            if ret in (106, 203, 204, 205, 206):
                raise SofiaAuthError(f"Login failed: {ret} {reply.get('RetMessage')}")
            raise SofiaError(f"Login failed: {ret} {reply.get('RetMessage')}")

        sid = parse_int(reply.get("SessionID"))
        if sid:
            self._session = sid
        self.alive_interval = parse_int(reply.get("AliveInterval")) or 20
        self.channel_count = parse_int(reply.get("ChannelNum")) or self.channel_count
        self.device_type = reply.get("DeviceType ") or reply.get("DeviceType")
        self._keepalive_task = asyncio.create_task(
            self._keepalive_loop(), name=f"sofia-keepalive-{self.host}"
        )
        _LOGGER.debug("Logged in to %s session=%s", self.host, self.session_hex)
        return reply

    async def _keepalive_loop(self) -> None:
        interval = max(5, min(self.alive_interval, 60))
        while self.connected:
            await asyncio.sleep(interval)
            try:
                await self.request(KEEPALIVE_REQ, {"Name": "KeepAlive"})
            except SofiaError as err:
                _LOGGER.debug("Keepalive to %s failed: %s", self.host, err)
                self._mark_disconnected()
                return

    async def close(self) -> None:
        current = asyncio.current_task()
        for task in (self._keepalive_task, self._read_task):
            if task is not None and task is not current and not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
        self._keepalive_task = None
        self._read_task = None
        cb, self.disconnect_callback = self.disconnect_callback, None
        self._mark_disconnected()
        self.disconnect_callback = cb

    # ------------------------------------------------------------ queries

    async def get_system_info(self) -> dict[str, Any]:
        data = await self.command(SYSINFO_REQ, "SystemInfo")
        info = data.get("SystemInfo") or {}
        chans = parse_int(info.get("VideoInChannel"))
        digital = parse_int(info.get("DigChannel")) or 0
        if chans is not None:
            self.channel_count = max(self.channel_count, chans + digital)
        return info

    async def get_storage_info(self) -> list[dict[str, Any]]:
        data = await self.command(SYSINFO_REQ, "StorageInfo")
        return data.get("StorageInfo") or []

    async def get_work_state(self) -> dict[str, Any]:
        data = await self.command(SYSINFO_REQ, "WorkState")
        return data.get("WorkState") or {}

    async def get_channel_titles(self) -> list[str]:
        try:
            data = await self.command(CONFIG_CHANNELTITLE_GET, "ChannelTitle")
        except SofiaError:
            return []
        titles = data.get("ChannelTitle") or []
        return [str(t) for t in titles] if isinstance(titles, list) else []

    async def get_time(self) -> str | None:
        data = await self.command(TIMEQUERY_REQ, "OPTimeQuery")
        return data.get("OPTimeQuery")

    async def get_encode_config(self) -> list[dict[str, dict[str, Any]]]:
        """Read-only: video encoding per channel -> [{"main": {...}, "sub": {...}}, ...].

        Tries "Simplify.Encode" first, then "Encode". Each stream dict holds the
        device's Video settings (Resolution, FPS, BitRate, Compression, ...) plus
        VideoEnable. Nothing is ever written to the device.
        """
        for name in ("Simplify.Encode", "Encode"):
            try:
                data = await self.get_config(name)
            except SofiaConnectionError:
                raise
            except SofiaError:
                continue
            if isinstance(data, dict):
                data = [data]
            if not isinstance(data, list) or not data:
                continue
            channels: list[dict[str, dict[str, Any]]] = []
            for item in data:
                entry: dict[str, dict[str, Any]] = {}
                if isinstance(item, dict):
                    for key, label in (("MainFormat", "main"), ("ExtraFormat", "sub")):
                        fmt = item.get(key)
                        if isinstance(fmt, list):  # "Encode" has a list of main formats
                            fmt = fmt[0] if fmt else None
                        if isinstance(fmt, dict) and isinstance(fmt.get("Video"), dict):
                            entry[label] = {
                                **fmt["Video"],
                                "VideoEnable": fmt.get("VideoEnable"),
                                "AudioEnable": fmt.get("AudioEnable"),
                            }
                channels.append(entry)
            if any(channels):
                return channels
        return []

    async def read_raw(self, msgid: int, name: str) -> dict[str, Any]:
        """Read-only probe for diagnostics: returns the reply, or {"error": ...}."""
        try:
            return await self.request(msgid, {"Name": name})
        except SofiaConnectionError:
            raise
        except (SofiaError, ValueError) as err:
            return {"error": str(err)}

    async def query_log(
        self, begin: datetime, end: datetime, max_pages: int = 20
    ) -> list[dict[str, Any]]:
        """Read-only: the recorder's event log between begin and end (device local time)."""
        entries: list[dict[str, Any]] = []
        position = 0
        for _ in range(max_pages):
            data = await self.request(
                LOGSEARCH_REQ,
                {
                    "Name": "OPLogQuery",
                    "OPLogQuery": {
                        "BeginTime": begin.strftime("%Y-%m-%d %H:%M:%S"),
                        "EndTime": end.strftime("%Y-%m-%d %H:%M:%S"),
                        "LogPosition": position,
                        "Type": "LogAll",
                    },
                },
            )
            page = data.get("OPLogQuery") or []
            if not isinstance(page, list) or not page:
                break
            entries.extend(e for e in page if isinstance(e, dict))
            last_pos = parse_int(page[-1].get("Position"))
            if last_pos is None or last_pos + 1 <= position or len(page) < 2:
                break
            position = last_pos + 1
        return entries

    async def get_config(self, name: str) -> Any:
        data = await self.command(CONFIG_GET, name)
        return data.get(name)

    # ------------------------------------------------------------ actions

    async def start_alarm_monitoring(self) -> bool:
        """GUARD: ask the device to push AlarmInfo packets on this session."""
        try:
            data = await self.request(GUARD_REQ, {"Name": ""})
        except SofiaError as err:
            _LOGGER.debug("GUARD not supported by %s: %s", self.host, err)
            return False
        return data.get("Ret") in RET_OK

    async def snapshot(self, channel: int = 0) -> bytes | None:
        """Get JPEG snapshot (OPSNAP). Not all firmwares support it."""
        _rid, payload = await self._request_raw(
            NET_SNAP_REQ, {"Name": "OPSNAP", "OPSNAP": {"Channel": channel}}
        )
        start = payload.find(b"\xff\xd8")
        if start < 0:
            _LOGGER.debug("OPSNAP on %s returned no JPEG (%r)", self.host, payload[:120])
            return None
        return payload[start:]

    async def set_time(self, when: datetime | None = None) -> None:
        when = when or datetime.now()
        stamp = when.strftime("%Y-%m-%d %H:%M:%S")
        # As in sofiactl: we don't know which variant the device wants, so try both.
        with contextlib.suppress(SofiaError):
            await self.command(SYNC_TIME_REQ, "OPTimeSettingNoRTC", stamp)
        await self.command(SYSMANAGER_REQ, "OPTimeSetting", stamp)

    async def reboot(self) -> None:
        body = {"Name": "OPMachine", "OPMachine": {"Action": "Reboot"}}
        try:
            await self.request(SYSMANAGER_REQ, body)
        except SofiaConnectionError:
            pass  # device usually drops the connection immediately
        await self.close()

    async def ptz(
        self,
        channel: int,
        command: str,
        preset: int = 0,
        step: int = 5,
        duration: float = 0.5,
    ) -> None:
        """Move PTZ. Direction commands start, wait `duration`, then stop."""

        async def send(cmd: str, preset_value: int) -> None:
            await self.command(
                PTZ_REQ,
                "OPPTZControl",
                {
                    "Command": cmd,
                    "Parameter": {
                        "AUX": {"Number": 0, "Status": "On"},
                        "Channel": channel,
                        "MenuOpts": "Enter",
                        "POINT": {"bottom": 0, "left": 0, "right": 0, "top": 0},
                        "Pattern": "Start",
                        "Preset": preset_value,
                        "Step": step,
                        "Tour": 0,
                    },
                },
            )

        if command in PTZ_PRESET_COMMANDS:
            await send(command, max(0, preset))
            return
        await send(command, 65535)  # start movement
        await asyncio.sleep(duration)
        await send(command, -1)  # stop movement
