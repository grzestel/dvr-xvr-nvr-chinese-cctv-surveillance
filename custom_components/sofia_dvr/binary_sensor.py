"""Binary sensors: motion / human (push), video loss and recording (polled)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SENSOR_OPTIONS

from .coordinator import SofiaConfigEntry, SofiaCoordinator
from .entity import SofiaEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class SofiaBinaryDescription(BinarySensorEntityDescription):
    value_fn: Callable[[SofiaCoordinator, int], bool | None]


DESCRIPTIONS: tuple[SofiaBinaryDescription, ...] = (
    SofiaBinaryDescription(
        key="motion",
        translation_key="motion",
        device_class=BinarySensorDeviceClass.MOTION,
        value_fn=lambda c, ch: c.motion.get(ch, False),
    ),
    SofiaBinaryDescription(
        key="human",
        translation_key="human",
        device_class=BinarySensorDeviceClass.OCCUPANCY,
        value_fn=lambda c, ch: c.human.get(ch, False),
    ),
    SofiaBinaryDescription(
        key="video_loss",
        translation_key="video_loss",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda c, ch: c.video_loss(ch),
    ),
    SofiaBinaryDescription(
        key="recording",
        translation_key="recording",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda c, ch: c.recording(ch),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SofiaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    enabled = [
        desc
        for desc in DESCRIPTIONS
        if entry.options.get(*SENSOR_OPTIONS[desc.key])
    ]
    disabled_keys = {d.key for d in DESCRIPTIONS} - {d.key for d in enabled}

    # Remove entities of sensor types switched off in the options.
    registry = er.async_get(hass)
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.domain == "binary_sensor" and any(
            reg_entry.unique_id.endswith(f"_{key}") for key in disabled_keys
        ):
            registry.async_remove(reg_entry.entity_id)

    async_add_entities(
        SofiaBinarySensor(coordinator, desc, ch)
        for ch in range(coordinator.channel_count)
        for desc in enabled
    )


class SofiaBinarySensor(SofiaEntity, BinarySensorEntity):
    entity_description: SofiaBinaryDescription

    def __init__(
        self, coordinator: SofiaCoordinator, description: SofiaBinaryDescription, channel: int
    ) -> None:
        super().__init__(coordinator, description.key, channel)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.coordinator, self.channel or 0)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key in ("motion", "human"):
            last = self.coordinator.last_alarm.get(self.channel or 0)
            attrs: dict[str, Any] = {
                "alarm_push": self.coordinator.alarm_push,
                "polling": self.coordinator.motion_polling,
            }
            if last:
                attrs["last_event"] = last.get("Event")
                attrs["last_event_time"] = last.get("StartTime")
            return attrs
        return None
