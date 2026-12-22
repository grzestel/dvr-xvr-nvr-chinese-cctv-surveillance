"""Sensors: storage and uptime."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfInformation
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import CONF_ENCODING_ENABLED
from .coordinator import SofiaConfigEntry, SofiaCoordinator
from .sofia import parse_int
from .entity import SofiaEntity

PARALLEL_UPDATES = 0


def _total(c: SofiaCoordinator) -> float | None:
    t = c.storage_totals()
    return round(t[0] / 1024, 2) if t else None


def _free(c: SofiaCoordinator) -> float | None:
    t = c.storage_totals()
    return round(t[1] / 1024, 2) if t else None


def _used_pct(c: SofiaCoordinator) -> float | None:
    t = c.storage_totals()
    if not t or not t[0]:
        return None
    return round(100 * (t[0] - t[1]) / t[0], 1)


@dataclass(frozen=True, kw_only=True)
class SofiaSensorDescription(SensorEntityDescription):
    value_fn: Callable[[SofiaCoordinator], float | datetime | str | None]


DESCRIPTIONS: tuple[SofiaSensorDescription, ...] = (
    SofiaSensorDescription(
        key="disk_total",
        translation_key="disk_total",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.GIGABYTES,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=1,
        value_fn=_total,
    ),
    SofiaSensorDescription(
        key="disk_free",
        translation_key="disk_free",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.GIGABYTES,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=1,
        value_fn=_free,
    ),
    SofiaSensorDescription(
        key="disk_used",
        translation_key="disk_used",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_used_pct,
    ),
)


_PL_UNITS = (
    ("rok", "lata", "lat"),
    ("miesiąc", "miesiące", "miesięcy"),
    ("dzień", "dni", "dni"),
    ("godzina", "godziny", "godzin"),
    ("minuta", "minuty", "minut"),
)
_EN_UNITS = (("year", "years"), ("month", "months"), ("day", "days"), ("hour", "hours"), ("minute", "minutes"))


def _pl_plural(n: int, forms: tuple[str, str, str]) -> str:
    if n == 1:
        return forms[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return forms[1]
    return forms[2]


def split_runtime(total_minutes: int) -> tuple[int, int, int, int, int]:
    """Minutes -> (years, months, days, hours, minutes); 1 year = 365 d, 1 month = 30 d."""
    days_total, rest = divmod(total_minutes, 1440)
    years, days_rest = divmod(days_total, 365)
    months, days = divmod(days_rest, 30)
    hours, minutes = divmod(rest, 60)
    return years, months, days, hours, minutes


def format_runtime(total_minutes: int, language: str) -> str:
    parts = split_runtime(total_minutes)
    out = []
    for i, n in enumerate(parts):
        if n == 0 and out == [] and i < 4:
            continue  # skip leading zero units
        if language.startswith("pl"):
            out.append(f"{n} {_pl_plural(n, _PL_UNITS[i])}")
        else:
            out.append(f"{n} {_EN_UNITS[i][0] if n == 1 else _EN_UNITS[i][1]}")
    return " ".join(out)


class SofiaRuntimeSensor(SofiaEntity, SensorEntity):
    """Total running time of the recorder, recalculated once a day."""

    _attr_translation_key = "total_runtime"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:timer-sand"

    def __init__(self, coordinator: SofiaCoordinator) -> None:
        super().__init__(coordinator, "total_runtime")
        self._day: date | None = None
        self._value: str | None = None
        self._attrs: dict | None = None

    def _refresh(self) -> None:
        today = dt_util.now().date()
        if self._day == today and self._value is not None:
            return
        minutes = self.coordinator.total_runtime_minutes()
        if minutes is None:
            return
        y, mo, d, h, mi = split_runtime(minutes)
        self._day = today
        self._value = format_runtime(minutes, self.hass.config.language or "en")
        self._attrs = {
            "years": y,
            "months": mo,
            "days": d,
            "hours": h,
            "minutes": mi,
            "total_days": round(minutes / 1440, 1),
            "total_minutes": minutes,
            "calculated_on": today.isoformat(),
        }

    @property
    def native_value(self) -> str | None:
        self._refresh()
        return self._value

    @property
    def extra_state_attributes(self) -> dict | None:
        self._refresh()
        return self._attrs


class SofiaLastStartSensor(SofiaEntity, SensorEntity):
    """Last start of the recorder, taken from its event log (scanned every 6 hours)."""

    _attr_translation_key = "last_start"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SofiaCoordinator) -> None:
        super().__init__(coordinator, "last_start")

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.last_start

    @property
    def extra_state_attributes(self) -> dict | None:
        ev = self.coordinator.last_start_event
        return {"log_type": ev["type"], "log_time": ev["time"]} if ev else None


class SofiaEncodingSensor(SofiaEntity, SensorEntity):
    """Read-only resolution of one stream of one channel; details in attributes."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:video-high-definition"

    def __init__(self, coordinator: SofiaCoordinator, channel: int, stream: str) -> None:
        super().__init__(coordinator, f"resolution_{stream}", channel)
        self._stream = stream
        self._attr_translation_key = f"resolution_{stream}"

    @property
    def _info(self) -> dict | None:
        return self.coordinator.encode_info(self.channel or 0, self._stream)

    @property
    def native_value(self) -> str | None:
        info = self._info
        if not info:
            return None
        res = info.get("Resolution")
        return str(res) if res not in (None, "") else None

    @property
    def extra_state_attributes(self) -> dict | None:
        info = self._info
        if not info:
            return None
        attrs = {
            "fps": parse_int(info.get("FPS")),
            "bitrate_kbps": parse_int(info.get("BitRate")),
            "bitrate_control": info.get("BitRateControl"),
            "codec": info.get("Compression"),
            "quality": parse_int(info.get("Quality")),
            "gop": parse_int(info.get("GOP")),
            "video_enabled": info.get("VideoEnable"),
            "audio_enabled": info.get("AudioEnable"),
        }
        return {k: v for k, v in attrs.items() if v is not None}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SofiaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities = [SofiaSensor(coordinator, d) for d in DESCRIPTIONS]
    if coordinator.storage_totals() is None:
        # No disk / SD card reported: skip storage sensors.
        entities = [e for e in entities if not e.entity_description.key.startswith("disk")]
    entities.append(SofiaRuntimeSensor(coordinator))
    entities.append(SofiaLastStartSensor(coordinator))
    registry = er.async_get(hass)
    # "Last boot" was replaced by "Total running time" (DeviceRunTime is a lifetime counter).
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.domain == "sensor" and reg_entry.unique_id.endswith("_last_boot"):
            registry.async_remove(reg_entry.entity_id)
    if entry.options.get(CONF_ENCODING_ENABLED, True):
        for ch in range(coordinator.channel_count):
            for stream in ("main", "sub"):
                if coordinator.encode_info(ch, stream):
                    entities.append(SofiaEncodingSensor(coordinator, ch, stream))
    else:
        for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
            if reg_entry.domain == "sensor" and "_resolution_" in reg_entry.unique_id:
                registry.async_remove(reg_entry.entity_id)
    async_add_entities(entities)


class SofiaSensor(SofiaEntity, SensorEntity):
    entity_description: SofiaSensorDescription

    def __init__(self, coordinator: SofiaCoordinator, description: SofiaSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.entity_description.value_fn(self.coordinator)
