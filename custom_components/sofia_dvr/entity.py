"""Base entity for Sofia DVR."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SofiaCoordinator


class SofiaEntity(CoordinatorEntity[SofiaCoordinator]):
    """Entity bound to the DVR itself or to one of its channels."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SofiaCoordinator, key: str, channel: int | None = None) -> None:
        super().__init__(coordinator)
        self.channel = channel
        serial = coordinator.serial
        info = coordinator.data.system_info if coordinator.data else {}
        main_device = DeviceInfo(
            identifiers={(DOMAIN, serial)},
            manufacturer="XiongMai (Sofia)",
            model=info.get("HardWare") or coordinator.client.device_type or "DVR/NVR/IPC",
            sw_version=info.get("SoftWareVersion"),
            hw_version=info.get("HardWareVersion"),
            serial_number=serial,
            name=coordinator.config_entry.title,
            configuration_url=f"http://{coordinator.client.host}",
        )
        if channel is None:
            self._attr_unique_id = f"{serial}_{key}"
            self._attr_device_info = main_device
        else:
            self._attr_unique_id = f"{serial}_{channel}_{key}"
            if coordinator.channel_count > 1:
                self._attr_device_info = DeviceInfo(
                    identifiers={(DOMAIN, f"{serial}_ch{channel}")},
                    manufacturer="XiongMai (Sofia)",
                    model=f"Kanał {channel + 1}",
                    name=coordinator.channel_title(channel),
                    # Linked to the recorder in __init__.py (via_device_id); the
                    # via_device key is rejected by Home Assistant 2026.12+.
                )
            else:
                self._attr_device_info = main_device

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.client.connected
