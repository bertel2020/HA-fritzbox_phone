"""Call monitor: parsing, per-call state, deferred enrichment, reconnect."""
from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.fritzbox_phone.callmonitor import (
    format_call_duration,
    parse_line,
)
from custom_components.fritzbox_phone.const import (
    CONF_ENABLE_CALLMONITOR,
    CONF_PER_NUMBER_SENSORS,
    EVENT_CALL,
)
from custom_components.fritzbox_phone.logbook import _describe_call
from custom_components.fritzbox_phone.phoneblock import PhoneBlockInfo

from .common import (
    FakeBox,
    entity_id,
    get_coordinator,
    make_message,
    make_phonebook,
    make_tam,
    setup_integration,
)


async def wait_for(condition, seconds: float = 3.0) -> None:
    async def poll():
        while not condition():  # noqa: ASYNC110 - polls the effect of a thread
            await asyncio.sleep(0.01)

    await asyncio.wait_for(poll(), seconds)


def line(text: str):
    parsed = parse_line(text)
    assert parsed is not None, text
    return parsed


async def setup_monitor(hass: HomeAssistant, box: FakeBox | None = None, options=None):
    box = box or FakeBox()
    entry = await setup_integration(hass, box, {CONF_ENABLE_CALLMONITOR: True, **(options or {})})
    monitor = entry.runtime_data.call_monitor
    assert monitor is not None
    await wait_for(lambda: monitor.connected)
    await hass.async_block_till_done()
    return entry, monitor


def test_parse_line() -> None:
    ring = line("24.10.26 10:00:00;RING;7;0301234567;0301111;SIP0;")
    assert (ring.kind, ring.connection_id) == ("RING", "7")
    assert ring.fields == {"from": "0301234567", "to": "0301111", "device": "SIP0"}
    assert ring.timestamp == "2026-10-24T10:00:00"

    call = line("24.10.26 10:00:00;CALL;3;1;0301111;0309999;SIP1;")
    assert call.fields == {
        "from": "0301111",
        "to": "0309999",
        "device": "SIP1",
        "extension": "1",
    }

    connect = line("24.10.26 10:00:05;CONNECT;7;1;0301234567;")
    assert connect.fields == {"with": "0301234567", "device": "1"}

    disconnect = line("24.10.26 10:01:10;DISCONNECT;7;65;")
    assert disconnect.fields == {"duration": "65"}


@pytest.mark.parametrize(
    "text", ["", "garbage", "24.10.26 10:00:00;RING;7;0301", "24.10.26 10:00:00;UNKNOWN;7;a;b;c"]
)
def test_parse_line_ignores_what_it_does_not_understand(text) -> None:
    assert parse_line(text) is None


def test_format_call_duration() -> None:
    assert format_call_duration("65") == "1:05"
    assert format_call_duration("3725") == "1:02:05"
    assert format_call_duration("x") is None
    assert format_call_duration(None) is None


async def test_state_is_published_before_lookups_finish(
    hass: HomeAssistant, fake_monitor
) -> None:
    entry, monitor = await setup_monitor(hass)
    coordinator = get_coordinator(hass, entry)
    gate = asyncio.Event()

    async def slow_reverse(number):
        await gate.wait()
        from custom_components.fritzbox_phone.tellows import TellowsInfo

        return TellowsInfo("Teleshop", "Werbung", True, None, 8, 1, 1, True)

    async def spam(number):
        return PhoneBlockInfo("E_ADVERTISING", 5, 0, False, False, None, None, 90, True)

    coordinator.async_identify_caller = slow_reverse
    coordinator.async_check_phoneblock = spam
    events = async_capture_events(hass, EVENT_CALL)
    sensor = entity_id(hass, entry, "call_monitor")

    monitor.async_handle_line(line("24.10.26 10:00:00;RING;7;0301234567;0301111;SIP0;"))
    await hass.async_block_till_done()

    # Ringing is visible while the lookups are still running.
    assert hass.states.get(sensor).state == "ringing"
    assert hass.states.get(sensor).attributes.get("reverse_name") is None
    assert [event.data["enriched"] for event in events] == [False]

    gate.set()
    await wait_for(lambda: len(events) == 2)
    await hass.async_block_till_done()

    state = hass.states.get(sensor)
    assert state.state == "ringing"
    assert state.attributes["reverse_name"] == "Teleshop"
    assert state.attributes["is_spam"] is True
    assert events[1].data["enriched"] is True
    assert events[1].data["reverse_name"] == "Teleshop"
    # The follow-up can be matched to its call by a string that is no number.
    assert events[0].data["call_ref"] == events[1].data["call_ref"] == f"{entry.entry_id}:7"
    assert events[1].data["lookup_pending"] is False
    assert "Anrufer näher bestimmt" in _describe_call(events[1])["message"]


async def test_known_contact_needs_no_online_lookup(hass: HomeAssistant, fake_monitor) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    entry, monitor = await setup_monitor(hass, box)
    coordinator = get_coordinator(hass, entry)
    lookups = []

    async def record(number):
        lookups.append(number)

    coordinator.async_identify_caller = record
    coordinator.async_check_phoneblock = record
    monitor.async_handle_line(line("24.10.26 10:00:00;RING;7;030123456;0301111;SIP0;"))
    await hass.async_block_till_done()

    state = hass.states.get(entity_id(hass, entry, "call_monitor"))
    assert state.attributes["from_name"] == "Anna"
    assert lookups == []


async def test_simultaneous_calls_are_tracked_per_connection(
    hass: HomeAssistant, fake_monitor
) -> None:
    entry, monitor = await setup_monitor(hass)
    sensor = entity_id(hass, entry, "call_monitor")

    monitor.async_handle_line(line("24.10.26 10:00:00;RING;1;0301;0300;SIP0;"))
    monitor.async_handle_line(line("24.10.26 10:00:02;RING;2;0302;0300;SIP0;"))
    monitor.async_handle_line(line("24.10.26 10:00:03;CONNECT;2;1;0302;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "talking"
    assert hass.states.get(sensor).attributes["with"] == "0302"

    # The talking call ends, but the other one is still ringing.
    monitor.async_handle_line(line("24.10.26 10:00:30;DISCONNECT;2;27;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "ringing"
    assert hass.states.get(sensor).attributes["from"] == "0301"

    monitor.async_handle_line(line("24.10.26 10:00:40;DISCONNECT;1;0;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "idle"


async def test_idle_state_keeps_a_call_summary(hass: HomeAssistant, fake_monitor) -> None:
    box = FakeBox(phonebooks=[make_phonebook(("Anna", "030123456"))])
    entry, monitor = await setup_monitor(hass, box)
    sensor = entity_id(hass, entry, "call_monitor")

    monitor.async_handle_line(line("24.10.26 10:00:00;RING;7;030123456;0301111;SIP0;"))
    monitor.async_handle_line(line("24.10.26 10:00:05;CONNECT;7;1;030123456;"))
    monitor.async_handle_line(line("24.10.26 10:01:10;DISCONNECT;7;65;"))
    await hass.async_block_till_done()

    attributes = hass.states.get(sensor).attributes
    assert hass.states.get(sensor).state == "idle"
    assert attributes["duration_formatted"] == "1:05"
    assert attributes["ring_duration_formatted"] == "0:05"
    assert attributes["with_name"] == "Anna"
    assert attributes["started"] == "2026-10-24T10:00:05"


async def test_lines_from_the_socket_reach_the_entities(
    hass: HomeAssistant, fake_monitor
) -> None:
    entry, monitor = await setup_monitor(hass)
    sensor = entity_id(hass, entry, "call_monitor")
    fake_monitor.instances[-1].queue.put("24.10.26 10:00:00;RING;7;0301234567;0301111;SIP0;")
    await wait_for(lambda: hass.states.get(sensor).state == "ringing")


async def test_other_entities_follow_the_call(hass: HomeAssistant, fake_monitor) -> None:
    box = FakeBox(tams=[make_tam([make_message(1)])])
    entry, monitor = await setup_monitor(hass, box)

    ringing = entity_id(hass, entry, "ringing", "binary_sensor")
    unread = entity_id(hass, entry, "unread_messages", "binary_sensor")
    call_event = entity_id(hass, entry, "call_event", "event")
    assert hass.states.get(ringing).state == "off"
    assert hass.states.get(unread).state == "on"
    assert hass.states.get(unread).attributes["count"] == 1

    monitor.async_handle_line(line("24.10.26 10:00:00;RING;7;0301234567;0301111;SIP0;"))
    await hass.async_block_till_done()
    assert hass.states.get(ringing).state == "on"
    assert hass.states.get(ringing).attributes["number"] == "0301234567"
    assert hass.states.get(call_event).attributes["event_type"] == "ringing"
    assert hass.states.get(call_event).attributes["number"] == "0301234567"

    monitor.async_handle_line(line("24.10.26 10:00:10;DISCONNECT;7;0;"))
    await hass.async_block_till_done()
    assert hass.states.get(ringing).state == "off"
    assert hass.states.get(call_event).attributes["event_type"] == "ended"


async def test_refused_connection_is_retried(hass: HomeAssistant, fake_monitor) -> None:
    fake_monitor.fail_times = 1
    entry = await setup_integration(hass, FakeBox(), {CONF_ENABLE_CALLMONITOR: True})
    monitor = entry.runtime_data.call_monitor
    await wait_for(lambda: monitor._failures == 1)
    await hass.async_block_till_done()

    sensor = entity_id(hass, entry, "call_monitor")
    assert monitor.connected is False
    assert hass.states.get(sensor).state == "unavailable"

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await wait_for(lambda: monitor.connected)
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "idle"


async def test_unreachable_call_monitor_raises_a_repair_until_it_connects(
    hass: HomeAssistant, fake_monitor
) -> None:
    from homeassistant.helpers import issue_registry as ir

    fake_monitor.fail_times = 3
    entry = await setup_integration(hass, FakeBox(), {CONF_ENABLE_CALLMONITOR: True})
    monitor = entry.runtime_data.call_monitor
    issue_id = f"callmonitor_unreachable_{entry.entry_id}"
    registry = ir.async_get(hass)

    await wait_for(lambda: monitor._failures == 1)
    assert registry.async_get_issue("fritzbox_phone", issue_id) is None  # may still be starting
    for failures, wait in ((2, 31), (3, 61)):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=wait))
        await wait_for(lambda failures=failures: monitor._failures == failures)
    issue = registry.async_get_issue("fritzbox_phone", issue_id)
    assert issue is not None
    assert issue.translation_key == "callmonitor_unreachable"
    assert issue.translation_placeholders["port"] == "1012"

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=200))
    await wait_for(lambda: monitor.connected)
    assert registry.async_get_issue("fritzbox_phone", issue_id) is None


async def test_lost_connection_is_noticed_and_retried(
    hass: HomeAssistant, fake_monitor
) -> None:
    entry, monitor = await setup_monitor(hass)
    sensor = entity_id(hass, entry, "call_monitor")

    fake_monitor.instances[-1].alive = False  # FritzMonitor gave up
    await wait_for(lambda: not monitor.connected)
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "unavailable"

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await wait_for(lambda: monitor.connected)
    assert len(fake_monitor.instances) == 2


async def test_unload_stops_the_monitor(hass: HomeAssistant, fake_monitor) -> None:
    entry, monitor = await setup_monitor(hass)
    first = fake_monitor.instances[-1]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert first.alive is False
    assert monitor.connected is False


async def test_stopping_while_connecting_leaves_nothing_behind(
    hass: HomeAssistant, fake_monitor
) -> None:
    import threading

    gate = threading.Event()
    fake_monitor.start_gate = gate
    entry = await setup_integration(hass, FakeBox(), {CONF_ENABLE_CALLMONITOR: True})
    monitor = entry.runtime_data.call_monitor
    await wait_for(lambda: len(fake_monitor.instances) == 1)  # start() is blocked

    stopping = hass.async_create_task(monitor.async_stop())
    gate.set()  # the connection attempt now completes after the stop request
    await stopping
    await hass.async_block_till_done()
    await wait_for(lambda: not fake_monitor.instances[0].alive)

    assert monitor.connected is False
    assert monitor._retry_cancel is None
    assert monitor._reader is None or not monitor._reader.is_alive()


async def test_call_lost_with_the_connection_does_not_stay_forever(
    hass: HomeAssistant, fake_monitor
) -> None:
    entry, monitor = await setup_monitor(hass)
    sensor = entity_id(hass, entry, "call_monitor")

    monitor.async_handle_line(line("24.10.26 10:00:00;RING;1;0301;0300;SIP0;"))
    monitor.async_handle_line(line("24.10.26 10:00:03;CONNECT;1;1;0301;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "talking"

    fake_monitor.instances[-1].alive = False  # the DISCONNECT is never seen
    await wait_for(lambda: not monitor.connected)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await wait_for(lambda: monitor.connected)
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "idle"


async def test_silent_reconnect_of_fritzmonitor_is_noticed(
    hass: HomeAssistant, fake_monitor
) -> None:
    """FritzMonitor reconnects on its own and keeps its thread alive; a DISCONNECT
    missed in that gap must not leave the call "talking" forever."""
    entry, monitor = await setup_monitor(hass)
    sensor = entity_id(hass, entry, "call_monitor")
    monitor.async_handle_line(line("24.10.26 10:00:00;RING;1;0301;0300;SIP0;"))
    monitor.async_handle_line(line("24.10.26 10:00:03;CONNECT;1;1;0301;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "talking"

    # FritzMonitor's thread runs the reconnect; do the same in an executor job.
    await hass.async_add_executor_job(fake_monitor.instances[-1]._reconnect_socket)
    await wait_for(lambda: monitor.connected)
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state == "idle"


async def test_failed_silent_reconnect_marks_the_monitor_disconnected(
    hass: HomeAssistant, fake_monitor
) -> None:
    entry, monitor = await setup_monitor(hass)
    fake_monitor.instances[-1].reconnect_result = None
    await hass.async_add_executor_job(fake_monitor.instances[-1]._reconnect_socket)
    await wait_for(lambda: not monitor.connected)


async def test_lookup_result_is_not_applied_to_a_reused_connection_id(
    hass: HomeAssistant, fake_monitor
) -> None:
    entry, monitor = await setup_monitor(hass)
    coordinator = get_coordinator(hass, entry)

    async def spam(number):
        return PhoneBlockInfo("E_ADVERTISING", 5, 0, False, False, None, None, 90, True)

    async def nobody(number):
        return None

    coordinator.async_check_phoneblock = spam
    coordinator.async_identify_caller = nobody
    monitor.async_handle_line(line("24.10.26 10:00:00;RING;0;0301;0300;SIP0;"))
    monitor.async_handle_line(line("24.10.26 10:00:01;DISCONNECT;0;0;"))
    monitor.async_handle_line(line("24.10.26 10:00:02;CALL;0;1;0300;0999;SIP0;"))
    await monitor._async_enrich("0", "0301")  # the old call's lookup finishes now
    assert "is_spam" not in monitor.attributes
    assert "reverse_name" not in monitor.attributes


async def test_stop_does_not_wait_for_a_stuck_monitor(hass: HomeAssistant, fake_monitor) -> None:
    import threading

    from custom_components.fritzbox_phone import callmonitor

    entry, monitor = await setup_monitor(hass)
    release = threading.Event()
    fake_monitor.instances[-1].stop = lambda: release.wait(5)  # FritzMonitor.stop() hangs
    callmonitor.STOP_TIMEOUT = 0.2
    try:
        await asyncio.wait_for(monitor.async_stop(), 3)
    finally:
        callmonitor.STOP_TIMEOUT = 10
        release.set()


async def test_a_call_names_the_phone_that_picked_up(hass: HomeAssistant, fake_monitor) -> None:
    from custom_components.fritzbox_phone.api import Phones

    box = FakeBox(
        phones=Phones(
            dial_phones=["FON1: Telefon", "FON2: Telefon"],
            dect=[{"id": "2", "name": "Mobilteil 2", "model": None, "active": True}],
            ip=[{"name": "FRITZ!App Fon", "internal_number": "620", "number": None,
                 "incoming_numbers": []}],
        )
    )
    entry, monitor = await setup_monitor(hass, box)
    sensor = entity_id(hass, entry, "call_monitor")

    monitor.async_handle_line(line("24.10.26 10:00:00;RING;1;0301;0300;SIP0;"))
    monitor.async_handle_line(line("24.10.26 10:00:03;CONNECT;1;11;0301;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).attributes["phone"] == "Mobilteil 2"

    monitor.async_handle_line(line("24.10.26 10:00:30;DISCONNECT;1;27;"))
    monitor.async_handle_line(line("24.10.26 10:01:00;CALL;2;20;620;0309999;SIP0;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).attributes["phone"] == "FRITZ!App Fon"

    monitor.async_handle_line(line("24.10.26 10:01:05;CONNECT;2;0;0309999;"))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).attributes["phone"] == "FON1: Telefon"


async def test_call_monitor_per_own_number(hass: HomeAssistant, fake_monitor) -> None:
    from homeassistant.helpers import entity_registry as er

    from .common import make_call

    box = FakeBox(
        calls=[make_call("1", called_number="0301111"), make_call("2", called_number="0302222")]
    )
    entry, monitor = await setup_monitor(hass, box, {CONF_PER_NUMBER_SENSORS: True})
    registry = er.async_get(hass)

    def ids(platform: str, base: str, number: str) -> str:
        entity = registry.async_get_entity_id(platform, "fritzbox_phone", f"{entry.entry_id}_{base}_{number}")
        assert entity is not None
        return entity

    first = ids("sensor", "call_monitor", "0301111")
    second = ids("sensor", "call_monitor", "0302222")
    ringing = ids("binary_sensor", "ringing", "0302222")

    monitor.async_handle_line(line("24.10.26 10:00:00;RING;7;030123456;0302222;SIP1;"))
    await hass.async_block_till_done()
    assert hass.states.get(first).state == "idle"
    assert hass.states.get(second).state == "ringing"
    assert hass.states.get(ringing).state == "on"

    # An outgoing call on the other number does not disturb it.
    monitor.async_handle_line(line("24.10.26 10:00:02;CALL;8;1;0301111;030999;SIP0;"))
    await hass.async_block_till_done()
    assert hass.states.get(first).state == "dialing"
    assert hass.states.get(second).state == "ringing"

    monitor.async_handle_line(line("24.10.26 10:00:09;DISCONNECT;7;0;"))
    await hass.async_block_till_done()
    assert hass.states.get(second).state == "idle"
    assert hass.states.get(second).attributes["from"] == "030123456"
    assert hass.states.get(first).state == "dialing"
