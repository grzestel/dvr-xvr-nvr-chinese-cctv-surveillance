"""Sofia DVR/NVR/IPC (XiongMai, XMEye) integration based on the sofiactl protocol."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN

from .coordinator import SofiaConfigEntry, SofiaCoordinator

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: SofiaConfigEntry) -> bool:
    """Set up Sofia device from a config entry."""
    coordinator = SofiaCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # Register the main device first so channel devices can reference it (via_device).
    info = coordinator.data.system_info
    main_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, coordinator.serial)},
        manufacturer="XiongMai (Sofia)",
        model=info.get("HardWare") or "DVR/NVR/IPC",
        sw_version=info.get("SoftWareVersion"),
        serial_number=coordinator.serial,
        name=entry.title,
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _link_channel_devices(hass, entry, main_device.id)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


def _link_channel_devices(
    hass: HomeAssistant, entry: SofiaConfigEntry, main_id: str
) -> None:
    """Show channel devices as connected via the recorder."""
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if device.id != main_id and device.via_device_id != main_id:
            registry.async_update_device(device.id, via_device_id=main_id)


async def _async_reload(hass: HomeAssistant, entry: SofiaConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SofiaConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded
