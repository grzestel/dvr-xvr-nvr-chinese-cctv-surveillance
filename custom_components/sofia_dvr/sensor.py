"""Sensors: storage and uptime."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfInformation
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SofiaConfigEntry, SofiaCoordinator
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
    SofiaSensorDescription(
        key="last_boot",
        translation_key="last_boot",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c: c.last_boot(),
    ),
)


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
    async_add_entities(entities)


class SofiaSensor(SofiaEntity, SensorEntity):
    entity_description: SofiaSensorDescription

    def __init__(self, coordinator: SofiaCoordinator, description: SofiaSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.entity_description.value_fn(self.coordinator)
