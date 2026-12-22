"""Buttons: reboot, time synchronisation and PTZ controls."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import SofiaConfigEntry, SofiaCoordinator
from .entity import SofiaEntity
from .const import ptz_channels
from .number import remove_stale_ptz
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
    entities: list[ButtonEntity] = [SofiaButton(coordinator, REBOOT), SofiaButton(coordinator, SYNC_TIME)]
    enabled = ptz_channels(entry.options)
    remove_stale_ptz(hass, entry, "button", enabled)
    for ch in sorted(enabled):
        if ch < coordinator.channel_count:
            entities.extend(SofiaPtzButton(coordinator, ch, d) for d in PTZ_BUTTONS)
    async_add_entities(entities)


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


@dataclass(frozen=True, kw_only=True)
class PtzButtonDescription(ButtonEntityDescription):
    command: str
    preset: int = 0


PTZ_BUTTONS: tuple[PtzButtonDescription, ...] = (
    PtzButtonDescription(key="ptz_up", translation_key="ptz_up", icon="mdi:arrow-up-bold", command="DirectionUp"),
    PtzButtonDescription(key="ptz_down", translation_key="ptz_down", icon="mdi:arrow-down-bold", command="DirectionDown"),
    PtzButtonDescription(key="ptz_left", translation_key="ptz_left", icon="mdi:arrow-left-bold", command="DirectionLeft"),
    PtzButtonDescription(key="ptz_right", translation_key="ptz_right", icon="mdi:arrow-right-bold", command="DirectionRight"),
    PtzButtonDescription(key="ptz_zoom_in", translation_key="ptz_zoom_in", icon="mdi:magnify-plus", command="ZoomTile"),
    PtzButtonDescription(key="ptz_zoom_out", translation_key="ptz_zoom_out", icon="mdi:magnify-minus", command="ZoomWide"),
    PtzButtonDescription(key="ptz_focus_near", translation_key="ptz_focus_near", icon="mdi:image-filter-center-focus", command="FocusNear", entity_registry_enabled_default=False),
    PtzButtonDescription(key="ptz_focus_far", translation_key="ptz_focus_far", icon="mdi:image-filter-center-focus-weak", command="FocusFar", entity_registry_enabled_default=False),
    *(
        PtzButtonDescription(
            key=f"ptz_preset_{n}",
            translation_key="ptz_preset",
            translation_placeholders={"preset": str(n)},
            icon="mdi:numeric-%d-box-outline" % n,
            command="GotoPreset",
            preset=n,
        )
        for n in range(1, 5)
    ),
)


class SofiaPtzButton(SofiaEntity, ButtonEntity):
    """One PTZ action on one channel."""

    entity_description: PtzButtonDescription

    def __init__(self, coordinator: SofiaCoordinator, channel: int, description: PtzButtonDescription) -> None:
        super().__init__(coordinator, description.key, channel)
        self.entity_description = description

    async def async_press(self) -> None:
        d = self.entity_description
        settings = self.coordinator.ptz_settings
        try:
            await self.coordinator.client.ptz(
                self.channel or 0,
                d.command,
                preset=d.preset,
                step=int(settings.get((self.channel, "ptz_speed"), 5)),
                duration=float(settings.get((self.channel, "ptz_duration"), 0.5)),
            )
        except SofiaError as err:
            raise HomeAssistantError(f"PTZ {d.command} failed: {err}") from err
