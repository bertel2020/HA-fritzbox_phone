"""The shipped blueprints load and do what they say."""
from __future__ import annotations

import asyncio
from pathlib import Path
import shutil

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_capture_events, async_mock_service

BLUEPRINTS = Path(__file__).parent.parent / "blueprints" / "automation" / "fritzbox_phone"


@pytest.fixture
def installed(hass: HomeAssistant):
    target = Path(hass.config.path("blueprints", "automation", "fritzbox_phone"))
    target.mkdir(parents=True, exist_ok=True)
    for blueprint in BLUEPRINTS.glob("*.yaml"):
        shutil.copy(blueprint, target / blueprint.name)


async def _automation(hass: HomeAssistant, name: str, inputs: dict) -> None:
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {"path": f"fritzbox_phone/{name}.yaml", "input": inputs}
            }
        },
    )
    await hass.async_block_till_done()


async def test_missed_call_blueprint(hass: HomeAssistant, installed) -> None:
    await _automation(
        hass,
        "notify_missed_call",
        {
            "notify": [
                {
                    "event": "test_missed",
                    "event_data": {"text": "{{ caller }} {{ place }} spam={{ is_spam }}"},
                }
            ]
        },
    )
    seen = async_capture_events(hass, "test_missed")

    hass.bus.async_fire(
        "fritzbox_phone_missed_call",
        {
            "added": [
                {"name": "Anna", "number": "030", "area_name": "Berlin", "is_spam": False},
                {"name": None, "number": "0900", "area_name": None, "is_spam": True},
            ],
            "added_count": 2,
            "removed": 0,
        },
    )
    await hass.async_block_till_done()

    # The spam call is skipped by default.
    assert [event.data["text"] for event in seen] == ["Anna (Berlin) spam=False"]


async def test_missed_call_blueprint_ignores_pure_removals(hass: HomeAssistant, installed) -> None:
    await _automation(
        hass, "notify_missed_call", {"notify": [{"event": "test_missed"}]}
    )
    seen = async_capture_events(hass, "test_missed")
    hass.bus.async_fire("fritzbox_phone_missed_call", {"added": [], "added_count": 0, "removed": 1})
    await hass.async_block_till_done()
    assert seen == []


async def test_spam_alert_blueprint(hass: HomeAssistant, installed) -> None:
    await _automation(
        hass,
        "spam_call_alert",
        {
            "action_on_spam": [
                {
                    "event": "test_spam",
                    "event_data": {"text": "{{ number }}|{{ name }}|{{ confidence }}"},
                }
            ],
            "min_confidence": 60,
        },
    )
    seen = async_capture_events(hass, "test_spam")

    def ring(**data):
        hass.bus.async_fire(
            "fritzbox_phone_call", {"call_state": "ringing", "is_spam": True, **data}
        )

    ring(number="0900", name=None, reverse_name="Teleshop", spam_confidence=90)
    ring(number="0901", name=None, spam_confidence=40)  # below the threshold
    hass.bus.async_fire("fritzbox_phone_call", {"call_state": "ringing", "is_spam": False})
    await hass.async_block_till_done()

    assert [event.data["text"] for event in seen] == ["0900|Teleshop|90"]


async def test_ringing_blueprint_runs_once_per_call(hass: HomeAssistant, installed) -> None:
    await _automation(
        hass,
        "notify_ringing",
        {
            "action_on_ring": [
                {
                    "event": "test_ring",
                    "event_data": {"text": "{{ caller }}|{{ is_vip }}|{{ is_spam }}"},
                }
            ]
        },
    )
    seen = async_capture_events(hass, "test_ring")

    hass.bus.async_fire(
        "fritzbox_phone_call",
        {"call_state": "ringing", "number": "030", "name": "Anna", "vip": True, "enriched": False},
    )
    # The follow-up with the lookup results must not trigger a second run.
    hass.bus.async_fire(
        "fritzbox_phone_call",
        {"call_state": "ringing", "number": "030", "name": "Anna", "enriched": True},
    )
    hass.bus.async_fire("fritzbox_phone_call", {"call_state": "talking", "number": "030"})
    await hass.async_block_till_done()

    assert [event.data["text"] for event in seen] == ["Anna|True|False"]


async def test_ringing_blueprint_pauses_players_and_can_skip_spam(
    hass: HomeAssistant, installed
) -> None:
    paused = async_mock_service(hass, "media_player", "media_pause")
    await _automation(
        hass,
        "notify_ringing",
        {"pause_players": ["media_player.tv"], "ignore_spam": True},
    )
    hass.bus.async_fire("fritzbox_phone_call", {"call_state": "ringing", "number": "030"})
    hass.bus.async_fire(
        "fritzbox_phone_call", {"call_state": "ringing", "number": "0900", "is_spam": True}
    )
    await hass.async_block_till_done()

    assert len(paused) == 1
    assert paused[0].data["entity_id"] == ["media_player.tv"]


async def test_vip_blueprint_only_reacts_to_vips(hass: HomeAssistant, installed) -> None:
    await _automation(
        hass,
        "vip_call",
        {"action_on_vip": [{"event": "test_vip", "event_data": {"text": "{{ caller }}"}}]},
    )
    seen = async_capture_events(hass, "test_vip")

    hass.bus.async_fire(
        "fritzbox_phone_call", {"call_state": "ringing", "number": "1", "name": "Mama", "vip": True}
    )
    hass.bus.async_fire("fritzbox_phone_call", {"call_state": "ringing", "number": "2", "vip": False})
    await hass.async_block_till_done()

    assert [event.data["text"] for event in seen] == ["Mama"]


async def test_tam_message_blueprint(hass: HomeAssistant, installed) -> None:
    await _automation(
        hass,
        "notify_tam_message",
        {
            "notify": [
                {
                    "event": "test_tam",
                    "event_data": {"text": "{{ caller }} {{ place }} {{ duration }} {{ tam_name }}"},
                }
            ]
        },
    )
    seen = async_capture_events(hass, "test_tam")

    hass.bus.async_fire(
        "fritzbox_phone_tam_message",
        {
            "tam_index": 0,
            "tam_name": "AB",
            "added": [
                {"name": "Anna", "number": "030", "area_name": "Berlin", "duration": "1:05", "duration_text": "1 Std. 5 Min.", "is_spam": False},
                {"name": None, "number": "0900", "area_name": None, "duration": "0:05", "is_spam": True},
                {"name": "Bert", "number": "031", "area_name": None, "duration": "0:01", "duration_text": "< 1 Min.", "is_spam": False},
            ],
            "added_count": 2,
            "removed": 0,
        },
    )
    hass.bus.async_fire(
        "fritzbox_phone_tam_message",
        {"tam_index": 0, "tam_name": "AB", "added": [], "added_count": 0, "removed": 1},
    )
    await hass.async_block_till_done()

    assert [event.data["text"] for event in seen] == ["Anna (Berlin) 1 Std. 5 Min. AB", "Bert  < 1 Min. AB"]


async def test_ringing_blueprint_waits_for_the_spam_verdict(hass: HomeAssistant, installed) -> None:
    """The first ringing event never carries the verdict: ignore_spam waits for the follow-up."""
    await _automation(hass, "notify_ringing", {
        "action_on_ring": [{"event": "test_ring", "event_data": {"text": "{{ caller }}"}}],
        "ignore_spam": True,
    })
    seen = async_capture_events(hass, "test_ring")

    async def call(number: str, ref: str, follow_up: dict) -> None:
        # (No block_till_done between the two: the run waits for the follow-up.)
        hass.bus.async_fire(
            "fritzbox_phone_call",
            {"call_state": "ringing", "number": number, "call_ref": ref, "lookup_pending": True},
        )
        await asyncio.sleep(0.05)
        hass.bus.async_fire(
            "fritzbox_phone_call",
            {"call_state": "ringing", "number": number, "call_ref": ref, "enriched": True, **follow_up},
        )
        await hass.async_block_till_done()

    # Numbers a template would read as numbers must match as well.
    for number in ("0900", "+4971112345", "123456"):
        await call(number, f"e:{number}", {"is_spam": True})
    assert seen == []

    # An unknown number the lookup names and clears: the action runs, with the name.
    await call("0711", "e:0711", {"reverse_name": "Pizza"})
    assert [event.data["text"] for event in seen] == ["Pizza"]


async def test_ringing_blueprint_does_not_wait_without_a_lookup(
    hass: HomeAssistant, installed
) -> None:
    await _automation(hass, "notify_ringing", {
        "action_on_ring": [{"event": "test_ring", "event_data": {"text": "{{ caller }}"}}],
        "ignore_spam": True,
    })
    seen = async_capture_events(hass, "test_ring")
    # No lookup is under way (off, or the box knows the caller): no waiting.
    hass.bus.async_fire(
        "fritzbox_phone_call",
        {"call_state": "ringing", "number": "030", "call_ref": "e:1", "lookup_pending": False},
    )
    await hass.async_block_till_done()
    assert len(seen) == 1
