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
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_RTSP_ENABLED,
    CONF_RTSP_PORT,
    CONF_RTSP_STREAM,
    CONF_RTSP_URL_TEMPLATE,
    DEFAULT_RTSP_PORT,
    DEFAULT_RTSP_TEMPLATE,
    SERVICE_PTZ,
    STREAM_EXTRA,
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
    async_add_entities(
        SofiaCamera(coordinator, ch) for ch in range(coordinator.channel_count)
    )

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
    """One DVR channel."""

    _attr_name = None

    def __init__(self, coordinator: SofiaCoordinator, channel: int) -> None:
        SofiaEntity.__init__(self, coordinator, "camera", channel)
        Camera.__init__(self)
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
            stream=1 if opts.get(CONF_RTSP_STREAM) == STREAM_EXTRA else 0,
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
