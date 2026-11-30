"""Minimal local RPC client for Shelly LED UI components.

Power Strip Gen4 uses POWERSTRIP_UI; Plug S / Plus Plug S / Plug M / Plug US
use PLUGS_UI. Both have the same `leds` structure.

Devices protected with a password use HTTP Digest authentication
(user "admin", SHA-256), implemented here without extra dependencies.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
from typing import Any

import aiohttp

from .const import COMPONENTS

AUTH_USER = "admin"
_PARAM_RE = re.compile(r'(\w+)=(?:"([^"]*)"|([^\s,]+))')


class ShellyApiError(Exception):
    """Raised when the device cannot be reached or returns an error."""


class ShellyAuthError(ShellyApiError):
    """Raised when a password is required or wrong."""


class ShellyLedClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        component: str | None = None,
        password: str | None = None,
    ) -> None:
        self._session = session
        self._base = f"http://{host}"
        self.component = component
        self._password = password or None
        self._challenge: dict[str, str] | None = None
        self._nc = 0

    @staticmethod
    def _parse_challenge(header: str) -> dict[str, str] | None:
        if not header.lower().startswith("digest"):
            return None
        params = {m[0].lower(): m[1] or m[2] for m in _PARAM_RE.findall(header)}
        if "realm" not in params or "nonce" not in params:
            return None
        return params

    def _auth_header(self, method: str, uri: str) -> str:
        ch = self._challenge or {}
        algo = ch.get("algorithm", "SHA-256").upper()
        hasher = hashlib.md5 if algo == "MD5" else hashlib.sha256

        def digest(text: str) -> str:
            return hasher(text.encode()).hexdigest()

        self._nc += 1
        nc = f"{self._nc:08x}"
        cnonce = os.urandom(8).hex()
        ha1 = digest(f"{AUTH_USER}:{ch['realm']}:{self._password}")
        ha2 = digest(f"{method}:{uri}")
        response = digest(f"{ha1}:{ch['nonce']}:{nc}:{cnonce}:auth:{ha2}")
        return (
            f'Digest username="{AUTH_USER}", realm="{ch["realm"]}", '
            f'nonce="{ch["nonce"]}", uri="{uri}", cnonce="{cnonce}", nc={nc}, '
            f'qop=auth, response="{response}", algorithm={algo}'
        )

    async def _request(
        self, method: str, rpc: str, payload: dict[str, Any] | None = None
    ) -> Any:
        uri = f"/rpc/{rpc}"
        for attempt in (0, 1):
            headers: dict[str, str] = {}
            if self._challenge and self._password:
                headers["Authorization"] = self._auth_header(method, uri)
            try:
                async with asyncio.timeout(10):
                    async with self._session.request(
                        method, f"{self._base}{uri}", json=payload, headers=headers
                    ) as resp:
                        status = resp.status
                        www = resp.headers.get("WWW-Authenticate", "")
                        data = None if status == 401 else await resp.json(content_type=None)
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise ShellyApiError(f"{rpc}: {err}") from err
            if status != 401:
                break
            if not self._password:
                raise ShellyAuthError(f"{rpc}: password required")
            if attempt == 1:
                raise ShellyAuthError(f"{rpc}: authentication failed")
            self._challenge = self._parse_challenge(www)
            self._nc = 0
            if self._challenge is None:
                raise ShellyAuthError(f"{rpc}: unsupported authentication")
        if status != 200:
            raise ShellyApiError(f"{rpc}: HTTP {status}: {data}")
        if isinstance(data, dict) and "code" in data and "message" in data:
            raise ShellyApiError(f"{rpc}: {data['message']}")
        return data

    async def detect_component(self) -> str:
        """Find which LED component the device exposes."""
        last: ShellyApiError | None = None
        for comp in COMPONENTS:
            try:
                data = await self._request("GET", f"{comp}.GetConfig")
            except ShellyAuthError:
                raise
            except ShellyApiError as err:
                last = err
                continue
            if isinstance(data, dict) and "leds" in data:
                self.component = comp
                return comp
        raise ShellyApiError(f"No supported LED component found ({last})")

    async def get_config(self) -> dict[str, Any]:
        if self.component is None:
            await self.detect_component()
        data = await self._request("GET", f"{self.component}.GetConfig")
        if not isinstance(data, dict):
            raise ShellyApiError("Unexpected GetConfig response")
        return data

    async def set_config(self, config: dict[str, Any]) -> None:
        """Send a partial config; the device merges it with the stored one."""
        if self.component is None:
            await self.detect_component()
        await self._request("POST", f"{self.component}.SetConfig", {"config": config})

    async def get_device_info(self) -> dict[str, Any]:
        data = await self._request("GET", "Shelly.GetDeviceInfo")
        return data if isinstance(data, dict) else {}
