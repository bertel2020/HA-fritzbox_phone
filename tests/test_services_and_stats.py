"""Dial / hangup / lookup services and the "today" statistics."""
from __future__ import annotations

from datetime import datetime, timedelta
import pytest
import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events, async_fire_time_changed, async_mock_service

from custom_components.fritzbox_phone.const import (
    CONF_PHONEBLOCK_ENABLED,
    CONF_PHONEBLOCK_PASSWORD,
    CONF_PHONEBLOCK_USERNAME,
    DOMAIN,
)
from custom_components.fritzbox_phone.phoneblock import API_URL as PHONEBLOCK_URL

from .common import (
    FakeBox,
    entity_id,
    make_call,
    make_message,
    make_phonebook,
    make_tam,
    get_coordinator,
    get_device,
    setup_integration,
)


_setup = setup_integration


async def test_dial_and_hangup(hass: HomeAssistant) -> None:
    box = FakeBox()
    entry = await _setup(hass, box)
    device = get_device(hass, entry)

    await hass.services.async_call(
        DOMAIN, "dial", {"number": "030 123456", "device_id": device.id}, blocking=True
    )
    # With a single box the device is optional.
    await hass.services.async_call(DOMAIN, "hangup", {}, blocking=True)
    assert box.calls_log == [("dial", "030 123456"), ("hangup",)]


async def test_dial_with_a_phone(hass: HomeAssistant) -> None:
    from custom_components.fritzbox_phone.api import Phones

    box = FakeBox(phones=Phones(dial_phones=["Fon 1", "DECT Kueche"]))
    await _setup(hass, box)

    await hass.services.async_call(
        DOMAIN, "dial", {"number": "030 1", "phone": "DECT Kueche"}, blocking=True
    )
    assert box.calls_log == [("dial", "030 1", "DECT Kueche")]
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "dial", {"number": "030 1", "phone": "Nope"}, blocking=True
        )


async def test_dial_hangs_up_after_max_ring_seconds(hass: HomeAssistant) -> None:
    box = FakeBox()
    await _setup(hass, box)

    await hass.services.async_call(
        DOMAIN, "dial", {"number": "030 1", "max_ring_seconds": 20}, blocking=True
    )
    assert box.calls_log == [("dial", "030 1")]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=21))
    await hass.async_block_till_done()
    assert box.calls_log == [("dial", "030 1"), ("hangup",)]

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN, "dial", {"number": "1", "max_ring_seconds": 0}, blocking=True
        )


async def test_block_and_unblock_number(hass: HomeAssistant) -> None:
    box = FakeBox()
    await _setup(hass, box)
    events = async_capture_events(hass, "fritzbox_phone_number_blocked")
    released = async_capture_events(hass, "fritzbox_phone_number_unblocked")

    await hass.services.async_call(
        DOMAIN, "block_number", {"number": "0900 123", "name": "Spam"}, blocking=True
    )
    assert box.blocked == ["0900 123"]
    assert box.calls_log == [("block", "0900 123", "Spam")]
    await hass.async_block_till_done()
    assert [event.data["already_blocked"] for event in events] == [False]
    assert events[0].data["number"] == "0900 123"

    # Blocking twice is reported, not repeated.
    await hass.services.async_call(DOMAIN, "block_number", {"number": "0900 123"}, blocking=True)
    await hass.async_block_till_done()
    assert box.blocked == ["0900 123"]
    assert [event.data["already_blocked"] for event in events] == [False, True]

    await hass.services.async_call(DOMAIN, "unblock_number", {"number": "0900 123"}, blocking=True)
    await hass.async_block_till_done()
    assert box.blocked == []
    assert len(released) == 1


async def test_unblocking_a_number_that_is_not_blocked_is_refused(hass: HomeAssistant) -> None:
    await _setup(hass, FakeBox())
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "unblock_number", {"number": "0900 123"}, blocking=True
        )


async def test_services_resolve_floors_and_labels(hass: HomeAssistant) -> None:
    from homeassistant.helpers import area_registry as ar
    from homeassistant.helpers import floor_registry as fr
    from homeassistant.helpers import label_registry as lr

    box = FakeBox()
    entry = await _setup(hass, box)
    device = get_device(hass, entry)
    floor = fr.async_get(hass).async_create("Erdgeschoss")
    area = ar.async_get(hass).async_create("Flur", floor_id=floor.floor_id)
    label = lr.async_get(hass).async_create("Telefon")
    dr.async_get(hass).async_update_device(device.id, area_id=area.id, labels={label.label_id})

    await hass.services.async_call(
        DOMAIN, "dial", {"number": "1", "floor_id": floor.floor_id}, blocking=True
    )
    await hass.services.async_call(
        DOMAIN, "dial", {"number": "2", "label_id": label.label_id}, blocking=True
    )
    assert box.calls_log == [("dial", "1"), ("dial", "2")]


async def test_service_errors_do_not_carry_the_session_id(hass: HomeAssistant) -> None:
    from fritzconnection.core.exceptions import FritzActionError

    entry = await _setup(hass, FakeBox())
    entry.runtime_data.coordinator.client.dial = lambda number: (_ for _ in ()).throw(
        FritzActionError("failed: /x.lua?sid=0123456789abcdef")
    )
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(DOMAIN, "dial", {"number": "1"}, blocking=True)
    assert "0123456789abcdef" not in str(err.value)


@pytest.mark.parametrize("number", ["", "abc", "0900;rm", "1" * 40])
async def test_block_rejects_what_is_not_a_phone_number(hass: HomeAssistant, number) -> None:
    box = FakeBox()
    await _setup(hass, box)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "block_number", {"number": number}, blocking=True)
    assert box.blocked == []


async def test_dial_accepts_entity_and_area_targets(hass: HomeAssistant) -> None:
    from homeassistant.helpers import area_registry as ar

    box = FakeBox()
    entry = await _setup(hass, box)
    sensor = entity_id(hass, entry, "call_list")
    await hass.services.async_call(DOMAIN, "dial", {"number": "1", "entity_id": sensor}, blocking=True)

    area = ar.async_get(hass).async_create("Flur")
    device = get_device(hass, entry)
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    await hass.services.async_call(DOMAIN, "dial", {"number": "2", "area_id": area.id}, blocking=True)
    assert box.calls_log == [("dial", "1"), ("dial", "2")]

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "dial", {"number": "3", "entity_id": "sensor.nope"}, blocking=True
        )


@pytest.mark.parametrize("number", ["", "abc", "030; rm -rf /", "1" * 40, "<b>1</b>"])
async def test_dial_rejects_what_is_not_a_phone_number(hass: HomeAssistant, number) -> None:
    box = FakeBox()
    await _setup(hass, box)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "dial", {"number": number}, blocking=True)
    assert box.calls_log == []


async def test_dial_reports_a_box_error(hass: HomeAssistant) -> None:
    from fritzconnection.core.exceptions import FritzActionError

    box = FakeBox()
    entry = await _setup(hass, box)
    entry.runtime_data.coordinator.client.dial = lambda number: (_ for _ in ()).throw(
        FritzActionError("dial help is off")
    )
    with pytest.raises(HomeAssistantError, match="dial help is off"):
        await hass.services.async_call(DOMAIN, "dial", {"number": "030"}, blocking=True)


async def test_two_boxes_need_a_device(hass: HomeAssistant) -> None:
    first = FakeBox()
    await _setup(hass, first)
    await _setup(hass, FakeBox(serial="OTHER"))
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "hangup", {}, blocking=True)
    # The message names the boxes to choose from.
    assert str(err.value).count("Mock Title") == 2


async def test_lookup_number_returns_what_is_known(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(PHONEBLOCK_URL, json={"spamConfidence": 70, "rating": "E_ADVERTISING"})
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    await _setup(
        hass,
        box,
        {
            CONF_PHONEBLOCK_ENABLED: True,
            CONF_PHONEBLOCK_USERNAME: "u",
            CONF_PHONEBLOCK_PASSWORD: "p",
        },
    )
    known = await hass.services.async_call(
        DOMAIN, "lookup_number", {"number": "+49 30 123456"}, blocking=True, return_response=True
    )
    assert known["number"] == "+4930123456"
    assert known["contact"] == {"name": "Anna", "vip": False}
    assert known["area_name"] == "Berlin"
    assert known["spam"]["confidence"] == 70
    assert known["reverse_lookup"] is None  # Tellows is off


async def test_today_statistics(hass: HomeAssistant, freezer) -> None:
    freezer.move_to(datetime(2026, 10, 24, 12, 0))
    box = FakeBox(
        calls=[
            make_call("1", 1, date="24.10.26 09:00", duration="0:07"),
            make_call("2", 3, date="24.10.26 10:00", duration="1:05"),
            make_call("3", 2, date="24.10.26 11:00", duration="0:00"),
            make_call("4", 1, date="23.10.26 09:00", duration="0:30"),
            make_call("5", 1, date="kaputt", duration=None),
            make_call("6", 1, date="24.09.26 09:00", duration="0:10"),
            make_call("7", 1, date="24.10.25 09:00", duration="0:10"),
            make_call("8", 1, date=None, duration="0:10"),
        ]
    )
    entry = await _setup(hass, box)

    calls = hass.states.get(entity_id(hass, entry, "calls_today"))
    assert calls.state == "3"
    assert (calls.attributes["incoming"], calls.attributes["outgoing"]) == (1, 1)
    assert calls.attributes["missed"] == 1

    talk = hass.states.get(entity_id(hass, entry, "talk_time_today"))
    assert talk.state == "72"  # 0:07 + 1:05, the missed call counts nothing
    assert talk.attributes["unit_of_measurement"] == "min"


async def test_spam_statistics(hass: HomeAssistant, freezer, aioclient_mock) -> None:
    freezer.move_to(datetime(2026, 10, 24, 12, 0))
    aioclient_mock.get(PHONEBLOCK_URL, json={"spamConfidence": 90, "rating": "E_ADVERTISING"})
    box = FakeBox(
        calls=[
            make_call("1", 1, date="24.10.26 09:00"),
            make_call("2", 1, date="23.10.26 09:00", caller_number="040111"),
        ]
    )
    entry = await _setup(
        hass,
        box,
        {
            CONF_PHONEBLOCK_ENABLED: True,
            CONF_PHONEBLOCK_USERNAME: "user",
            CONF_PHONEBLOCK_PASSWORD: "pw",
        },
    )

    today = entity_id(hass, entry, "spam_calls_today")
    total = entity_id(hass, entry, "spam_calls_total")
    assert hass.states.get(today).state == "1"
    # What the list held at the start is not counted as new.
    assert hass.states.get(total).state == "0"
    assert hass.states.get(total).attributes["state_class"] == "total_increasing"

    box.calls.append(make_call("3", 1, date="24.10.26 11:00", caller_number="0899"))
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(today).state == "2"
    assert hass.states.get(total).state == "1"

    # The same calls on the next poll are not counted again.
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(total).state == "1"


async def test_spam_total_ignores_late_ratings_of_old_calls(
    hass: HomeAssistant, freezer, aioclient_mock
) -> None:
    """A lookup that fails at startup and recovers later must not recount old calls."""
    freezer.move_to(datetime(2026, 10, 24, 12, 0))
    aioclient_mock.get(PHONEBLOCK_URL, status=500)
    box = FakeBox(calls=[make_call("1", 1, date="24.10.26 09:00")])
    entry = await _setup(
        hass,
        box,
        {
            CONF_PHONEBLOCK_ENABLED: True,
            CONF_PHONEBLOCK_USERNAME: "user",
            CONF_PHONEBLOCK_PASSWORD: "pw",
        },
    )
    total = entity_id(hass, entry, "spam_calls_total")
    assert hass.states.get(total).state == "0"

    # The provider answers again once the failure has expired from the cache.
    aioclient_mock.clear_requests()
    aioclient_mock.get(PHONEBLOCK_URL, json={"spamConfidence": 90, "rating": "E_ADVERTISING"})
    freezer.tick(301)
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(total).state == "0"

    # A call that turns up afterwards is counted - once.
    box.calls.append(make_call("2", 1, date="24.10.26 11:00", caller_number="0899"))
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(total).state == "1"
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(total).state == "1"


async def test_spam_statistics_need_phoneblock(hass: HomeAssistant) -> None:
    entry = await _setup(hass, FakeBox())
    registry = er.async_get(hass)
    for suffix in ("spam_calls_today", "spam_calls_total"):
        assert registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{suffix}") is None


async def test_play_message_on_a_speaker(hass: HomeAssistant) -> None:
    hass.config.internal_url = "http://ha.local:8123"
    box = FakeBox(tams=[make_tam([make_message(1, download_url="http://box/a.wav")])])
    entry = await _setup(hass, box)
    played = async_mock_service(hass, "media_player", "play_media")

    await hass.services.async_call(
        DOMAIN,
        "play_message",
        {
            "entity_id": entity_id(hass, entry, "tam_0"),
            "message_index": 1,
            "media_player": "media_player.kitchen",
        },
        blocking=True,
    )

    data = played[0].data
    assert data["entity_id"] == "media_player.kitchen"
    prefix = f"http://ha.local:8123/api/fritzbox_phone/recording/{entry.entry_id}/0/1?"
    assert data["media_content_id"].startswith(prefix)
    # Signed, because the speaker has no login; the key guards against renumbering.
    assert "authSig=" in data["media_content_id"] and "key=" in data["media_content_id"]


async def test_play_message_refuses_what_cannot_be_played(hass: HomeAssistant) -> None:
    hass.config.internal_url = "http://ha.local:8123"
    box = FakeBox(tams=[make_tam([make_message(1)])])  # no recording
    entry = await _setup(hass, box)
    played = async_mock_service(hass, "media_player", "play_media")
    target = {"media_player": "media_player.kitchen", "message_index": 1}

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "play_message", {"entity_id": entity_id(hass, entry, "tam_0"), **target}, blocking=True
        )
    with pytest.raises(ServiceValidationError):  # not an answering machine
        await hass.services.async_call(
            DOMAIN, "play_message", {"entity_id": entity_id(hass, entry, "call_list"), **target}, blocking=True
        )
    assert played == []


async def test_add_contact(hass: HomeAssistant) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    await _setup(hass, box)

    await hass.services.async_call(
        DOMAIN, "add_contact", {"number": "040 999", "name": "  Bob  "}, blocking=True
    )
    assert box.calls_log == [("add_contact", "040 999", "Bob", 0, [("040 999", "home")], [], False)]

    await hass.services.async_call(
        DOMAIN,
        "add_contact",
        {"number": "040 888", "name": "Carla", "phonebook_id": 2},
        blocking=True,
    )
    assert box.calls_log[-1] == ("add_contact", "040 888", "Carla", 2, [("040 888", "home")], [], False)


async def test_add_number_to_contact(hass: HomeAssistant) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    await _setup(hass, box)

    await hass.services.async_call(
        DOMAIN,
        "add_number_to_contact",
        {"contact_id": "0", "number": "040 999", "number_type": "mobile"},
        blocking=True,
    )
    assert box.calls_log == [("add_number", "0", "040 999", "mobile", 0)]

    # a number that is known is refused; a contact the polled copy does not know yet is not
    # (the box is asked itself)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "add_number_to_contact", {"contact_id": "0", "number": "+49 30 123456"}, blocking=True
        )
    await hass.services.async_call(
        DOMAIN, "add_number_to_contact", {"contact_id": "77", "number": "040 111"}, blocking=True
    )
    assert box.calls_log[-1] == ("add_number", "77", "040 111", "home", 0)
    assert len(box.calls_log) == 2


async def test_add_contact_with_several_numbers_emails_and_vip(hass: HomeAssistant) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    await _setup(hass, box)
    await hass.services.async_call(
        DOMAIN,
        "add_contact",
        {
            "name": "Bob",
            "numbers": [{"number": "040 1", "type": "work"}, {"number": "0170 2", "type": "mobile"}],
            "emails": ["bob@example.com"],
            "vip": True,
        },
        blocking=True,
    )
    assert box.calls_log == [
        ("add_contact", "040 1", "Bob", 0, [("040 1", "work"), ("0170 2", "mobile")], ["bob@example.com"], True)
    ]
    with pytest.raises(ServiceValidationError):  # neither number nor numbers
        await hass.services.async_call(DOMAIN, "add_contact", {"name": "Zed"}, blocking=True)


async def test_update_and_delete_contact(hass: HomeAssistant) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    await _setup(hass, box)
    await hass.services.async_call(
        DOMAIN,
        "update_contact",
        {
            "contact_id": "0",
            "name": "Anna B",
            "numbers": [{"number": "030 123456", "type": "home"}],
            "emails": ["a@example.com"],
            "vip": True,
        },
        blocking=True,
    )
    assert box.calls_log[-1] == (
        "update_contact", "0", "Anna B", [("030 123456", "home")], ["a@example.com"], True, 0
    )
    await hass.services.async_call(DOMAIN, "delete_contact", {"contact_id": "0"}, blocking=True)
    assert box.calls_log[-1] == ("delete_contact", "0", 0)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "update_contact",
            {"contact_id": "0", "name": "X", "numbers": [{"number": "030 1", "type": "Bogus!"}]},
            blocking=True,
        )


async def test_add_contact_refuses_a_known_number_in_any_spelling(hass: HomeAssistant) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    await _setup(hass, box)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "add_contact", {"number": "+49 30 123456", "name": "Anna 2"}, blocking=True
        )
    assert box.calls_log == []


@pytest.mark.parametrize("name", ["", "   ", "x" * 65])
async def test_add_contact_needs_a_sensible_name(hass: HomeAssistant, name) -> None:
    box = FakeBox()
    await _setup(hass, box)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN, "add_contact", {"number": "040 999", "name": name}, blocking=True
        )
    assert box.calls_log == []


async def test_changing_and_deleting_a_contact_is_for_administrators(
    hass: HomeAssistant, hass_admin_user, hass_read_only_user
) -> None:
    from homeassistant.core import Context
    from homeassistant.exceptions import Unauthorized

    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    await _setup(hass, box)
    update = {"contact_id": "0", "name": "A", "numbers": [{"number": "030 1", "type": "home"}]}
    for user in (hass_read_only_user, hass_admin_user):
        context = Context(user_id=user.id)
        if user.is_admin:
            await hass.services.async_call(DOMAIN, "update_contact", update, blocking=True, context=context)
            await hass.services.async_call(DOMAIN, "delete_contact", {"contact_id": "0"}, blocking=True, context=context)
        else:
            with pytest.raises(Unauthorized):
                await hass.services.async_call(DOMAIN, "update_contact", update, blocking=True, context=context)
            with pytest.raises(Unauthorized):
                await hass.services.async_call(DOMAIN, "delete_contact", {"contact_id": "0"}, blocking=True, context=context)
    assert [entry[0] for entry in box.calls_log] == ["update_contact", "delete_contact"]


async def test_call_phone_dials_the_internal_number(hass: HomeAssistant) -> None:
    from custom_components.fritzbox_phone.api import Phones

    box = FakeBox(
        phones=Phones(
            dial_phones=["FON1: Telefon", "DECT: Mobilteil 2"],
            dect=[{"id": "2", "name": "Mobilteil 2", "model": None, "active": True}],
            ip=[{"name": "FRITZ!App Fon", "internal_number": "620", "number": None,
                 "incoming_numbers": []}],
        )
    )
    await _setup(hass, box)

    for target, number in (
        ("Mobilteil 2", "**611"),
        ("DECT: Mobilteil 2", "**611"),
        ("FRITZ!App Fon", "**620"),
        ("FON1: Telefon", "**1"),
    ):
        await hass.services.async_call(DOMAIN, "call_phone", {"target_phone": target}, blocking=True)
        assert box.calls_log[-1] == ("dial", number)

    await hass.services.async_call(
        DOMAIN,
        "call_phone",
        {"target_phone": "Mobilteil 2", "phone": "FON1: Telefon"},
        blocking=True,
    )
    assert box.calls_log[-1] == ("dial", "**611", "FON1: Telefon")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "call_phone", {"target_phone": "Nope"}, blocking=True)


async def test_probe_phones_returns_the_raw_answers(hass: HomeAssistant) -> None:
    await _setup(hass, FakeBox())
    raw = await hass.services.async_call(
        DOMAIN, "probe_phones", {}, blocking=True, return_response=True
    )
    assert raw["dial_config"] == {"NewX_AVM-DE_PhoneName": "unconfigured"}


async def test_probe_phones_is_for_administrators(
    hass: HomeAssistant, hass_admin_user, hass_read_only_user
) -> None:
    from homeassistant.core import Context
    from homeassistant.exceptions import Unauthorized

    await _setup(hass, FakeBox())
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN, "probe_phones", {}, blocking=True, return_response=True,
            context=Context(user_id=hass_read_only_user.id),
        )
    await hass.services.async_call(
        DOMAIN, "probe_phones", {}, blocking=True, return_response=True,
        context=Context(user_id=hass_admin_user.id),
    )


def test_probe_phones_leaves_out_credentials() -> None:
    from tests.test_call_barring import _client

    client, box = _client([])

    def call_action(service, action, **arguments):
        if action == "X_AVM-DE_GetClients":
            return {
                "NewX_AVM-DE_ClientList": (
                    "<List><Item><Name>Fon</Name><ClientId>cid-77</ClientId>"
                    "<ClientUsername>sip-user2</ClientUsername></Item></List>"
                ),
                "NewX_AVM-DE_ClientUsername": "sip-user",
            }
        if action == "GetNumberOfDectEntries":
            return {"NewNumberOfEntries": 0}
        return {"NewX_AVM-DE_PhoneName": "Fon", "NewPassword": "secret"}

    box.call_action = call_action
    raw = client.probe_phones()
    assert "secret" not in repr(raw) and "sip-user" not in repr(raw)
    assert "cid-77" not in repr(raw)  # nor inside the XML list
    assert raw["phone_ports"]["1"] == {"NewX_AVM-DE_PhoneName": "Fon"}
    assert "<Name>Fon</Name>" in raw["clients"]["NewX_AVM-DE_ClientList"]


async def test_bad_data_from_the_box_is_a_service_error_not_a_traceback(hass: HomeAssistant) -> None:
    from xml.etree import ElementTree as ET

    from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

    from custom_components.fritzbox_phone.services import _async_run

    coordinator = get_coordinator(hass, await _setup(hass, FakeBox()))

    def malformed():
        raise ET.ParseError("syntax error")

    def invalid():
        raise ValueError("kaputt")

    with pytest.raises(HomeAssistantError):
        await _async_run(hass, coordinator, malformed)
    with pytest.raises(ServiceValidationError):
        await _async_run(hass, coordinator, invalid)
