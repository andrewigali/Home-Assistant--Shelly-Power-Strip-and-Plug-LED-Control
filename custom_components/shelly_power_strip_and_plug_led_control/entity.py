"""Base entity."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ShellyLedCoordinator


class ShellyLedEntity(CoordinatorEntity[ShellyLedCoordinator]):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ShellyLedCoordinator,
        key: str,
        *,
        translation_key: str | None = None,
        placeholders: dict[str, str] | None = None,
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        uid = entry.unique_id or entry.entry_id
        info = coordinator.device_info_data
        self._attr_translation_key = translation_key or key
        if placeholders:
            self._attr_translation_placeholders = placeholders
        self._attr_unique_id = f"{uid}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)},
            name=entry.title,
            manufacturer="Shelly",
            model=info.get("model") or info.get("app"),
            sw_version=info.get("ver"),
        )
