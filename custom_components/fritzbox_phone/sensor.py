"""Sensor platform for the FRITZ!Box phone integration."""
from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from typing import Any

from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.util import dt as dt_util

from .api import CallEntry, Phonebook, Tam
from .callmonitor import FritzCallMonitor
from .const import (
    CONF_CALL_HISTORY_DAYS,
    CONF_CALL_LIST_DAYS,
    CONF_CALL_LIST_MAX,
    CONF_PER_NUMBER_SENSORS,
    CONTEXT_KEY_CALL_LIST,
    CONTEXT_KEY_MISSED_CALLS,
    CONTEXT_KEY_TAM,
    DEFAULT_CALL_HISTORY_DAYS,
    DEFAULT_CALL_LIST_DAYS,
    DEFAULT_CALL_LIST_MAX,
    DEFAULT_PER_NUMBER_SENSORS,
    DOMAIN,
    MISSED_CALL_TYPE,
    OUTGOING_CALL_TYPE,
)
from .coordinator import FritzBoxPhoneCoordinator
from .runtime import FritzBoxPhoneConfigEntry
from .entity import FritzBoxPhoneEntity
from .health import STATUS_ERROR, STATUS_OK, STATUS_UNKNOWN, LookupHealth
from .payloads import call_to_dict, contact_to_dict, digits, message_to_dict, own_number, own_numbers
from .views import recording_path

_LOGGER = logging.getLogger(__name__)

# All state comes from the coordinator (or the call monitor's own socket), so
# entities never need to be throttled against each other.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: FritzBoxPhoneConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator

    entities: list[SensorEntity] = [
        FritzBoxCallListSensor(coordinator, entry),
        FritzBoxMissedCallsSensor(coordinator, entry),
        FritzBoxNewCallsSensor(coordinator, entry),
        FritzBoxNewMissedCallsSensor(coordinator, entry),
        FritzBoxCallsTodaySensor(coordinator, entry),
        FritzBoxTalkTimeTodaySensor(coordinator, entry),
        FritzBoxPhonesSensor(coordinator, entry),
    ]
    if (monitor := entry.runtime_data.call_monitor) is not None:
        entities.append(FritzBoxCallMonitorSensor(coordinator, entry, monitor))
    # Only the lookups that are switched on get a status sensor (a change of
    # the options reloads the entry).
    if coordinator.phoneblock is not None:
        entities.append(FritzBoxSpamCallsTodaySensor(coordinator, entry))
        entities.append(FritzBoxSpamCallsTotalSensor(coordinator, entry))
        entities.append(
            FritzBoxLookupStatusSensor(
                coordinator, entry, "phoneblock_status", coordinator.phoneblock.health
            )
        )
    if coordinator.tellows is not None:
        entities.append(
            FritzBoxLookupStatusSensor(
                coordinator, entry, "reverse_lookup_status", coordinator.tellows.health
            )
        )
    async_add_entities(entities)

    # Phonebooks and answering machines are discovered, not fixed at setup:
    # one that appears later (a new phonebook, a freshly configured
    # answering machine) gets its entities without a reload. One that
    # disappears stays as an unavailable entity, which the user can delete
    # in the UI - removing it automatically could drop its history over a
    # box that merely hiccuped.
    known_phonebooks: set[int] = set()
    known_tams: set[int] = set()
    known_numbers: set[str] = set()
    blocked_added = False

    @callback
    def _async_add_new_entities() -> None:
        nonlocal blocked_added
        new: list[SensorEntity] = []
        for phonebook in coordinator.data.phonebooks:
            if phonebook.id not in known_phonebooks:
                known_phonebooks.add(phonebook.id)
                new.append(FritzBoxPhonebookSensor(coordinator, entry, phonebook.id))
        for tam in coordinator.data.tams:
            if tam.index not in known_tams:
                known_tams.add(tam.index)
                new.append(FritzBoxTamSensor(coordinator, entry, tam.index))
        # One set of sensors per own number, found in the calls themselves
        # (the box offers no list of its numbers over the call list). Only
        # worth it with more than one number; a number that has shown up
        # once keeps its sensors.
        numbers = own_numbers(coordinator.data.calls)
        if len(numbers) > 1 or known_numbers:
            for key, number in numbers.items():
                if key not in known_numbers:
                    known_numbers.add(key)
                    new.append(FritzBoxOwnNumberCallListSensor(coordinator, entry, key, number))
                    if entry.options.get(CONF_PER_NUMBER_SENSORS, DEFAULT_PER_NUMBER_SENSORS):
                        new.extend(
                            cls(coordinator, entry, key, number)
                            for cls in _per_number_classes(coordinator, entry)
                        )
        if not blocked_added and coordinator.data.blocked is not None:
            blocked_added = True
            new.append(FritzBoxBlockedNumbersSensor(coordinator, entry))
        if new:
            async_add_entities(new)

    _async_add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_entities))


# Kept under its old name for code that imported it from here.
_call_to_dict = call_to_dict


class _OwnNumberMixin:
    """Narrows a call sensor to the calls of one of the box's own numbers.

    Goes in front of the sensor it narrows; the sensor then counts only
    what `_source_calls` hands it.
    """

    _unique_base = ""

    def __init__(
        self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry, key: str, number: str
    ) -> None:
        super().__init__(coordinator, entry)
        self._key = key
        self._number = number
        self._attr_unique_id = f"{entry.entry_id}_{self._unique_base}_{key}"

    @property
    def translation_placeholders(self) -> dict[str, str]:
        return {"number": self._number}

    @property
    def _source_calls(self) -> list[CallEntry]:
        return [
            call
            for call in self.coordinator.data.calls
            if digits(own_number(call_to_dict(call)) or "") == self._key
        ]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"own_number": self._number, **(super().extra_state_attributes or {})}


class FritzBoxCallListSensor(FritzBoxPhoneEntity, SensorEntity):
    """All calls currently in the FRITZ!Box call list (bounded by options)."""

    _attr_translation_key = "call_list"
    # Whole lists in attributes outgrow the recorder's per-state size
    # limit and would be dropped there anyway; the logbook events keep
    # the history of what happened.
    _unrecorded_attributes = frozenset({"calls"})
    _context_key = CONTEXT_KEY_CALL_LIST

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_call_list"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.calls)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        options = self._entry.options
        return {
            "calls": [call_to_dict(call) for call in self.coordinator.data.calls],
            # The window the box was asked for, so a dashboard can name it.
            "call_list_days": options.get(CONF_CALL_LIST_DAYS, DEFAULT_CALL_LIST_DAYS),
            "call_list_max": options.get(CONF_CALL_LIST_MAX, DEFAULT_CALL_LIST_MAX),
            "call_history_days": options.get(CONF_CALL_HISTORY_DAYS, DEFAULT_CALL_HISTORY_DAYS),
            **self._privacy_attributes,
        }


class FritzBoxOwnNumberCallListSensor(FritzBoxPhoneEntity, SensorEntity):
    """The call list narrowed to the calls of one of the box's own numbers."""

    _attr_translation_key = "call_list_number"
    _unrecorded_attributes = frozenset({"calls"})

    def __init__(
        self,
        coordinator: FritzBoxPhoneCoordinator,
        entry: ConfigEntry,
        key: str,
        number: str,
    ) -> None:
        super().__init__(coordinator, entry)
        self._key = key
        self._number = number
        self._attr_unique_id = f"{entry.entry_id}_call_list_{key}"

    @property
    def translation_placeholders(self) -> dict[str, str]:
        return {"number": self._number}

    @property
    def _calls(self) -> list[dict[str, Any]]:
        records = (call_to_dict(call) for call in self.coordinator.data.calls)
        return [r for r in records if digits(own_number(r) or "") == self._key]

    @property
    def native_value(self) -> int:
        return len(self._calls)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"own_number": self._number, "calls": self._calls, **self._privacy_attributes}


class FritzBoxBlockedNumbersSensor(FritzBoxPhoneEntity, SensorEntity):
    """The numbers on the box's call barring list."""

    _attr_translation_key = "blocked_numbers"
    _unrecorded_attributes = frozenset({"numbers", "entries"})

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_blocked_numbers"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.blocked is not None

    @property
    def native_value(self) -> int | None:
        blocked = self.coordinator.data.blocked
        return sum(len(contact.numbers) for contact in blocked) if blocked is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        blocked = self.coordinator.data.blocked or []
        return {
            "numbers": [number.number for contact in blocked for number in contact.numbers],
            "entries": [
                {
                    "uniqueid": contact.uniqueid,
                    "name": contact.name,
                    "numbers": [number.number for number in contact.numbers],
                }
                for contact in blocked
            ],
            **self._privacy_attributes,
        }


class FritzBoxMissedCallsSensor(FritzBoxPhoneEntity, SensorEntity):
    """Missed calls within the currently loaded call list."""

    _attr_translation_key = "missed_calls"
    _unrecorded_attributes = frozenset({"calls"})
    _context_key = CONTEXT_KEY_MISSED_CALLS

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_missed_calls"

    @property
    def _missed(self) -> list[CallEntry]:
        return [call for call in self._source_calls if call.type == MISSED_CALL_TYPE]

    @property
    def native_value(self) -> int:
        return len(self._missed)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"calls": [call_to_dict(call) for call in self._missed]}


class FritzBoxNewCallsSensor(FritzBoxPhoneEntity, RestoreSensor):
    """Incoming and missed calls that turned up since the list was last marked as seen.

    Marking as seen (the "Mark calls as seen" button, the service, or the
    dashboard card when it shows the list) remembers the ids of the calls
    listed at that moment; everything else on the list is new. Ids do not
    depend on the clock, so a call in the same minute as the marking still
    counts. The marker survives restarts; on the very first start nothing
    counts as new. Outgoing calls (also active ones) and calls the box
    rejected are never new.
    """

    _attr_translation_key = "new_calls"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"calls", "seen_ids"})

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_new_calls"
        self._seen_ids: set[str] | None = None
        self._seen_at: str | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            ids = last.attributes.get("seen_ids")
            if isinstance(ids, list):
                self._seen_ids = {str(call_id) for call_id in ids}
                self._seen_at = last.attributes.get("seen_at")
        if self._seen_ids is None:
            self._remember_current()
        self.coordinator.new_calls_sensors.append(self)

    async def async_will_remove_from_hass(self) -> None:
        if self in self.coordinator.new_calls_sensors:
            self.coordinator.new_calls_sensors.remove(self)
        await super().async_will_remove_from_hass()

    def _remember_current(self) -> None:
        self._seen_ids = {call.id for call in self._source_calls}
        self._seen_at = dt_util.now().isoformat(timespec="seconds")

    @callback
    def mark_seen(self) -> None:
        self._remember_current()
        self.async_write_ha_state()

    async def async_mark_calls_seen(self) -> None:
        # One marker for the person: the sibling sensor moves along.
        for sensor in list(self.coordinator.new_calls_sensors):
            sensor.mark_seen()

    @callback
    def _handle_coordinator_update(self) -> None:
        # Ids the box dropped from its list never come back: forget them.
        if self._seen_ids:
            self._seen_ids &= {call.id for call in self._source_calls}
        super()._handle_coordinator_update()

    @property
    def _new(self) -> list[CallEntry]:
        seen = self._seen_ids or set()
        return [
            call
            for call in self._source_calls
            if call.id not in seen and self._counts(call)
        ]

    def _counts(self, call: CallEntry) -> bool:
        return call.type not in _NEVER_NEW_CALL_TYPES

    @property
    def native_value(self) -> int:
        return len(self._new)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "seen_at": self._seen_at,
            "seen_ids": sorted(self._seen_ids or ()),
            "calls": [call_to_dict(call) for call in self._new],
            **self._privacy_attributes,
        }


class FritzBoxNewMissedCallsSensor(FritzBoxNewCallsSensor):
    """Only the missed calls among the new ones (a badge for what was not answered)."""

    _attr_translation_key = "new_missed_calls"

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_new_missed_calls"

    def _counts(self, call: CallEntry) -> bool:
        return call.type == MISSED_CALL_TYPE


# Outgoing, active outgoing and rejected calls: the user made or never got them.
_NEVER_NEW_CALL_TYPES = frozenset({OUTGOING_CALL_TYPE, 10, 11})
_AVM_DATE_FORMAT = "%d.%m.%y %H:%M"
_TALK_TIME_CALL_TYPES = {1, 3}  # incoming and outgoing calls that were connected


def _call_date(call: CallEntry) -> date | None:
    """The day a call list entry belongs to (the box prints "07.09.26 16:10")."""
    try:
        return datetime.strptime(call.date or "", _AVM_DATE_FORMAT).date()
    except ValueError:
        return None


def _call_minutes(call: CallEntry) -> int:
    """The call list's duration is "h:mm" (minutes rounded up) - not m:ss."""
    hours, _, minutes = (call.duration or "").partition(":")
    try:
        return int(hours) * 60 + int(minutes)
    except ValueError:
        return 0


class _TodaySensor(FritzBoxPhoneEntity, SensorEntity):
    """Statistics over the part of the call list that falls on today.

    They can only be as complete as the call list window set in the
    options (days / maximum number of entries).
    """

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_{self._attr_translation_key}"

    @property
    def _today(self) -> list[CallEntry]:
        today = dt_util.now().date()
        return [call for call in self._source_calls if _call_date(call) == today]


class FritzBoxCallsTodaySensor(_TodaySensor):
    """Number of calls today, split by direction in the attributes."""

    _attr_translation_key = "calls_today"

    @property
    def native_value(self) -> int:
        return len(self._today)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        calls = self._today
        return {
            "incoming": sum(1 for call in calls if call.type == 1),
            "outgoing": sum(1 for call in calls if call.type == OUTGOING_CALL_TYPE),
            "missed": sum(1 for call in calls if call.type == MISSED_CALL_TYPE),
        }


class FritzBoxTalkTimeTodaySensor(_TodaySensor):
    """Minutes spent in connected calls today (each call rounded up by the box)."""

    _attr_translation_key = "talk_time_today"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    @property
    def native_value(self) -> int:
        return sum(
            _call_minutes(call) for call in self._today if call.type in _TALK_TIME_CALL_TYPES
        )


class FritzBoxSpamCallsTodaySensor(_TodaySensor):
    """Number of calls today that PhoneBlock rated as spam."""

    _attr_translation_key = "spam_calls_today"

    @property
    def native_value(self) -> int:
        return sum(1 for call in self._today if call.is_spam)


class FritzBoxSpamCallsTotalSensor(FritzBoxPhoneEntity, RestoreSensor):
    """Spam calls seen since the sensor exists - a counter for long-term statistics.

    The call list only holds what the box still lists, so this adds up the
    calls that newly turn up as spam. Every call on the list when Home
    Assistant starts counts as already known, whatever its rating is at
    that moment: the online lookups are not cached across restarts and may
    only deliver the rating a poll later, which must not count an old call
    as new. A call is counted once; a failed lookup that later recovers does
    not count it again.
    """

    _attr_translation_key = "spam_calls_total"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_spam_calls_total"
        self._total = 0
        # Ids that no longer count: the list at startup and calls already counted.
        self._known: set[str] | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (data := await self.async_get_last_sensor_data()) is not None:
            try:
                self._total = int(data.native_value)
            except (TypeError, ValueError):
                pass
        self._count_new()

    def _count_new(self) -> None:
        calls = self._source_calls
        current = {call.id for call in calls}
        if self._known is None:
            self._known = current
            return
        spam = {call.id for call in calls if call.is_spam}
        self._total += len(spam - self._known)
        # Ids the box dropped from its list never come back: forget them.
        self._known = (self._known | spam) & current

    @callback
    def _handle_coordinator_update(self) -> None:
        self._count_new()
        super()._handle_coordinator_update()

    @property
    def native_value(self) -> int:
        return self._total


class FritzBoxOwnNumberMissedCallsSensor(_OwnNumberMixin, FritzBoxMissedCallsSensor):
    _attr_translation_key = "missed_calls_number"
    _unique_base = "missed_calls"


class FritzBoxOwnNumberCallsTodaySensor(_OwnNumberMixin, FritzBoxCallsTodaySensor):
    _attr_translation_key = "calls_today_number"
    _unique_base = "calls_today"


class FritzBoxOwnNumberTalkTimeTodaySensor(_OwnNumberMixin, FritzBoxTalkTimeTodaySensor):
    _attr_translation_key = "talk_time_today_number"
    _unique_base = "talk_time_today"


class FritzBoxOwnNumberSpamCallsTodaySensor(_OwnNumberMixin, FritzBoxSpamCallsTodaySensor):
    _attr_translation_key = "spam_calls_today_number"
    _unique_base = "spam_calls_today"


class FritzBoxOwnNumberSpamCallsTotalSensor(_OwnNumberMixin, FritzBoxSpamCallsTotalSensor):
    _attr_translation_key = "spam_calls_total_number"
    _unique_base = "spam_calls_total"


def _per_number_classes(
    coordinator: FritzBoxPhoneCoordinator, entry: FritzBoxPhoneConfigEntry
) -> list[type[SensorEntity]]:
    """The sensors one own number gets besides its call list."""
    classes: list[type[SensorEntity]] = [
        FritzBoxOwnNumberMissedCallsSensor,
        FritzBoxOwnNumberCallsTodaySensor,
        FritzBoxOwnNumberTalkTimeTodaySensor,
    ]
    if coordinator.phoneblock is not None:
        classes += [FritzBoxOwnNumberSpamCallsTodaySensor, FritzBoxOwnNumberSpamCallsTotalSensor]
    if entry.runtime_data.call_monitor is not None:
        classes.append(FritzBoxOwnNumberCallMonitorSensor)
    return classes


class FritzBoxPhonebookSensor(FritzBoxPhoneEntity, SensorEntity):
    """Number of contacts in a single FRITZ!Box phonebook, plus the full list."""

    _attr_translation_key = "phonebook"
    _unrecorded_attributes = frozenset({"contacts"})

    def __init__(
        self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry, phonebook_id: int
    ) -> None:
        super().__init__(coordinator, entry)
        self._phonebook_id = phonebook_id
        self._attr_unique_id = f"{entry.entry_id}_phonebook_{phonebook_id}"

    @property
    def _phonebook(self) -> Phonebook | None:
        return next(
            (pb for pb in self.coordinator.data.phonebooks if pb.id == self._phonebook_id),
            None,
        )

    @property
    def available(self) -> bool:
        return super().available and self._phonebook is not None

    @property
    def translation_placeholders(self) -> dict[str, str]:
        phonebook = self._phonebook
        return {"name": phonebook.name if phonebook else str(self._phonebook_id)}

    @property
    def native_value(self) -> int | None:
        phonebook = self._phonebook
        return len(phonebook.contacts) if phonebook else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        phonebook = self._phonebook
        if phonebook is None:
            return {}
        return {
            "phonebook_id": phonebook.id,
            "contacts": [contact_to_dict(contact) for contact in phonebook.contacts],
            **self._privacy_attributes,
        }


class FritzBoxTamSensor(FritzBoxPhoneEntity, SensorEntity):
    """New-message count and message list of a single answering machine."""

    _attr_translation_key = "answering_machine"
    _unrecorded_attributes = frozenset({"messages"})

    def __init__(
        self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry, tam_index: int
    ) -> None:
        super().__init__(coordinator, entry)
        self._tam_index = tam_index
        self._context_key = CONTEXT_KEY_TAM.format(tam_index)
        self._attr_unique_id = f"{entry.entry_id}_tam_{tam_index}"

    @property
    def _tam(self) -> Tam | None:
        return self.coordinator.get_tam(self._tam_index)

    @property
    def available(self) -> bool:
        return super().available and self._tam is not None

    @property
    def translation_placeholders(self) -> dict[str, str]:
        tam = self._tam
        return {"name": tam.name if tam else str(self._tam_index)}

    @property
    def native_value(self) -> int | None:
        tam = self._tam
        if tam is None:
            return None
        return sum(1 for message in tam.messages if message.new)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        tam = self._tam
        if tam is None:
            return {}
        return {
            "tam_index": self._tam_index,
            "enabled": tam.enabled,
            "mode": tam.mode,
            "ring_seconds": tam.ring_seconds,
            "phone_numbers": tam.phone_numbers,
            "stick": tam.stick,
            "running": tam.running,
            "capacity_minutes_remaining": tam.capacity_minutes,
            "total_messages": len(tam.messages),
            **self._privacy_attributes,
            "messages": [
                message_to_dict(
                    self._entry.entry_id,
                    self._tam_index,
                    message,
                    self.coordinator.message_key(message),
                )
                for message in tam.messages
            ],
        }

    async def async_mark_message_read(
        self, message_index: int, read: bool = True, message_key: str | None = None
    ) -> None:
        await self._async_box_call(
            self.coordinator.mark_message, self._tam_index, message_index, read, message_key
        )
        await self.coordinator.async_request_refresh()

    async def async_delete_message(
        self, message_index: int, message_key: str | None = None
    ) -> None:
        await self._async_box_call(
            self.coordinator.delete_message, self._tam_index, message_index, message_key
        )
        await self.coordinator.async_request_refresh()

    async def async_play_message(
        self, message_index: int, media_player: str, message_key: str | None = None
    ) -> None:
        tam = self._tam
        message = next(
            (m for m in (tam.messages if tam else []) if m.index == message_index), None
        )
        if message is None or not message.download_url:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="message_not_playable",
                translation_placeholders={"index": str(message_index)},
            )
        # The key makes the recording view refuse the request if the box has
        # renumbered its messages in the meantime.
        path = recording_path(
            self._entry.entry_id,
            self._tam_index,
            message.index,
            message_key or self.coordinator.message_key(message),
        )
        try:
            base = get_url(self.hass, allow_external=False)
        except NoURLAvailableError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="no_internal_url"
            ) from err
        # A signed address, as the speaker has no Home Assistant login.
        url = base + async_sign_path(self.hass, path, timedelta(minutes=10))
        await self.hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": media_player,
                "media_content_id": url,
                "media_content_type": "music",
            },
            blocking=True,
            context=self._context,
        )


class FritzBoxLookupStatusSensor(FritzBoxPhoneEntity, SensorEntity):
    """Whether an online lookup (PhoneBlock, Tellows) is answering.

    The lookups swallow their errors so a poll never fails because of them;
    this makes a dead service visible - e.g. rejected PhoneBlock credentials
    that would otherwise look like "no spam found". Refreshed with every
    poll. Carries no numbers: only counts, a time and the kind of error.
    """

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [STATUS_OK, STATUS_ERROR, STATUS_UNKNOWN]
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    # A failing lookup also raises a repair issue and a log warning, so the
    # sensor is opt-in; entries that already have it keep it enabled.
    _attr_entity_registry_enabled_default = False

    def __init__(
        self,
        coordinator: FritzBoxPhoneCoordinator,
        entry: ConfigEntry,
        key: str,
        health: LookupHealth,
    ) -> None:
        super().__init__(coordinator, entry)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._health = health

    @property
    def native_value(self) -> str:
        return self._health.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self._health.as_dict()
        data.pop("status")
        return data


class FritzBoxCallMonitorSensor(FritzBoxPhoneEntity, SensorEntity):
    """Live call state via the FRITZ!Box CallMonitor protocol (port 1012).

    Unlike the other sensors this does not depend on the polling
    coordinator: the FritzCallMonitor it shows keeps its own persistent
    socket connection and pushes state changes the instant the box reports
    them (ringing/dialing/talking/idle), same as Home Assistant core's
    fritzbox_callmonitor integration - but reusing this integration's own
    phonebook data for caller-ID lookup instead of a separate config entry.
    """

    _attr_translation_key = "call_monitor"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["idle", "ringing", "dialing", "talking"]

    def __init__(
        self,
        coordinator: FritzBoxPhoneCoordinator,
        entry: ConfigEntry,
        monitor: FritzCallMonitor,
    ) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_call_monitor"
        self._monitor = monitor

    @property
    def available(self) -> bool:
        # Independent of the TR-064 polling coordinator - what matters is
        # whether the monitor's own socket to the box is up.
        return self._monitor.connected

    @property
    def native_value(self) -> str:
        return self._monitor.state

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._monitor.attributes

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._monitor.async_add_listener(self._handle_monitor_update))

    @callback
    def _handle_monitor_update(self, context: Context | None) -> None:
        """Write the new state under the Context of the call event.

        Sharing the Context is what lets the logbook explain the state
        change ("Was ist passiert") with the message logbook.py builds
        from the event - a state written without it shows up as
        "Für diese Aktivität wurde kein Grund festgehalten".
        """
        if context is not None:
            self.async_set_context(context)
        self.async_write_ha_state()


class FritzBoxOwnNumberCallMonitorSensor(FritzBoxCallMonitorSensor):
    """The call monitor narrowed to the calls on one of the box's own numbers."""

    _attr_translation_key = "call_monitor_number"

    def __init__(
        self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry, key: str, number: str
    ) -> None:
        super().__init__(coordinator, entry, entry.runtime_data.call_monitor)
        self._key = key
        self._number = number
        self._attr_unique_id = f"{entry.entry_id}_call_monitor_{key}"

    @property
    def translation_placeholders(self) -> dict[str, str]:
        return {"number": self._number}

    @property
    def native_value(self) -> str:
        return self._monitor.view_for(self._key)[0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"own_number": self._number, **self._monitor.view_for(self._key)[1]}


class FritzBoxPhonesSensor(FritzBoxPhoneEntity, SensorEntity):
    """The telephones of the box; its attributes name what `dial` can ring."""

    _attr_translation_key = "phones"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: FritzBoxPhoneCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_phones"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.phones is not None

    @property
    def native_value(self) -> int | None:
        phones = self.coordinator.data.phones
        return len(phones.dial_phones) if phones else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        phones = self.coordinator.data.phones
        if phones is None:
            return {}
        return {
            "dial_phones": phones.dial_phones,
            "dial_phone": phones.dial_phone,
            "dect": phones.dect,
            "ip": phones.ip,
            **self._privacy_attributes,
        }
