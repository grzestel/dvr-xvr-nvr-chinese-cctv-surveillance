"""Per-channel "PTZ" switch: turns PTZ control entities (buttons, speed) on or off."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_PTZ_CHANNELS, ptz_channels
from .coordinator import SofiaConfigEntry, SofiaCoordinator
from .entity import SofiaEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SofiaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(SofiaPtzSwitch(coordinator, ch) for ch in range(coordinator.channel_count))


class SofiaPtzSwitch(SofiaEntity, SwitchEntity):
    """Enable PTZ controls for one channel (stored in the entry options)."""

    _attr_translation_key = "ptz"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:pan"

    def __init__(self, coordinator: SofiaCoordinator, channel: int) -> None:
        super().__init__(coordinator, "ptz_enabled", channel)

    @property
    def available(self) -> bool:
        return True  # a setting, usable even while the recorder is offline

    @property
    def is_on(self) -> bool:
        return self.channel in ptz_channels(self.coordinator.config_entry.options)

    async def _set(self, on: bool) -> None:
        entry = self.coordinator.config_entry
        chans = ptz_channels(entry.options)
        chans = chans | {self.channel} if on else chans - {self.channel}
        # Changing options reloads the entry, which adds/removes the PTZ entities.
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_PTZ_CHANNELS: sorted(chans)}
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
