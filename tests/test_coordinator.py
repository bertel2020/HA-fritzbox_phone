"""Coordinator: failed polls must not look like empty data."""
from __future__ import annotations

from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
)
import requests

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.fritzbox_phone.const import (
    DOMAIN,
    EVENT_CALL_LIST_CHANGED,
    EVENT_MISSED_CALL,
    EVENT_TAM_MESSAGE,
)

from .common import FakeBox, get_coordinator, make_call, make_message, make_tam, setup_integration


async def test_failed_poll_keeps_data_and_fires_no_events(hass: HomeAssistant) -> None:
    box = FakeBox(calls=[make_call("1"), make_call("2", call_type=2)])
    entry = await setup_integration(hass, box)
    coordinator = get_coordinator(hass, entry)
    list_events = async_capture_events(hass, EVENT_CALL_LIST_CHANGED)
    missed_events = async_capture_events(hass, EVENT_MISSED_CALL)

    for error in (
        FritzConnectionException("boom"),
        requests.ReadTimeout("slow"),
        OSError("gone"),
    ):
        box.poll_error = error
        await coordinator.async_refresh()
        assert coordinator.last_update_success is False
        assert len(coordinator.data.calls) == 2  # last good data survives

    box.poll_error = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert coordinator.last_update_success is True
    assert list_events == []
    assert missed_events == []


async def test_new_call_after_recovery_fires_one_event(hass: HomeAssistant) -> None:
    box = FakeBox(calls=[make_call("1")])
    entry = await setup_integration(hass, box)
    coordinator = get_coordinator(hass, entry)
    events = async_capture_events(hass, EVENT_CALL_LIST_CHANGED)

    box.poll_error = FritzConnectionException("boom")
    await coordinator.async_refresh()
    box.poll_error = None
    box.calls = [make_call("2"), make_call("1")]
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert len(events) == 1
    assert events[0].data["added_count"] == 1


async def test_auth_error_during_poll_starts_reauth(hass: HomeAssistant) -> None:
    box = FakeBox(calls=[make_call("1")])
    entry = await setup_integration(hass, box)
    coordinator = get_coordinator(hass, entry)

    box.poll_error = FritzAuthorizationError("401")
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_auth_error_at_setup_starts_reauth(hass: HomeAssistant) -> None:
    box = FakeBox(connect_error=FritzAuthorizationError("401"))
    entry = await setup_integration(hass, box)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_connection_error_at_setup_is_retried(hass: HomeAssistant) -> None:
    box = FakeBox(connect_error=requests.ConnectionError("down"))
    entry = await setup_integration(hass, box)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_an_outage_makes_every_entity_unavailable_and_is_logged_once(
    hass: HomeAssistant, caplog
) -> None:
    from homeassistant.const import STATE_UNAVAILABLE
    from homeassistant.helpers import entity_registry as er

    from .common import make_message, make_phonebook, make_tam

    box = FakeBox(
        calls=[make_call("1")],
        tams=[make_tam([make_message(1)])],
        phonebooks=[make_phonebook(("Anna", "030123456"))],
    )
    entry = await setup_integration(hass, box)
    coordinator = get_coordinator(hass, entry)
    registry = er.async_get(hass)
    entity_ids = [e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)]
    assert len(entity_ids) > 3

    def unavailable() -> list[str]:
        return [e for e in entity_ids if hass.states.get(e).state == STATE_UNAVAILABLE]

    assert unavailable() == []

    box.poll_error = FritzConnectionException("box away")
    for _ in range(3):
        await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert sorted(unavailable()) == sorted(entity_ids)
    assert caplog.text.count("Error fetching") == 1

    box.poll_error = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert unavailable() == []
    assert caplog.text.count("data recovered") == 1


async def test_the_event_loop_never_asks_the_box_for_the_area_code(hass: HomeAssistant) -> None:
    """A call arriving before the first poll must not block on a TR-064 request."""
    box = FakeBox()
    box.own_area_code = "07527"
    entry = await setup_integration(hass, box)
    coordinator = get_coordinator(hass, entry)
    assert coordinator._get_own_area_code() == "07527"  # loaded by the poll

    coordinator._own_area_code = None
    coordinator._own_area_code_fetched = False

    def forbidden():
        raise AssertionError("blocking call in the event loop")

    coordinator.client.get_own_area_code = forbidden
    # Both would raise if they asked the box.
    coordinator.normalize_number("12345")
    coordinator.get_area_name("12345")


async def test_new_message_event_carries_the_duration_as_text(hass: HomeAssistant) -> None:
    box = FakeBox(tams=[make_tam([make_message(1, new=False)])])
    entry = await setup_integration(hass, box)
    events = async_capture_events(hass, EVENT_TAM_MESSAGE)

    box.tams = [make_tam([make_message(2, duration="0:01"), make_message(1, new=False)])]
    await get_coordinator(hass, entry).async_refresh()
    await hass.async_block_till_done()

    (event,) = events
    (added,) = event.data["added"]
    assert (added["duration"], added["duration_text"]) == ("0:01", "< 1 Min.")
