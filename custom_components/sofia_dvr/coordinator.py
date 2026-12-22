"""Data coordinator for Sofia DVR: keeps one session open, polls state, receives alarms."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    BOOT_LOG_KEYWORDS,
    LOG_DAYS,
    LOG_REFRESH,
    CONF_ALARM_PUSH,
    CONF_ENCODING_ENABLED,
    ENCODING_REFRESH,
    CONF_HASH_TYPE,
    CONF_MOTION_ENABLED,
    CONF_POLL_INTERVAL,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_ALARM,
    HASH_MD5,
    HUMAN_EVENTS,
    MOTION_EVENTS,
    MOTION_SAFETY_TIMEOUT,
)
from .sofia import SofiaAuthError, SofiaClient, SofiaConnectionError, SofiaError, parse_int

_LOGGER = logging.getLogger(__name__)

type SofiaConfigEntry = ConfigEntry[SofiaCoordinator]


@dataclass
class SofiaData:
    """Polled state."""

    system_info: dict[str, Any] = field(default_factory=dict)
    storage: list[dict[str, Any]] = field(default_factory=list)
    work_state: dict[str, Any] = field(default_factory=dict)
    channel_titles: list[str] = field(default_factory=list)
    encode: list[dict[str, dict[str, Any]]] = field(default_factory=list)


def _bit(mask: Any, channel: int) -> bool | None:
    value = parse_int(mask)
    if value is None:
        return None
    return bool(value & (1 << channel))


class SofiaCoordinator(DataUpdateCoordinator[SofiaData]):
    """Coordinator for one Sofia device."""

    config_entry: SofiaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SofiaConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_HOST]}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = SofiaClient(
            host=entry.data[CONF_HOST],
            port=entry.data[CONF_PORT],
            username=entry.data[CONF_USERNAME],
            password=entry.data.get(CONF_PASSWORD, ""),
            hash_type=entry.data.get(CONF_HASH_TYPE, HASH_MD5),
        )
        self.client.alarm_callback = self._on_alarm
        self.client.disconnect_callback = self._on_disconnect

        self.alarm_push = False
        self.channel_count = 1
        self.motion: dict[int, bool] = {}
        self.human: dict[int, bool] = {}
        self.last_alarm: dict[int, dict[str, Any]] = {}
        self._clear_timers: dict[tuple[str, int], CALLBACK_TYPE] = {}
        self._last_full = 0.0
        self._last_encode = 0.0
        self.ptz_settings: dict[tuple[int, str], float] = {}
        self.last_start: datetime | None = None
        self.last_start_event: dict[str, Any] | None = None
        self._last_log = 0.0
        self.motion_enabled = True
        self.motion_polling = False
        self._session_info: tuple[dict[str, Any], list[str]] = ({}, [])

    # ----------------------------------------------------------- session

    async def _connect(self) -> None:
        await self.client.connect()
        system_info = await self.client.get_system_info()
        titles = await self.client.get_channel_titles()
        self.channel_count = max(1, self.client.channel_count, len(titles))
        opts = self.config_entry.options
        self.motion_enabled = opts.get(CONF_MOTION_ENABLED, True)
        self.alarm_push = False
        if self.motion_enabled and opts.get(CONF_ALARM_PUSH, True):
            self.alarm_push = await self.client.start_alarm_monitoring()
        # Without push alarms we poll WorkState (motion bitmask) more often (0 = off).
        poll = int(opts.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL))
        self.motion_polling = self.motion_enabled and not self.alarm_push and poll > 0
        self.update_interval = timedelta(
            seconds=poll if self.motion_polling else DEFAULT_SCAN_INTERVAL
        )
        self._session_info = (system_info, titles)
        _LOGGER.debug(
            "Connected to %s: %s channels, alarm push=%s",
            self.client.host,
            self.channel_count,
            self.alarm_push,
        )

    async def _async_update_data(self) -> SofiaData:
        system_info = self.data.system_info if self.data else {}
        try:
            if not self.client.connected:
                await self._connect()
                system_info, titles = self._session_info
                fresh = True
            else:
                titles = self.data.channel_titles if self.data else []
                fresh = False
            # In fast-poll mode refresh slow data (disk, uptime) only once a minute.
            now = time.monotonic()
            full = (
                fresh
                or self.data is None
                or now - self._last_full >= DEFAULT_SCAN_INTERVAL - 1
            )
            if full:
                self._last_full = now
                if not fresh:
                    system_info = await self._optional(self.client.get_system_info(), system_info)
                storage = await self._optional(self.client.get_storage_info(), [])
            else:
                system_info = self.data.system_info
                storage = self.data.storage
            work_state = await self._optional(self.client.get_work_state(), {})
            encode = self.data.encode if self.data else []
            if self.config_entry.options.get(CONF_ENCODING_ENABLED, True) and (
                fresh or time.monotonic() - self._last_encode >= ENCODING_REFRESH
            ):
                self._last_encode = time.monotonic()
                encode = await self._optional(self.client.get_encode_config(), encode)
            if fresh or time.monotonic() - self._last_log >= LOG_REFRESH:
                self._last_log = time.monotonic()
                await self._optional(self._scan_log_for_start(), None)
        except SofiaAuthError as err:
            await self.client.close()
            raise ConfigEntryAuthFailed(str(err)) from err
        except SofiaError as err:
            await self.client.close()
            raise UpdateFailed(f"Error communicating with {self.client.host}: {err}") from err

        if self.motion_polling:
            self._apply_workstate_motion(work_state)

        return SofiaData(
            system_info=system_info,
            storage=storage,
            work_state=work_state,
            channel_titles=titles,
            encode=encode,
        )

    async def _optional(self, coro: Any, default: Any) -> Any:
        """Run a query; a device-side error (e.g. no disk) returns default, connection errors propagate."""
        try:
            return await coro
        except SofiaConnectionError:
            raise
        except SofiaError as err:
            _LOGGER.debug("Query failed on %s: %s", self.client.host, err)
            return default

    async def async_shutdown(self) -> None:
        for unsub in self._clear_timers.values():
            unsub()
        self._clear_timers.clear()
        self.client.disconnect_callback = None
        await self.client.close()
        await super().async_shutdown()

    @callback
    def _on_disconnect(self) -> None:
        _LOGGER.debug("Session with %s dropped, reconnecting", self.client.host)
        self.async_update_listeners()
        self.hass.async_create_task(self.async_request_refresh())

    # ------------------------------------------------------------ alarms

    @callback
    def _on_alarm(self, info: dict[str, Any]) -> None:
        channel = parse_int(info.get("Channel")) or 0
        event = str(info.get("Event", ""))
        status = str(info.get("Status", "")).lower()
        active = status in ("start", "1", "true", "on")

        self.last_alarm[channel] = {**info, "received": dt_util.utcnow().isoformat()}
        self.hass.bus.async_fire(
            EVENT_ALARM,
            {
                "entry_id": self.config_entry.entry_id,
                "host": self.client.host,
                "channel": channel,
                "event": event,
                "status": info.get("Status"),
                "start_time": info.get("StartTime"),
                "raw": info,
            },
        )

        if event in MOTION_EVENTS:
            self._set_state("motion", self.motion, channel, active)
        if event in HUMAN_EVENTS:
            self._set_state("human", self.human, channel, active)
        self.async_update_listeners()

    @callback
    def _set_state(self, kind: str, store: dict[int, bool], channel: int, active: bool) -> None:
        store[channel] = active
        key = (kind, channel)
        if unsub := self._clear_timers.pop(key, None):
            unsub()
        if active:

            @callback
            def _clear(_now: datetime) -> None:
                self._clear_timers.pop(key, None)
                store[channel] = False
                self.async_update_listeners()

            self._clear_timers[key] = async_call_later(self.hass, MOTION_SAFETY_TIMEOUT, _clear)

    @callback
    def _apply_workstate_motion(self, work_state: dict[str, Any]) -> None:
        alarm_state = work_state.get("AlarmState") or {}
        mask = alarm_state.get("VideoMotion")
        for ch in range(self.channel_count):
            value = _bit(mask, ch)
            if value is not None:
                self.motion[ch] = value

    # ----------------------------------------------------------- helpers

    @property
    def serial(self) -> str:
        info = self.data.system_info if self.data else {}
        return str(info.get("SerialNo") or self.config_entry.unique_id or self.client.host)

    def channel_title(self, channel: int) -> str:
        titles = self.data.channel_titles if self.data else []
        if channel < len(titles) and titles[channel].strip():
            return titles[channel].strip()
        return f"Kanał {channel + 1}"

    def video_loss(self, channel: int) -> bool | None:
        alarm_state = (self.data.work_state if self.data else {}).get("AlarmState") or {}
        return _bit(alarm_state.get("VideoLoss"), channel)

    def recording(self, channel: int) -> bool | None:
        states = (self.data.work_state if self.data else {}).get("ChannelState") or []
        if channel < len(states) and isinstance(states[channel], dict):
            rec = states[channel].get("Record")
            if rec is None:
                return None
            return bool(parse_int(rec)) if not isinstance(rec, bool) else rec
        return None

    async def _scan_log_for_start(self) -> None:
        """Find the newest start/reboot entry in the recorder's event log (read-only)."""
        now = dt_util.now().replace(tzinfo=None)
        entries = await self.client.query_log(now - timedelta(days=LOG_DAYS), now)
        best: tuple[datetime, dict[str, Any]] | None = None
        for entry in entries:
            kind = str(entry.get("Type", "")).lower()
            if not any(k in kind for k in BOOT_LOG_KEYWORDS):
                continue
            try:
                when = datetime.strptime(str(entry.get("Time")), "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if best is None or when > best[0]:
                best = (when, entry)
        if best:
            self.last_start = dt_util.as_utc(best[0].replace(tzinfo=dt_util.get_default_time_zone()))
            self.last_start_event = {"type": best[1].get("Type"), "time": best[1].get("Time")}

    def encode_info(self, channel: int, stream: str) -> dict[str, Any] | None:
        """Read-only encoding settings of a channel's "main" or "sub" stream."""
        enc = self.data.encode if self.data else []
        if channel < len(enc):
            return enc[channel].get(stream)
        return None

    def storage_totals(self) -> tuple[float, float] | None:
        """(total_mb, free_mb) summed over all disks/partitions."""
        total = free = 0
        found = False
        for disk in self.data.storage if self.data else []:
            for part in disk.get("Partition") or []:
                t = parse_int(part.get("TotalSpace"))
                r = parse_int(part.get("RemainSpace"))
                if t is None:
                    continue
                found = True
                total += t
                free += r or 0
        return (total, free) if found else None

    def total_runtime_minutes(self) -> int | None:
        """Total running time reported by the recorder (DeviceRunTime, minutes)."""
        info = self.data.system_info if self.data else {}
        return parse_int(info.get("DeviceRunTime"))
