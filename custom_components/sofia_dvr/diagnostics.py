"""Diagnostics for Sofia DVR (Settings -> Devices & services -> ... -> Download diagnostics).

Everything here is READ-ONLY: only "get" requests are sent to the recorder.
"""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import LOG_DAYS

from .coordinator import SofiaConfigEntry
from .sofia import ABILITY_GET, CONFIG_GET, SYSINFO_REQ, SofiaConnectionError

_IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")

TO_REDACT = {
    CONF_PASSWORD,
    CONF_USERNAME,
    CONF_HOST,
    "PassWord",
    "Password",
    "Pwd",
    "pwd",
    "passwd",
    "UserName",
    "User",
    "SessionID",
    "SerialNo",
    "SerialID",
    "MAC",
    "Mac",
    "MacAddr",
    "MacAddress",
    "MainRtspUrl",
    "SubRtspUrl",
    "HostIP",
    "GateWay",
    "Submask",
    "IP",
    "IPAddress",
    "DeviceIP",
    "rtsp_url_template",
}

# Read-only config sections where XiongMai firmwares keep encoding / IP channel data.
CONFIG_SECTIONS = (
    "Simplify.Encode",
    "Encode",
    "AVEnc",
    "AVEnc.VideoWidget",
    "AVEnc.EncodeStaticParam",
    "Camera",
    "NetWork.RemoteDeviceV3",
    "NetWork.RemoteDevice",
    "NetWork.DigManagerShow",
    "General.General",
    "Record",
)
ABILITIES = (
    "SystemFunction",
    "Encode264ability",
    "MultiVstd",
    "VencMaxFps",
    "ChannelSystemFunction",
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SofiaConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    client = coordinator.client
    device: dict[str, Any] = {}
    if client.connected:
        try:
            device["SystemInfo"] = await client.read_raw(SYSINFO_REQ, "SystemInfo")
            device["WorkState"] = await client.read_raw(SYSINFO_REQ, "WorkState")
            device["config"] = {n: await client.read_raw(CONFIG_GET, n) for n in CONFIG_SECTIONS}
            device["ability"] = {n: await client.read_raw(ABILITY_GET, n) for n in ABILITIES}
            now = dt_util.now().replace(tzinfo=None)
            try:
                log = await client.query_log(now - timedelta(days=LOG_DAYS), now)
            except SofiaConnectionError:
                raise
            except Exception as err:  # noqa: BLE001
                device["log"] = {"error": str(err)}
            else:
                device["log"] = {
                    "entries": len(log),
                    "types": dict(Counter(str(e.get("Type")) for e in log)),
                    "newest": [
                        {"Type": e.get("Type"), "Time": e.get("Time"), "Data": _IP.sub("x.x.x.x", str(e.get("Data", "")))}
                        for e in sorted(log, key=lambda e: str(e.get("Time")), reverse=True)[:60]
                    ],
                }
        except SofiaConnectionError as err:
            device["error"] = f"connection lost: {err}"
    else:
        device["error"] = "not connected"

    data = coordinator.data
    return async_redact_data(
        {
            "entry": {"data": dict(entry.data), "options": dict(entry.options)},
            "state": {
                "connected": client.connected,
                "channel_count": coordinator.channel_count,
                "alarm_push": coordinator.alarm_push,
                "motion_polling": coordinator.motion_polling,
                "device_type": client.device_type,
                "channel_titles": data.channel_titles if data else [],
                "encode_parsed": data.encode if data else [],
                "last_start_event": coordinator.last_start_event,
            },
            "device": device,
        },
        TO_REDACT,
    )
