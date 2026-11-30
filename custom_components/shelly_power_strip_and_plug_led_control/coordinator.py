"""Data coordinator for Shelly LED Control."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ShellyApiError, ShellyLedClient
from .const import DOMAIN, LED_SWITCH_KEY, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


def dig(data: Any, *path: str, default: Any = None) -> Any:
    """Safely read a nested value; missing fields never raise."""
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return default
        data = data[key]
    return default if data is None else data


def deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


class ShellyLedCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls GetConfig, serialises writes and shows written values at once."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: ShellyLedClient
    ) -> None:
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=SCAN_INTERVAL
        )
        self.client = client
        self.device_info_data: dict[str, Any] = {}
        self._lock = asyncio.Lock()
        self._verify_cancel: CALLBACK_TYPE | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.get_config()
        except ShellyApiError as err:
            raise UpdateFailed(str(err)) from err

    async def async_shutdown(self) -> None:
        if self._verify_cancel:
            self._verify_cancel()
            self._verify_cancel = None
        await super().async_shutdown()

    @property
    def leds(self) -> dict[str, Any]:
        return dig(self.data, "leds", default={}) or {}

    @property
    def independent(self) -> bool:
        """True while the virtual 'Relé független' mode is selected."""
        return bool(self.config_entry.options.get("independent")) and (
            dig(self.leds, "mode") == "switch"
        )

    def _set_independent_flag(self, value: bool) -> None:
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            options={**self.config_entry.options, "independent": value},
        )

    def _independent_start_color(self, socket_key: str) -> dict[str, Any]:
        """Pick the colour to start 'Relé független' from (existing ON colour first)."""
        colors = dig(self.leds, "colors", socket_key, default={})
        for state in ("on", "off"):
            cfg = colors.get(state) or {}
            rgb = cfg.get("rgb")
            if isinstance(rgb, list) and len(rgb) == 3 and any(float(x) > 0 for x in rgb):
                bri = float(cfg.get("brightness", 0)) or 50.0
                return {"rgb": [float(x) for x in rgb], "brightness": bri}
        return {"rgb": [100.0, 100.0, 100.0], "brightness": 50.0}

    async def async_set_led_mode(self, option: str) -> None:
        """Set the LED mode; 'independent' = switch mode with identical ON/OFF colour."""
        async with self._lock:
            previous = bool(self.config_entry.options.get("independent"))
            if option == "independent":
                color = self._independent_start_color(LED_SWITCH_KEY)
                patch = {
                    "mode": "switch",
                    "colors": {LED_SWITCH_KEY: {"on": dict(color), "off": dict(color)}},
                }
            else:
                patch = {"mode": option}
            self._set_independent_flag(option == "independent")
            try:
                await self._write(patch)
            except HomeAssistantError:
                self._set_independent_flag(previous)
                raise

    async def _verify(self, _now: Any) -> None:
        self._verify_cancel = None
        await self.async_refresh()

    async def _write(self, patch: dict[str, Any]) -> None:
        """Send `patch`, show it immediately, confirm from the device shortly after.

        The device may report the old value for a moment after SetConfig, so the
        state is not taken from an immediate re-read.
        """
        try:
            await self.client.set_config({"leds": patch})
        except ShellyApiError as err:
            raise HomeAssistantError(f"Shelly write failed: {err}") from err
        self.async_set_updated_data(deep_merge(self.data or {}, {"leds": patch}))
        if self._verify_cancel:
            self._verify_cancel()
        self._verify_cancel = async_call_later(self.hass, 3, self._verify)

    async def async_patch_leds(self, patch: dict[str, Any]) -> None:
        async with self._lock:
            await self._write(patch)

    async def async_set_night_mode(
        self,
        *,
        enable: bool | None = None,
        brightness: float | None = None,
        active_index: int | None = None,
        active_value: str | None = None,
    ) -> None:
        """Write the complete night_mode object (fresh values + the one change)."""
        async with self._lock:
            try:
                fresh = await self.client.get_config()
            except ShellyApiError as err:
                raise HomeAssistantError(f"Shelly read failed: {err}") from err
            nm = dig(fresh, "leds", "night_mode", default={})
            pair = [str(x) for x in (nm.get("active_between") or [])][:2]
            pair += ["00:00"] * (2 - len(pair))
            night: dict[str, Any] = {
                "enable": bool(nm.get("enable", False)),
                "brightness": float(nm.get("brightness", 1)),
                "active_between": pair,
            }
            if enable is not None:
                night["enable"] = enable
            if brightness is not None:
                night["brightness"] = float(brightness)
            if active_index is not None and active_value is not None:
                pair[active_index] = active_value
            await self._write({"night_mode": night})
