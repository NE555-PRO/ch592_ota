"""Config flow for the CH592 OTA integration.

Supports bluetooth auto-discovery (the device broadcasts as
"CH592 TempHum") and a dropdown of already-seen devices, so the MAC
no longer has to be typed by hand.
"""

from __future__ import annotations

import re

import voluptuous as vol

from homeassistant import config_entries
try:
    # HA >= 2025.12 removed nothing; 2025.11 has this but not async_discovered_devices
    from homeassistant.components.bluetooth import async_discovered_service_info
except ImportError:  # very old HA core: no discovery dropdown, manual MAC only
    async_discovered_service_info = None
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import callback

from .const import (
    CONF_AUTO_INSTALL,
    CONF_FIRMWARE,
    CONF_MANIFEST,
    DEFAULT_AUTO_INSTALL,
    DEFAULT_DEVICE_NAME,
    DEFAULT_FIRMWARE,
    DOMAIN,
)

MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")
DEVICE_NAME_PREFIX = "CH592"


def _candidate_devices(hass) -> dict[str, str]:
    """Map "name (address)" -> address for every seen CH592 advertisement."""
    found: dict[str, str] = {}
    if async_discovered_service_info is None:
        return found
    try:
        infos = async_discovered_service_info(hass)
    except Exception:  # noqa: BLE001 - bluetooth adapters may be missing
        return found
    for si in infos:
        name = si.name or si.local_name or ""
        addr = si.address.upper()
        # vol.In dict: key = submitted value, value = display label
        if name.startswith(DEVICE_NAME_PREFIX):
            found[addr] = f"{name} ({addr})"
        elif any(k.lower().startswith("0000fcd2") for k in (si.service_data or {})):
            # ESPHome proxies drop the scan response, so BTHome devices may
            # surface nameless; offer them keyed by address.
            found[addr] = f"BTHome ({addr})"
    return found


class Ch592OtaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the initial configuration."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered_address: str | None = None
        self._discovered_name: str = DEFAULT_DEVICE_NAME

    def _create_entry(self, address: str, name: str, firmware: str):
        return self.async_create_entry(
            title=name,
            data={CONF_ADDRESS: address},
            options={CONF_FIRMWARE: firmware},
        )

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}
        candidates = _candidate_devices(self.hass)

        if user_input is not None:
            address = str(user_input[CONF_ADDRESS]).strip().upper()
            name = user_input.get(CONF_NAME, "").strip() or DEFAULT_DEVICE_NAME
            firmware = user_input.get(CONF_FIRMWARE, "").strip() or DEFAULT_FIRMWARE
            if not MAC_RE.match(address):
                errors["base"] = "invalid_address"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self._create_entry(address, name, firmware)

        schema: dict[vol.Marker, type] = {}
        if candidates:
            schema[vol.Required(CONF_ADDRESS)] = vol.In(candidates)
        else:
            schema[vol.Required(CONF_ADDRESS)] = str
        schema[vol.Optional(CONF_NAME, default=DEFAULT_DEVICE_NAME)] = str
        schema[vol.Optional(CONF_FIRMWARE, default=DEFAULT_FIRMWARE)] = str

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders={"devices": "\n".join(candidates) or "-"},
        )

    async def async_step_bluetooth(self, discovery_info):
        """HA saw a CH592 TempHum advertisement: offer one-click setup."""
        address = discovery_info.address.upper()
        await self.async_set_unique_id(address)
        self._abort_if_unique_id_configured()
        self._discovered_address = address
        self._discovered_name = discovery_info.name or DEFAULT_DEVICE_NAME
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            assert self._discovered_address
            return self._create_entry(
                self._discovered_address, self._discovered_name, DEFAULT_FIRMWARE
            )
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={
                "name": self._discovered_name,
                "address": self._discovered_address or "",
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Ch592OtaOptionsFlow()


class Ch592OtaOptionsFlow(config_entries.OptionsFlow):
    """Allow the firmware path to be changed later."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_FIRMWARE,
                        default=self.config_entry.options.get(
                            CONF_FIRMWARE, DEFAULT_FIRMWARE
                        ),
                    ): str,
                    vol.Optional(
                        CONF_MANIFEST,
                        default=self.config_entry.options.get(CONF_MANIFEST, ""),
                    ): str,
                    vol.Optional(
                        CONF_AUTO_INSTALL,
                        default=self.config_entry.options.get(
                            CONF_AUTO_INSTALL, DEFAULT_AUTO_INSTALL
                        ),
                    ): bool,
                }
            ),
        )
