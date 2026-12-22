"""Config flow for Sofia DVR."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_ALARM_PUSH,
    CONF_HASH_TYPE,
    CONF_HUMAN_ENABLED,
    CONF_MOTION_ENABLED,
    CONF_POLL_INTERVAL,
    CONF_RECORDING_ENABLED,
    CONF_VIDEO_LOSS_ENABLED,
    DEFAULT_POLL_INTERVAL,
    CONF_RTSP_ENABLED,
    CONF_RTSP_PORT,
    CONF_CAMERA_MAIN,
    CONF_ENCODING_ENABLED,
    CONF_CAMERA_SUB,
    CONF_RTSP_URL_TEMPLATE,
    DEFAULT_PORT,
    DEFAULT_RTSP_PORT,
    DEFAULT_RTSP_TEMPLATE,
    DEFAULT_USERNAME,
    DOMAIN,
    HASH_MD5,
    HASH_PLAIN,
    camera_streams,
)
from .sofia import SofiaAuthError, SofiaClient, SofiaError

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
HASH_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[HASH_MD5, HASH_PLAIN],
        translation_key="hash_type",
        mode=SelectSelectorMode.DROPDOWN,
    )
)


def _user_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
            vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): vol.Coerce(int),
            vol.Required(CONF_USERNAME, default=defaults.get(CONF_USERNAME, DEFAULT_USERNAME)): str,
            vol.Optional(CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, "")): PASSWORD_SELECTOR,
            vol.Required(CONF_HASH_TYPE, default=defaults.get(CONF_HASH_TYPE, HASH_MD5)): HASH_SELECTOR,
        }
    )


async def _validate(data: Mapping[str, Any]) -> dict[str, Any]:
    """Log in and read system info. Returns SystemInfo."""
    client = SofiaClient(
        host=data[CONF_HOST],
        port=data[CONF_PORT],
        username=data[CONF_USERNAME],
        password=data.get(CONF_PASSWORD, ""),
        hash_type=data.get(CONF_HASH_TYPE, HASH_MD5),
    )
    try:
        await client.connect()
        info = await client.get_system_info()
        info["_channels"] = client.channel_count
        return info
    finally:
        await client.close()


class SofiaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Sofia DVR."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                info = await _validate(user_input)
            except SofiaAuthError:
                errors["base"] = "invalid_auth"
            except SofiaError as err:
                _LOGGER.debug("Cannot connect: %s", err)
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error")
                errors["base"] = "unknown"
            else:
                serial = str(info.get("SerialNo") or user_input[CONF_HOST])
                await self.async_set_unique_id(serial)
                self._abort_if_unique_id_configured(updates={CONF_HOST: user_input[CONF_HOST]})
                model = info.get("HardWare") or "Sofia DVR"
                return self.async_create_entry(
                    title=f"{model} ({user_input[CONF_HOST]})", data=user_input
                )
        return self.async_show_form(
            step_id="user", data_schema=_user_schema(user_input or {}), errors=errors
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            data = {**entry.data, **user_input}
            try:
                await _validate(data)
            except SofiaAuthError:
                errors["base"] = "invalid_auth"
            except SofiaError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): str,
                    vol.Optional(CONF_PASSWORD, default=""): PASSWORD_SELECTOR,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            try:
                info = await _validate(user_input)
            except SofiaAuthError:
                errors["base"] = "invalid_auth"
            except SofiaError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(str(info.get("SerialNo") or user_input[CONF_HOST]))
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_user_schema(user_input or entry.data),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> SofiaOptionsFlow:
        return SofiaOptionsFlow()


class SofiaOptionsFlow(OptionsFlow):
    """Sensor and RTSP stream options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_POLL_INTERVAL] = int(user_input[CONF_POLL_INTERVAL])
            if not user_input.get(CONF_CAMERA_MAIN) and not user_input.get(CONF_CAMERA_SUB):
                errors["base"] = "no_camera_stream"
            else:
                return self.async_create_entry(data={**self.config_entry.options, **user_input})
        opts = {**self.config_entry.options, **(user_input or {})}
        main, sub = camera_streams(self.config_entry.options)
        if user_input:
            main, sub = user_input.get(CONF_CAMERA_MAIN, main), user_input.get(CONF_CAMERA_SUB, sub)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_MOTION_ENABLED, default=opts.get(CONF_MOTION_ENABLED, True)
                    ): bool,
                    vol.Required(CONF_ALARM_PUSH, default=opts.get(CONF_ALARM_PUSH, True)): bool,
                    vol.Required(
                        CONF_POLL_INTERVAL,
                        default=opts.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=0, max=60, step=1, unit_of_measurement="s",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_HUMAN_ENABLED, default=opts.get(CONF_HUMAN_ENABLED, False)
                    ): bool,
                    vol.Required(
                        CONF_VIDEO_LOSS_ENABLED, default=opts.get(CONF_VIDEO_LOSS_ENABLED, False)
                    ): bool,
                    vol.Required(
                        CONF_RECORDING_ENABLED, default=opts.get(CONF_RECORDING_ENABLED, False)
                    ): bool,
                    vol.Required(
                        CONF_ENCODING_ENABLED, default=opts.get(CONF_ENCODING_ENABLED, True)
                    ): bool,
                    vol.Required(CONF_RTSP_ENABLED, default=opts.get(CONF_RTSP_ENABLED, True)): bool,
                    vol.Required(
                        CONF_RTSP_PORT, default=opts.get(CONF_RTSP_PORT, DEFAULT_RTSP_PORT)
                    ): vol.Coerce(int),
                    vol.Required(CONF_CAMERA_MAIN, default=main): bool,
                    vol.Required(CONF_CAMERA_SUB, default=sub): bool,
                    vol.Required(
                        CONF_RTSP_URL_TEMPLATE,
                        default=opts.get(CONF_RTSP_URL_TEMPLATE, DEFAULT_RTSP_TEMPLATE),
                    ): str,
                }
            ),
            errors=errors,
        )
