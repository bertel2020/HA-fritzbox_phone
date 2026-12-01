"""Config flow for the FRITZ!Box phone integration."""
from __future__ import annotations

from collections.abc import Mapping
import ipaddress
import logging
from typing import Any
from urllib.parse import urlparse

from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
    FritzSecurityError,
)
import aiohttp
import requests
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.ssdp import (
    ATTR_UPNP_FRIENDLY_NAME,
    ATTR_UPNP_MODEL_NAME,
    ATTR_UPNP_SERIAL,
    SsdpServiceInfo,
)

from .api import FritzBoxPhoneClient
from .const import (
    CONF_CALL_HISTORY_DAYS,
    CONF_CALL_LIST_DAYS,
    CONF_CALL_LIST_MAX,
    CONF_CALLMONITOR_PORT,
    CONF_ENABLE_CALLMONITOR,
    CONF_HIDDEN_PHONES,
    CONF_PHONEBLOCK_ENABLED,
    CONF_PHONEBLOCK_PASSWORD,
    CONF_PHONEBLOCK_THRESHOLD,
    CONF_PHONEBLOCK_USERNAME,
    CONF_PREFIXES,
    CONF_PER_NUMBER_SENSORS,
    CONF_PRIVACY_MODE,
    CONF_REVERSE_LOOKUP_ENABLED,
    CONF_SCAN_INTERVAL,
    CONF_USE_TLS,
    DEFAULT_CALL_HISTORY_DAYS,
    DEFAULT_CALL_LIST_DAYS,
    DEFAULT_CALL_LIST_MAX,
    DEFAULT_CALLMONITOR_PORT,
    DEFAULT_ENABLE_CALLMONITOR,
    DEFAULT_PHONEBLOCK_ENABLED,
    DEFAULT_PHONEBLOCK_THRESHOLD,
    DEFAULT_PER_NUMBER_SENSORS,
    DEFAULT_PRIVACY_MODE,
    DEFAULT_REVERSE_LOOKUP_ENABLED,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_CALL_HISTORY_DAYS,
)

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default="fritz.box"): str,
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): _PASSWORD_SELECTOR,
        vol.Optional(CONF_USE_TLS, default=False): bool,
        vol.Optional(CONF_PORT): int,
    }
)


# Like the user step, but the password may stay empty (= keep the stored one).
STEP_RECONFIGURE_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default="fritz.box"): str,
        vol.Required(CONF_USERNAME): str,
        vol.Optional(CONF_PASSWORD): _PASSWORD_SELECTOR,
        vol.Optional(CONF_USE_TLS, default=False): bool,
        vol.Optional(CONF_PORT): int,
    }
)


async def _validate_input(hass: HomeAssistant, data: Mapping[str, Any]) -> dict[str, Any]:
    """Try to connect and authenticate against the FRITZ!Box. Blocking calls
    are run in an executor. Raises on failure."""
    client = FritzBoxPhoneClient(
        host=data[CONF_HOST],
        port=data.get(CONF_PORT),
        username=data[CONF_USERNAME],
        password=data[CONF_PASSWORD],
        use_tls=data.get(CONF_USE_TLS, False),
    )
    await hass.async_add_executor_job(client.connect)
    return {"title": f"FRITZ!Box ({data[CONF_HOST]})", "serial": client.serial_number}


async def _try_validate(
    hass: HomeAssistant, data: Mapping[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    """_validate_input, with the failure mapped to a form error key."""
    try:
        return await _validate_input(hass, data), None
    except (FritzAuthorizationError, FritzSecurityError):
        return None, "invalid_auth"
    except (FritzConnectionException, requests.RequestException, OSError):
        return None, "cannot_connect"
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Unerwarteter Fehler beim Verbindungstest")
        return None, "unknown"


def _is_usable_ipv4(host: str) -> bool:
    """A plain, routable IPv4 address (no hostnames, no IPv6/link-local)."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.version == 4 and not address.is_link_local


# FRITZ!OS devices without a telephone part (repeaters, Powerline, DVB-C)
# announce themselves exactly like a FRITZ!Box.
_NO_TELEPHONY_NAMES = ("repeater", "powerline", "dvb")
_TELEPHONY_SERVICES = ("X_AVM-DE_OnTel", "X_AVM-DE_TAM", "X_VoIP")


async def _has_telephony(hass: HomeAssistant, info: SsdpServiceInfo) -> bool:
    """Whether the announcing device has a telephone part.

    The model gives a first answer; otherwise the public TR-064
    description (no login needed) lists the services. If it cannot be read,
    the device is offered - a wrong offer costs a click, a wrong rejection
    hides a real box.
    """
    names = " ".join(
        str(info.upnp.get(key) or "")
        for key in (ATTR_UPNP_FRIENDLY_NAME, ATTR_UPNP_MODEL_NAME)
    ).lower()
    if any(word in names for word in _NO_TELEPHONY_NAMES):
        return False
    if not info.ssdp_location:
        return True
    try:
        async with async_get_clientsession(hass).get(
            info.ssdp_location, timeout=aiohttp.ClientTimeout(total=5)
        ) as response:
            if response.status != 200:
                return True
            text = (await response.content.read(1_000_000)).decode("utf-8", errors="replace")
    except (aiohttp.ClientError, TimeoutError, OSError):
        return True
    return any(service in text for service in _TELEPHONY_SERVICES)


def _serial_key(value: str | None) -> str:
    """A serial number compared without separators or case ("3C:A6.." == "3ca6..")."""
    return "".join(ch for ch in (value or "") if ch.isalnum()).lower()


def _is_other_box(entry: config_entries.ConfigEntry, serial: str | None) -> bool:
    """True when the box answering has a different serial than the entry's box.

    A box whose serial could not be read (user without the DeviceInfo right)
    was stored under its host name; that is no serial to compare against.
    """
    if not entry.unique_id or not serial:
        return False
    if entry.unique_id == entry.data.get(CONF_HOST):
        return False
    return _serial_key(serial) != _serial_key(entry.unique_id)


class FritzBoxPhoneConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for FRITZ!Box phone."""

    VERSION = 1

    _discovered_host: str | None = None
    # A password typed in a reconfigure that failed validation: the form comes
    # back with an empty field, and the next submit must not fall back to the
    # old stored password.
    _typed_password: str | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            info, error = await _try_validate(self.hass, user_input)
            if error:
                errors["base"] = error
            else:
                unique_id = info["serial"] or user_input[CONF_HOST]
                await self.async_set_unique_id(str(unique_id))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_ssdp(self, discovery_info: SsdpServiceInfo) -> ConfigFlowResult:
        """A FRITZ!Box announced itself on the network."""
        host = urlparse(discovery_info.ssdp_location or "").hostname
        if not host or not _is_usable_ipv4(host):
            # IPv6 / link-local announcements would make unusable URLs.
            return self.async_abort(reason="no_host")

        serial = discovery_info.upnp.get(ATTR_UPNP_SERIAL)
        for entry in self._async_current_entries():
            same_serial = serial and _serial_key(entry.unique_id) == _serial_key(serial)
            if same_serial or entry.data.get(CONF_HOST) == host:
                # Known box; follow it if its IP changed. A configured
                # hostname (e.g. fritz.box) is the user's choice: keep it.
                if (
                    same_serial
                    and _is_usable_ipv4(entry.data.get(CONF_HOST, ""))
                    and entry.data.get(CONF_HOST) != host
                ):
                    self.hass.config_entries.async_update_entry(
                        entry, data={**entry.data, CONF_HOST: host}
                    )
                return self.async_abort(reason="already_configured")

        if not await _has_telephony(self.hass, discovery_info):
            return self.async_abort(reason="no_telephony")
        if serial:
            await self.async_set_unique_id(_serial_key(serial))
            self._abort_if_unique_id_configured()
        self._discovered_host = host
        name = discovery_info.upnp.get(ATTR_UPNP_FRIENDLY_NAME) or f"FRITZ!Box ({host})"
        self.context["title_placeholders"] = {"name": name}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the credentials of a discovered box."""
        errors: dict[str, str] = {}
        host = self._discovered_host
        if user_input is not None and host:
            data = {CONF_HOST: host, CONF_USE_TLS: False, **user_input}
            info, error = await _try_validate(self.hass, data)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(str(info["serial"] or host))
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(title=info["title"], data=data)

        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME): str,
                    vol.Required(CONF_PASSWORD): _PASSWORD_SELECTOR,
                }
            ),
            description_placeholders={"host": host or ""},
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials after the box rejected the stored ones."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, **user_input}
            info, error = await _try_validate(self.hass, data)
            if error:
                errors["base"] = error
            elif _is_other_box(entry, info["serial"]):
                return self.async_abort(reason="wrong_device")
            else:
                return self._update_and_abort(entry, data)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): str,
                    vol.Required(CONF_PASSWORD): _PASSWORD_SELECTOR,
                }
            ),
            description_placeholders={"host": entry.data[CONF_HOST]},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change host, port, TLS or credentials of an existing entry."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            # The stored password is never sent back to the browser, so an
            # empty field means "keep the current one".
            user_input = {
                key: value
                for key, value in user_input.items()
                if key != CONF_PASSWORD or value
            }
            if CONF_PASSWORD in user_input:
                self._typed_password = user_input[CONF_PASSWORD]
            elif self._typed_password:
                user_input[CONF_PASSWORD] = self._typed_password
            data = {**entry.data, **user_input}
            if not user_input.get(CONF_PORT):
                data.pop(CONF_PORT, None)
            info, error = await _try_validate(self.hass, data)
            if error:
                errors["base"] = error
            elif _is_other_box(entry, info["serial"]):
                return self.async_abort(reason="wrong_device")
            else:
                return self._update_and_abort(entry, data)

        suggested = {
            key: value
            for key, value in (user_input or entry.data).items()
            if key != CONF_PASSWORD
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(STEP_RECONFIGURE_DATA_SCHEMA, suggested),
            errors=errors,
        )

    def _update_and_abort(
        self, entry: config_entries.ConfigEntry, data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Store new data. The entry's update listener reloads it on a change.

        Reloading here as well would reload twice, so the flow only
        schedules a reload itself when nothing changed (a reauth with the
        same credentials still has to retry the setup).
        """
        if entry.data != data:
            return self.async_update_and_abort(entry, data=data)
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(
            reason="reconfigure_successful"
            if self.source == config_entries.SOURCE_RECONFIGURE
            else "reauth_successful"
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return FritzBoxPhoneOptionsFlow()


class FritzBoxPhoneOptionsFlow(config_entries.OptionsFlow):
    """Options for polling interval, call list scope and PhoneBlock spam-check."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        options = self.config_entry.options

        if user_input is not None:
            # The stored PhoneBlock password is never sent back to the
            # browser (so the field is empty on every visit); leaving it
            # empty therefore means "keep the current one".
            user_input = dict(user_input)
            if not user_input.get(CONF_PHONEBLOCK_PASSWORD):
                user_input[CONF_PHONEBLOCK_PASSWORD] = options.get(CONF_PHONEBLOCK_PASSWORD, "")
            if user_input.get(CONF_PHONEBLOCK_ENABLED) and not (
                user_input.get(CONF_PHONEBLOCK_USERNAME)
                and user_input.get(CONF_PHONEBLOCK_PASSWORD)
            ):
                errors["base"] = "phoneblock_credentials_required"
            else:
                return self.async_create_entry(title="", data=user_input)

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(int, vol.Range(min=30)),
                vol.Optional(
                    CONF_CALL_LIST_DAYS,
                    default=options.get(CONF_CALL_LIST_DAYS, DEFAULT_CALL_LIST_DAYS),
                ): vol.All(int, vol.Range(min=0, max=999)),
                vol.Optional(
                    CONF_CALL_LIST_MAX,
                    default=options.get(CONF_CALL_LIST_MAX, DEFAULT_CALL_LIST_MAX),
                ): vol.All(int, vol.Range(min=0, max=999)),
                vol.Optional(
                    CONF_CALL_HISTORY_DAYS,
                    default=options.get(CONF_CALL_HISTORY_DAYS, DEFAULT_CALL_HISTORY_DAYS),
                ): vol.All(int, vol.Range(min=0, max=MAX_CALL_HISTORY_DAYS)),
                vol.Optional(
                    CONF_ENABLE_CALLMONITOR,
                    default=options.get(CONF_ENABLE_CALLMONITOR, DEFAULT_ENABLE_CALLMONITOR),
                ): bool,
                vol.Optional(
                    CONF_CALLMONITOR_PORT,
                    default=options.get(CONF_CALLMONITOR_PORT, DEFAULT_CALLMONITOR_PORT),
                ): vol.All(int, vol.Range(min=1, max=65535)),
                vol.Optional(
                    CONF_PREFIXES,
                    default=options.get(CONF_PREFIXES, ""),
                ): str,
                vol.Optional(
                    CONF_PHONEBLOCK_ENABLED,
                    default=options.get(CONF_PHONEBLOCK_ENABLED, DEFAULT_PHONEBLOCK_ENABLED),
                ): bool,
                vol.Optional(
                    CONF_PHONEBLOCK_USERNAME,
                    default=options.get(CONF_PHONEBLOCK_USERNAME, ""),
                ): str,
                vol.Optional(CONF_PHONEBLOCK_PASSWORD): _PASSWORD_SELECTOR,
                vol.Optional(
                    CONF_PHONEBLOCK_THRESHOLD,
                    default=options.get(CONF_PHONEBLOCK_THRESHOLD, DEFAULT_PHONEBLOCK_THRESHOLD),
                ): vol.All(int, vol.Range(min=1, max=100)),
                vol.Optional(
                    CONF_REVERSE_LOOKUP_ENABLED,
                    default=options.get(
                        CONF_REVERSE_LOOKUP_ENABLED, DEFAULT_REVERSE_LOOKUP_ENABLED
                    ),
                ): bool,
                vol.Optional(
                    CONF_PRIVACY_MODE,
                    default=options.get(CONF_PRIVACY_MODE, DEFAULT_PRIVACY_MODE),
                ): bool,
                vol.Optional(
                    CONF_PER_NUMBER_SENSORS,
                    default=options.get(CONF_PER_NUMBER_SENSORS, DEFAULT_PER_NUMBER_SENSORS),
                ): bool,
                vol.Optional(
                    CONF_HIDDEN_PHONES,
                    default=list(options.get(CONF_HIDDEN_PHONES) or []),
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=self._phone_choices(options),
                        multiple=True,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    def _phone_choices(self, options: Mapping[str, Any]) -> list[str]:
        """The phones the box offers (as last read) plus those already hidden."""
        runtime = getattr(self.config_entry, "runtime_data", None)
        known = list(runtime.coordinator.all_dial_phones) if runtime else []
        for name in options.get(CONF_HIDDEN_PHONES) or []:
            if name not in known:
                known.append(name)
        return known
