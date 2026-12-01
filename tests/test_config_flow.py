"""Config flow: credential validation and PhoneBlock option handling."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
)
import pytest
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.fritzbox_phone.const import (
    CONF_PHONEBLOCK_ENABLED,
    CONF_PHONEBLOCK_PASSWORD,
    CONF_PHONEBLOCK_USERNAME,
    DOMAIN,
)

USER_INPUT = {CONF_HOST: "fritz.box", CONF_USERNAME: "user", CONF_PASSWORD: "secret"}
CLIENT = "custom_components.fritzbox_phone.config_flow.FritzBoxPhoneClient"


def _client(serial="ABC123", connect_error=None):
    class _Client:
        serial_number = serial

        def __init__(self, **kwargs):
            pass

        def connect(self):
            if connect_error is not None:
                raise connect_error

    return _Client


@pytest.fixture(autouse=True)
def no_setup():
    with patch(
        "custom_components.fritzbox_phone.async_setup_entry", return_value=True
    ):
        yield


async def test_user_flow_creates_entry(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    with patch(CLIENT, _client()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_HOST] == "fritz.box"
    assert result["result"].unique_id == "ABC123"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (FritzAuthorizationError("nope"), "invalid_auth"),
        (FritzConnectionException("down"), "cannot_connect"),
        (OSError("unreachable"), "cannot_connect"),
        (RuntimeError("boom"), "unknown"),
    ],
)
async def test_user_flow_errors(hass: HomeAssistant, error, expected) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(CLIENT, _client(connect_error=error)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}


async def test_duplicate_box_is_aborted(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(CLIENT, _client()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_keep_stored_phoneblock_password(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="ABC123",
        data=USER_INPUT,
        options={
            CONF_PHONEBLOCK_ENABLED: True,
            CONF_PHONEBLOCK_USERNAME: "pb",
            CONF_PHONEBLOCK_PASSWORD: "stored",
        },
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # The stored password must not be pre-filled into the form.
    password_key = next(
        key for key in result["data_schema"].schema if str(key) == CONF_PHONEBLOCK_PASSWORD
    )
    assert password_key.default is vol.UNDEFINED

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_PHONEBLOCK_ENABLED: True, CONF_PHONEBLOCK_USERNAME: "pb"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_PHONEBLOCK_PASSWORD] == "stored"


async def test_options_require_phoneblock_credentials(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_PHONEBLOCK_ENABLED: True}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "phoneblock_credentials_required"}


async def test_options_offer_the_privacy_mode(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    key = next(key for key in result["data_schema"].schema if str(key) == "privacy_mode")
    assert key.default() is False

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"privacy_mode": True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["privacy_mode"] is True


async def test_options_offer_the_call_history(hass: HomeAssistant) -> None:
    """Off by default, at most a year."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    schema = result["data_schema"]
    key = next(key for key in schema.schema if str(key) == "call_history_days")
    assert key.default() == 0
    with pytest.raises(vol.Invalid):
        schema({"call_history_days": 366})

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"call_history_days": 90}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["call_history_days"] == 90


async def test_options_offer_the_phones_to_hide(hass: HomeAssistant) -> None:
    from types import SimpleNamespace

    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    # The setup is mocked in this file: stand in for what a loaded entry holds.
    entry.runtime_data = SimpleNamespace(
        coordinator=SimpleNamespace(
            all_dial_phones=["FON1: Telefon", "FON2: Telefon", "DECT: Mobilteil 1"]
        )
    )

    result = await hass.config_entries.options.async_init(entry.entry_id)
    key = next(key for key in result["data_schema"].schema if str(key) == "hidden_phones")
    assert key.default() == []
    options = result["data_schema"].schema[key].config["options"]
    assert [o["value"] if isinstance(o, dict) else o for o in options] == [
        "FON1: Telefon",
        "FON2: Telefon",
        "DECT: Mobilteil 1",
    ]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"hidden_phones": ["FON1: Telefon", "FON2: Telefon"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["hidden_phones"] == ["FON1: Telefon", "FON2: Telefon"]


async def test_reauth_updates_credentials(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    with patch(CLIENT, _client()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: "user", CONF_PASSWORD: "new"}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == "new"


async def test_reauth_rejects_other_box(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    with patch(CLIENT, _client(serial="OTHER")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: "user", CONF_PASSWORD: "new"}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert entry.data[CONF_PASSWORD] == "secret"


async def test_reauth_with_serial_for_an_entry_stored_by_host(hass: HomeAssistant) -> None:
    """The unique id fell back to the host (serial unreadable); a readable serial is no other box."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="fritz.box", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    with patch(CLIENT, _client(serial="ABC123")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: "admin", CONF_PASSWORD: "new"}
        )
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_USERNAME] == "admin"


async def test_reconfigure_with_serial_for_an_entry_stored_by_host(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="fritz.box", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    with patch(CLIENT, _client(serial="ABC123")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: "192.168.178.1", CONF_USERNAME: "user", CONF_PASSWORD: "secret"},
        )
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "192.168.178.1"


async def test_reauth_reloads_once_for_an_entry_with_update_listener(
    hass: HomeAssistant,
) -> None:
    """The update listener reloads on a change; the flow must not schedule a second reload."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    entry.add_update_listener(AsyncMock())
    result = await entry.start_reauth_flow(hass)
    with (
        patch(CLIENT, _client()),
        patch.object(hass.config_entries, "async_schedule_reload") as schedule,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: "user", CONF_PASSWORD: "new"}
        )
    assert result["reason"] == "reauth_successful"
    schedule.assert_not_called()


async def test_reauth_with_unchanged_credentials_still_reloads(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    with (
        patch(CLIENT, _client()),
        patch.object(hass.config_entries, "async_schedule_reload") as schedule,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: "user", CONF_PASSWORD: "secret"}
        )
    assert result["reason"] == "reauth_successful"
    schedule.assert_called_once_with(entry.entry_id)


async def test_reconfigure_changes_host(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    with patch(CLIENT, _client()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: "192.168.178.1", CONF_USERNAME: "user", CONF_PASSWORD: "secret"},
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "192.168.178.1"


def _ssdp(host="192.168.178.1", serial="3C:A6:2F:00:11:22"):
    from homeassistant.helpers.service_info.ssdp import SsdpServiceInfo

    return SsdpServiceInfo(
        ssdp_usn="uuid:abc::urn:schemas-upnp-org:device:fritzbox:1",
        ssdp_st="urn:schemas-upnp-org:device:fritzbox:1",
        ssdp_location=f"http://{host}:49000/tr64desc.xml",
        upnp={"serialNumber": serial, "friendlyName": "FRITZ!Box 7590"},
    )


TR64_DESC = (
    "<root><device><serviceList><service>"
    "<serviceType>urn:dslforum-org:service:X_AVM-DE_OnTel:1</serviceType>"
    "</service></serviceList></device></root>"
)


async def test_ssdp_discovery_asks_for_credentials(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get("http://192.168.178.1:49000/tr64desc.xml", text=TR64_DESC)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_SSDP}, data=_ssdp()
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "discovery_confirm"
    assert result["description_placeholders"]["host"] == "192.168.178.1"

    with patch(CLIENT, _client()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: "user", CONF_PASSWORD: "secret"}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_HOST] == "192.168.178.1"
    assert result["result"].unique_id == "ABC123"


async def test_ssdp_ignores_a_box_that_is_already_set_up(hass: HomeAssistant) -> None:
    MockConfigEntry(
        domain=DOMAIN, unique_id="3CA62F001122", data={**USER_INPUT, CONF_HOST: "fritz.box"}
    ).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_SSDP}, data=_ssdp()
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_ssdp_follows_a_changed_address(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="3CA62F001122", data={**USER_INPUT, CONF_HOST: "192.168.178.5"}
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_SSDP}, data=_ssdp()
    )
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "192.168.178.1"


async def test_ssdp_ignores_a_repeater_by_its_name(hass: HomeAssistant, aioclient_mock) -> None:
    info = _ssdp()
    info.upnp["friendlyName"] = "fritz-repeater1200ax"
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_SSDP}, data=info
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_telephony"
    assert aioclient_mock.call_count == 0


async def test_ssdp_ignores_a_device_without_telephone_services(
    hass: HomeAssistant, aioclient_mock
) -> None:
    aioclient_mock.get(
        "http://192.168.178.1:49000/tr64desc.xml",
        text="<root><serviceType>urn:dslforum-org:service:WLANConfiguration:1</serviceType></root>",
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_SSDP}, data=_ssdp()
    )
    assert result["reason"] == "no_telephony"


async def test_ssdp_offers_the_box_when_its_description_cannot_be_read(
    hass: HomeAssistant, aioclient_mock
) -> None:
    aioclient_mock.get("http://192.168.178.1:49000/tr64desc.xml", status=500)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_SSDP}, data=_ssdp()
    )
    assert result["step_id"] == "discovery_confirm"


async def test_reconfigure_never_sends_the_password_and_keeps_it(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    suggested = {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
        if key.description and "suggested_value" in key.description
    }
    assert CONF_PASSWORD not in suggested
    assert USER_INPUT[CONF_PASSWORD] not in repr(suggested)

    with patch(CLIENT, _client()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.178.1", CONF_USERNAME: "user"}
        )
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_PASSWORD] == USER_INPUT[CONF_PASSWORD]


async def test_reconfigure_keeps_a_typed_password_after_a_failed_try(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="ABC123", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    from fritzconnection.core.exceptions import FritzAuthorizationError

    with patch(CLIENT, _client(connect_error=FritzAuthorizationError())):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: "192.168.178.9", CONF_USERNAME: "user", CONF_PASSWORD: "typed"},
        )
    assert result["errors"]
    # The host is fixed; the empty password field must not bring back the old one.
    with patch(CLIENT, _client()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.178.1", CONF_USERNAME: "user"}
        )
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_PASSWORD] == "typed"
