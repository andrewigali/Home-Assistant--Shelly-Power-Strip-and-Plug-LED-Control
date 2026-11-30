"""LED colour lights (colour while ON / OFF / relay-independent)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import LED_SWITCH_KEY
from .coordinator import dig
from .entity import ShellyLedEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    c = entry.runtime_data
    async_add_entities(
        [
            ShellyLedLight(c, "color_on", "on", False),
            ShellyLedLight(c, "color_off", "off", False),
            ShellyLedLight(c, "color_independent", "on", True),
        ]
    )


def _to_ha(v: float) -> int:
    return max(0, min(255, round(float(v) * 255 / 100)))


def _to_shelly(v: float) -> float:
    return round(max(0.0, min(100.0, float(v) * 100 / 255)), 1)


class ShellyLedLight(ShellyLedEntity, LightEntity):
    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}

    def __init__(self, coordinator, key: str, state: str, independent: bool) -> None:
        super().__init__(coordinator, key)
        self._state = state
        self._independent = independent
        self._last_rgb: list[float] | None = None

    @property
    def available(self) -> bool:
        """'Relay independent' light only counts in that mode; ON/OFF lights only outside it."""
        if not super().available:
            return False
        return self.coordinator.independent == self._independent

    def _states(self) -> list[str]:
        return ["on", "off"] if self._independent else [self._state]

    def _cfg(self) -> dict[str, Any]:
        return (
            dig(self.coordinator.leds, "colors", LED_SWITCH_KEY, self._state, default={})
            or {}
        )

    def _rgb(self) -> list[float]:
        raw = self._cfg().get("rgb")
        if isinstance(raw, list) and len(raw) == 3:
            try:
                return [float(x) for x in raw]
            except (TypeError, ValueError):
                pass
        return [0.0, 0.0, 0.0]

    def _bri(self) -> float:
        try:
            return float(self._cfg().get("brightness", 0))
        except (TypeError, ValueError):
            return 0.0

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        r, g, b = (_to_ha(x) for x in self._rgb())
        return (r, g, b)

    @property
    def brightness(self) -> int:
        return _to_ha(self._bri())

    @property
    def is_on(self) -> bool:
        return self._bri() > 0 and any(x > 0 for x in self._rgb())

    async def async_turn_on(self, **kwargs: Any) -> None:
        rgb = self._rgb()
        if ATTR_RGB_COLOR in kwargs:
            rgb = [_to_shelly(x) for x in kwargs[ATTR_RGB_COLOR]]
        elif not any(x > 0 for x in rgb):
            rgb = self._last_rgb or [100.0, 100.0, 100.0]
        bri = self._bri()
        if ATTR_BRIGHTNESS in kwargs:
            bri = _to_shelly(kwargs[ATTR_BRIGHTNESS])
        elif bri <= 0:
            bri = 50.0
        await self.coordinator.async_patch_leds(
            {
                "colors": {
                    LED_SWITCH_KEY: {
                        st: {"rgb": rgb, "brightness": bri} for st in self._states()
                    }
                }
            }
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        current = self._rgb()
        if any(x > 0 for x in current):
            self._last_rgb = current
        await self.coordinator.async_patch_leds(
            {
                "colors": {
                    LED_SWITCH_KEY: {
                        st: {"rgb": [0.0, 0.0, 0.0]} for st in self._states()
                    }
                }
            }
        )
