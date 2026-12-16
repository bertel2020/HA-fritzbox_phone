"""Number normalisation and phonebook matching."""
from __future__ import annotations

import pytest

from homeassistant.core import HomeAssistant

from custom_components.fritzbox_phone.phone_numbers import normalize

from .common import FakeBox, get_coordinator, make_phonebook, setup_integration


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("030123456", "+4930123456"),
        ("+49 30 123456", "+4930123456"),
        ("0049 (30) 123-456", "+4930123456"),
        ("0171 1234567", "+491711234567"),
        ("+43 512 12345", "+4351212345"),
        ("110", "110"),
        ("", None),
        (None, None),
        ("abc", None),
    ],
)
def test_normalize(raw, expected) -> None:
    assert normalize(raw, "DE", "+49") == expected


def test_local_number_gets_the_boxes_area_code() -> None:
    assert normalize("954934", "DE", "+49", "07527") == "+497527954934"
    # Without a known area code it must stay as it is, not be guessed.
    assert normalize("954934", "DE", "+49", None) == "954934"


async def test_contacts_match_across_spellings(hass: HomeAssistant) -> None:
    box = FakeBox(
        own_area_code="07527",
        phonebooks=[make_phonebook(("Anna", "+49 30 123456"), ("Nachbar", "07527 954934"))],
    )
    entry = await setup_integration(hass, box)
    coordinator = get_coordinator(hass, entry)

    for spelling in ("030123456", "+4930123456", "0049 30 123456"):
        assert coordinator.resolve_contact(spelling) == ("Anna", False)
    # Local-area caller, reported by the box without area code.
    assert coordinator.resolve_contact("954934") == ("Nachbar", False)
    assert coordinator.resolve_contact("0301111111") == (None, False)
    assert coordinator.resolve_contact("") == (None, False)


async def test_phonebook_is_not_downloaded_on_every_poll(hass: HomeAssistant) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    entry = await setup_integration(hass, box)
    coordinator = get_coordinator(hass, entry)
    fetches = 0
    original = coordinator.client.get_phonebooks

    def counting():
        nonlocal fetches
        fetches += 1
        return original()

    coordinator.client.get_phonebooks = counting
    await coordinator.async_refresh()
    await coordinator.async_refresh()
    assert fetches == 0

    coordinator._phonebooks_fetched -= 1000
    await coordinator.async_refresh()
    assert fetches == 1


async def test_a_name_that_is_only_the_callers_number_is_unknown(hass: HomeAssistant) -> None:
    entry = await setup_integration(hass, FakeBox())
    coordinator = get_coordinator(hass, entry)
    is_number = coordinator._name_is_number

    # The box echoes the number, in another spelling than the caller's.
    assert is_number("+49 151 234567", "0151234567")
    assert is_number("0151/234567", "0151234567")
    # Real names stay, also digit-only ones for another number.
    assert not is_number("Müller 2", "0151234567")
    assert not is_number("110", "0151234567")
    assert not is_number("0800-FIRMA", "08003476")
    assert not is_number(None, "0151234567")
    assert not is_number("+49 151 234567", None)


async def test_number_names_are_dropped_from_calls_and_messages(hass: HomeAssistant) -> None:
    from types import SimpleNamespace

    entry = await setup_integration(hass, FakeBox(phonebooks=[make_phonebook(("110", "0301111"))]))
    coordinator = get_coordinator(hass, entry)
    call = SimpleNamespace(type=2, name="+49 151 234567", caller="0151234567", caller_number="0151234567")
    known = SimpleNamespace(type=1, name=None, caller="0301111", caller_number="0301111")
    message = SimpleNamespace(name="+49 151 234567", number="0151234567", inbook=True)
    coordinator._fill_names_from_phonebooks([call, known], [SimpleNamespace(messages=[message])])

    assert call.name is None
    assert known.name == "110"
    assert message.name is None and message.inbook is False


async def test_a_phonebook_entry_named_like_its_number_is_unknown(hass: HomeAssistant) -> None:
    entry = await setup_integration(
        hass, FakeBox(phonebooks=[make_phonebook(("+49 151 234567", "0151234567"), ("110", "0301111"))])
    )
    coordinator = get_coordinator(hass, entry)
    assert coordinator.resolve_contact("0151234567") == (None, False)
    assert coordinator.resolve_contact("0301111") == ("110", False)


async def test_a_real_name_beats_an_entry_named_like_its_number(hass: HomeAssistant) -> None:
    # The number-named entry comes first, as after "add to phonebook" in the box UI.
    entry = await setup_integration(
        hass,
        FakeBox(phonebooks=[make_phonebook(("0151234567", "0151234567"), ("Anna", "+49 151 234567"))]),
    )
    coordinator = get_coordinator(hass, entry)
    assert coordinator.resolve_contact("0151234567") == ("Anna", False)


async def test_the_vip_flag_survives_a_number_named_entry(hass: HomeAssistant) -> None:
    book = make_phonebook(("0151234567", "0151234567"))
    book.contacts[0].vip = True
    entry = await setup_integration(hass, FakeBox(phonebooks=[book]))
    coordinator = get_coordinator(hass, entry)
    assert coordinator.resolve_contact("0151234567") == (None, True)


async def test_outgoing_calls_drop_a_number_name_too(hass: HomeAssistant) -> None:
    from types import SimpleNamespace

    entry = await setup_integration(hass, FakeBox())
    coordinator = get_coordinator(hass, entry)
    call = SimpleNamespace(type=3, name="+49 151 234567", called="0151234567", called_number="0151234567")
    coordinator._fill_names_from_phonebooks([call], [])
    assert call.name is None


async def test_the_same_tail_alone_is_not_the_same_number(hass: HomeAssistant) -> None:
    entry = await setup_integration(hass, FakeBox())
    is_number = get_coordinator(hass, entry)._name_is_number
    assert not is_number("+49 30 12345678", "089 12345678")
