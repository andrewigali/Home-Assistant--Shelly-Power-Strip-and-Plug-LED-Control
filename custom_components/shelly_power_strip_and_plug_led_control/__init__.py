"""Shelly Power Strip LED Control."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ShellyApiError, ShellyLedClient
from .const import CONF_COMPONENT
from .coordinator import ShellyLedCoordinator

PLATFORMS = [
    Platform.LIGHT,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.TIME,
    Platform.SELECT,
]

type ShellyLedConfigEntry = ConfigEntry[ShellyLedCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: ShellyLedConfigEntry) -> bool:
    client = ShellyLedClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data.get(CONF_COMPONENT),
        entry.data.get(CONF_PASSWORD),
    )
    coordinator = ShellyLedCoordinator(hass, entry, client)
    try:
        coordinator.device_info_data = await client.get_device_info()
    except ShellyApiError:
        coordinator.device_info_data = {}
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ShellyLedConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

