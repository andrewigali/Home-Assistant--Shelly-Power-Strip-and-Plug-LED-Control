"""Config flow."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import ShellyApiError, ShellyAuthError, ShellyLedClient
from .const import CONF_COMPONENT, DOMAIN


class ShellyLedConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        user_input = user_input or {}
        if user_input:
            host = user_input[CONF_HOST].strip()
            password = (user_input.get(CONF_PASSWORD) or "").strip() or None
            await self.async_set_unique_id(host.lower())
            self._abort_if_unique_id_configured()
            client = ShellyLedClient(
                async_get_clientsession(self.hass), host, password=password
            )
            try:
                await client.detect_component()
            except ShellyAuthError:
                errors["base"] = "invalid_auth"
            except ShellyApiError:
                errors["base"] = "cannot_connect"
            else:
                try:
                    info = await client.get_device_info()
                except ShellyApiError:
                    info = {}
                title = (
                    user_input.get(CONF_NAME)
                    or info.get("name")
                    or info.get("id")
                    or f"Shelly ({host})"
                )
                data = {CONF_HOST: host, CONF_COMPONENT: client.component}
                if password:
                    data[CONF_PASSWORD] = password
                return self.async_create_entry(title=title, data=data)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_HOST, default=user_input.get(CONF_HOST, vol.UNDEFINED)
                ): vol.All(str, vol.Strip, vol.Length(min=1)),
                vol.Optional(CONF_PASSWORD): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Optional(CONF_NAME): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
