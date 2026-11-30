"""LED mode select."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity

from .coordinator import dig
from .entity import ShellyLedEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([ShellyLedModeSelect(entry.runtime_data, "mode")])


class ShellyLedModeSelect(ShellyLedEntity, SelectEntity):
    _attr_options = ["off", "power", "switch", "independent"]

    @property
    def current_option(self) -> str | None:
        if self.coordinator.independent:
            return "independent"
        value = dig(self.coordinator.leds, "mode")
        return value if value in ("off", "power", "switch") else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_led_mode(option)
