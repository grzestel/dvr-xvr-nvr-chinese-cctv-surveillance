"""Camera entities (one per channel): OPSNAP snapshots + RTSP stream."""

from __future__ import annotations

import logging
from urllib.parse import quote

import voluptuous as vol

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.components.ffmpeg import async_get_image
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_platform, entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_RTSP_ENABLED,
    CONF_RTSP_PORT,
    CONF_RTSP_URL_TEMPLATE,
    DEFAULT_RTSP_PORT,
    DEFAULT_RTSP_TEMPLATE,
    SERVICE_PTZ,
    camera_streams,
)
from .coordinator import SofiaConfigEntry, SofiaCoordinator
from .entity import SofiaEntity
from .sofia import PTZ_DIRECTION_COMMANDS, PTZ_PRESET_COMMANDS, SofiaError

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SofiaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    main, sub = camera_streams(entry.options)

    # Remove camera entities of a stream that was switched off in the options.
    registry = er.async_get(hass)
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.domain != "camera":
            continue
        is_sub = reg_entry.unique_id.endswith("_camera_sub")
        if (is_sub and not sub) or (not is_sub and not main):
            registry.async_remove(reg_entry.entity_id)

    entities: list[SofiaCamera] = []
    for ch in range(coordinator.channel_count):
        if main:
            entities.append(SofiaCamera(coordinator, ch, sub_stream=False))
        if sub:
            entities.append(SofiaCamera(coordinator, ch, sub_stream=True))
    async_add_entities(entities)

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_PTZ,
        {
            vol.Required("command"): vol.In(PTZ_DIRECTION_COMMANDS + PTZ_PRESET_COMMANDS),
            vol.Optional("preset", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
            vol.Optional("step", default=5): vol.All(vol.Coerce(int), vol.Range(min=1, max=8)),
            vol.Optional("duration", default=0.5): vol.All(
                vol.Coerce(float), vol.Range(min=0.1, max=10)
            ),
        },
        "async_ptz",
    )


class SofiaCamera(SofiaEntity, Camera):
    """One DVR channel, main stream (named after the channel) or sub stream."""

    def __init__(
        self, coordinator: SofiaCoordinator, channel: int, sub_stream: bool = False
    ) -> None:
        # Main stream keeps the original unique id, so existing camera entities stay.
        SofiaEntity.__init__(self, coordinator, "camera_sub" if sub_stream else "camera", channel)
        Camera.__init__(self)
        self._sub_stream = sub_stream
        if sub_stream:
            self._attr_translation_key = "sub_stream"  # translated name: "Sub"
        else:
            self._attr_name = None  # just the channel (device) name
        opts = coordinator.config_entry.options
        self._rtsp_enabled: bool = opts.get(CONF_RTSP_ENABLED, True)
        if self._rtsp_enabled:
            self._attr_supported_features = CameraEntityFeature.STREAM
        self._snap_supported = True

    def _rtsp_url(self) -> str:
        entry = self.coordinator.config_entry
        opts = entry.options
        template = opts.get(CONF_RTSP_URL_TEMPLATE, DEFAULT_RTSP_TEMPLATE)
        return template.format(
            host=self.coordinator.client.host,
            port=opts.get(CONF_RTSP_PORT, DEFAULT_RTSP_PORT),
            username=quote(entry.data[CONF_USERNAME], safe=""),
            password=quote(entry.data.get(CONF_PASSWORD, ""), safe=""),
            channel=(self.channel or 0) + 1,
            channel0=self.channel or 0,
            stream=1 if self._sub_stream else 0,
        )

    async def stream_source(self) -> str | None:
        return self._rtsp_url() if self._rtsp_enabled else None

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        if self._snap_supported and self.coordinator.client.connected:
            try:
                image = await self.coordinator.client.snapshot(self.channel or 0)
            except SofiaError as err:
                _LOGGER.debug("Snapshot error on channel %s: %s", self.channel, err)
                image = None
            if image:
                return image
            # Firmware without OPSNAP: don't ask again, fall back to RTSP frame grab.
            self._snap_supported = False
            _LOGGER.info(
                "%s: OPSNAP not supported, using frames from RTSP stream", self.entity_id
            )
        if self._rtsp_enabled:
            return await async_get_image(
                self.hass, self._rtsp_url(), width=width, height=height
            )
        return None

    async def async_ptz(self, command: str, preset: int, step: int, duration: float) -> None:
        try:
            await self.coordinator.client.ptz(
                self.channel or 0, command, preset=preset, step=step, duration=duration
            )
        except SofiaError as err:
            raise HomeAssistantError(f"PTZ {command} failed: {err}") from err
