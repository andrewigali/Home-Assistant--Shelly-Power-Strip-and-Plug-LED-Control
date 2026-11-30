"""Night mode start / end time."""
from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity

from .coordinator import dig
from .entity import ShellyLedEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    c = entry.runtime_data
    async_add_entities(
        [ShellyNightTime(c, "night_start", 0), ShellyNightTime(c, "night_end", 1)]
    )


class ShellyNightTime(ShellyLedEntity, TimeEntity):
    def __init__(self, coordinator, key: str, index: int) -> None:
        super().__init__(coordinator, key)
        self._index = index

    @property
    def native_value(self) -> time | None:
        pair = dig(self.coordinator.leds, "night_mode", "active_between")
        try:
            hh, mm = str(pair[self._index]).split(":")[:2]
            return time(int(hh), int(mm))
        except (TypeError, IndexError, ValueError):
            return None

    async def async_set_value(self, value: time) -> None:
        await self.coordinator.async_set_night_mode(
            active_index=self._index, active_value=f"{value:%H:%M}"
        )
