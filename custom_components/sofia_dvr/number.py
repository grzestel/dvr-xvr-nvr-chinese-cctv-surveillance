"""PTZ speed and move time for channels with PTZ enabled."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberEntityDescription,
    NumberMode,
    RestoreNumber,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ptz_channels
from .coordinator import SofiaConfigEntry, SofiaCoordinator
from .entity import SofiaEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PtzNumberDescription(NumberEntityDescription):
    default: float


NUMBERS = (
    PtzNumberDescription(
        key="ptz_speed",
        translation_key="ptz_speed",
        native_min_value=1,
        native_max_value=8,
        native_step=1,
        mode=NumberMode.SLIDER,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:speedometer",
        default=5,
    ),
    PtzNumberDescription(
        key="ptz_duration",
        translation_key="ptz_duration",
        native_min_value=0.1,
        native_max_value=5,
        native_step=0.1,
        mode=NumberMode.BOX,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:timer-outline",
        default=0.5,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SofiaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    enabled = ptz_channels(entry.options)
    remove_stale_ptz(hass, entry, "number", enabled)
    async_add_entities(
        SofiaPtzNumber(coordinator, ch, desc) for ch in sorted(enabled)
        if ch < coordinator.channel_count for desc in NUMBERS
    )


def remove_stale_ptz(hass: HomeAssistant, entry: SofiaConfigEntry, domain: str, enabled: set[int]) -> None:
    """Remove PTZ entities of channels whose PTZ switch is off."""
    registry = er.async_get(hass)
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.domain != domain or "_ptz_" not in reg_entry.unique_id:
            continue
        if reg_entry.unique_id.endswith("_ptz_enabled"):
            continue
        try:
            channel = int(reg_entry.unique_id.rsplit("_ptz_", 1)[0].rsplit("_", 1)[1])
        except (IndexError, ValueError):
            continue
        if channel not in enabled:
            registry.async_remove(reg_entry.entity_id)


class SofiaPtzNumber(SofiaEntity, RestoreNumber):
    entity_description: PtzNumberDescription

    def __init__(self, coordinator: SofiaCoordinator, channel: int, description: PtzNumberDescription) -> None:
        super().__init__(coordinator, description.key, channel)
        self.entity_description = description
        self._attr_native_value = description.default

    @property
    def available(self) -> bool:
        return True

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) and last.native_value is not None:
            self._attr_native_value = last.native_value
        self.coordinator.ptz_settings[(self.channel, self.entity_description.key)] = self._attr_native_value

    async def async_set_native_value(self, value: float) -> None:
        self._attr_native_value = value
        self.coordinator.ptz_settings[(self.channel, self.entity_description.key)] = value
        self.async_write_ha_state()
