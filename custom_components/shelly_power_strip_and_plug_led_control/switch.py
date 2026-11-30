"""Night mode switch."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity

from .coordinator import dig
from .entity import ShellyLedEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([ShellyNightModeSwitch(entry.runtime_data, "night_mode")])


class ShellyNightModeSwitch(ShellyLedEntity, SwitchEntity):
    @property
    def is_on(self) -> bool | None:
        value = dig(self.coordinator.leds, "night_mode", "enable")
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_night_mode(enable=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_night_mode(enable=False)
