"""Brightness numbers."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE

from .coordinator import dig
from .entity import ShellyLedEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    c = entry.runtime_data
    async_add_entities(
        [
            ShellyLedNumber(c, "night_brightness", ("night_mode", "brightness")),
            ShellyLedNumber(c, "power_brightness", ("colors", "power", "brightness")),
        ]
    )


class ShellyLedNumber(ShellyLedEntity, NumberEntity):
    _attr_native_min_value = 1
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, key, path) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._path = path

    @property
    def native_value(self) -> float | None:
        value = dig(self.coordinator.leds, *self._path)
        try:
            return None if value is None else float(value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        value = float(round(value))
        if self._key == "night_brightness":
            await self.coordinator.async_set_night_mode(brightness=value)
        else:
            await self.coordinator.async_patch_leds(
                {"colors": {"power": {"brightness": value}}}
            )
