"""Buttons: reboot and time synchronisation."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import SofiaConfigEntry, SofiaCoordinator
from .entity import SofiaEntity
from .sofia import SofiaError

PARALLEL_UPDATES = 1

REBOOT = ButtonEntityDescription(
    key="reboot",
    device_class=ButtonDeviceClass.RESTART,
    entity_category=EntityCategory.CONFIG,
)
SYNC_TIME = ButtonEntityDescription(
    key="sync_time",
    translation_key="sync_time",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SofiaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([SofiaButton(coordinator, REBOOT), SofiaButton(coordinator, SYNC_TIME)])


class SofiaButton(SofiaEntity, ButtonEntity):
    def __init__(self, coordinator: SofiaCoordinator, description: ButtonEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        client = self.coordinator.client
        try:
            if self.entity_description.key == "reboot":
                await client.reboot()
            else:
                # Device clock is local time; use HA's configured time zone.
                await client.set_time(dt_util.now().replace(tzinfo=None))
        except SofiaError as err:
            raise HomeAssistantError(f"{self.entity_description.key} failed: {err}") from err
