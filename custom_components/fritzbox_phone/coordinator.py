"""DataUpdateCoordinator for the FRITZ!Box phone integration."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import timedelta
import asyncio
import logging
import re
import time
from typing import Any
from xml.etree import ElementTree as ET

from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
    FritzSecurityError,
)
import phonenumbers
import requests
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    phone_for_extension,
    CallEntry,
    AlarmClock,
    UNSUPPORTED_ERRORS,
    Deflection,
    Phones,
    VoipLine,
    FritzBoxPhoneClient,
    Phonebook,
    PhonebookContact,
    Tam,
    TamMessage,
    path_key,
    redact,
)
from .cache import LookupCache
from .callmonitor import normalize_number
from .geocoding import describe_number
from .health import describe_error
from .history import CallHistory
from .payloads import call_record, spoken_duration
from .phone_numbers import normalize as normalize_phone_number
from .const import (
    CONF_CALL_LIST_DAYS,
    CONF_CALL_LIST_MAX,
    CONF_HIDDEN_PHONES,
    CONF_PHONEBLOCK_ENABLED,
    CONF_PHONEBLOCK_PASSWORD,
    CONF_PHONEBLOCK_THRESHOLD,
    CONF_PHONEBLOCK_USERNAME,
    CONF_PREFIXES,
    CONF_REVERSE_LOOKUP_ENABLED,
    CONF_SCAN_INTERVAL,
    CONTEXT_KEY_CALL_LIST,
    CONTEXT_KEY_MISSED_CALLS,
    CONTEXT_KEY_TAM,
    MAX_PARALLEL_RECORDINGS,
    DEFAULT_CALL_LIST_DAYS,
    DEFAULT_CALL_LIST_MAX,
    DEFAULT_COUNTRY_PREFIX,
    DEFAULT_PHONEBLOCK_ENABLED,
    DEFAULT_PHONEBLOCK_THRESHOLD,
    DEFAULT_REVERSE_LOOKUP_ENABLED,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_CALL_LIST_CHANGED,
    EVENT_MISSED_CALL,
    EVENT_TAM_MESSAGE,
    MISSED_CALL_TYPE,
    OUTGOING_CALL_TYPE,
    PHONEBOOK_REFRESH_INTERVAL,
)
from .phoneblock import PhoneBlockClient, PhoneBlockInfo
from .views import key_digest
from .tellows import TellowsClient, TellowsInfo

_LOGGER = logging.getLogger(__name__)

LOOKUP_STORAGE_VERSION = 1
LOOKUP_SAVE_DELAY = 60  # seconds


def lookup_storage_key(entry_id: str) -> str:
    return f"{DOMAIN}.lookups.{entry_id}"

# Upper bound on how many changed entries travel inside a single event.
# One poll cycle normally brings one or two; only a long connection gap
# can pile them up, and the recorder should not have to store (nor the
# logbook render) an unbounded list in that case.
MAX_EVENT_ENTRIES = 10

# Online lookups run concurrently, but politely.
MAX_PARALLEL_LOOKUPS = 5
# Seconds a poll waits for them. Whatever is still outstanding finishes in
# the background and is picked up from the cache by the next poll.
ENRICHMENT_BUDGET = 20
FIRST_ENRICHMENT_BUDGET = 5


PHONES_REFRESH_SECONDS = 3600


@dataclass
class FritzBoxPhoneData:
    phonebooks: list[Phonebook]
    calls: list[CallEntry]
    tams: list[Tam]
    deflections: list[Deflection] = field(default_factory=list)
    alarm_clocks: list[AlarmClock] = field(default_factory=list)
    voip_lines: list[VoipLine] = field(default_factory=list)
    phones: Phones | None = None
    # The call barring list; None when the box does not offer it.
    blocked: list[PhonebookContact] | None = None


class FritzBoxPhoneCoordinator(DataUpdateCoordinator[FritzBoxPhoneData]):
    """Polls phonebooks, call list and answering machine(s)."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: FritzBoxPhoneClient
    ) -> None:
        self.client = client
        self.entry = entry
        # Needed by the lookup clients below, which run before the base
        # class has stored it.
        self.hass = hass
        # Recording downloads wait here instead of piling up on executor
        # threads (the box answers one request at a time anyway).
        self.recording_slots = asyncio.Semaphore(MAX_PARALLEL_RECORDINGS)
        # What the online lookups found survives a restart (see
        # async_load_lookups), so the first poll after it is not blind.
        self._lookup_store: Store[dict[str, Any]] = Store(
            hass, LOOKUP_STORAGE_VERSION, lookup_storage_key(entry.entry_id), private=True
        )
        self._phoneblock_cache: LookupCache[PhoneBlockInfo] = LookupCache()
        self._tellows_cache: LookupCache[TellowsInfo] = LookupCache()
        for cache in (self._phoneblock_cache, self._tellows_cache):
            cache.on_change = self._schedule_lookup_save
        self.phoneblock = self._build_phoneblock_client()
        self.tellows = self._build_tellows_client()
        self._own_area_code: str | None = None
        self._own_area_code_fetched = False
        # Phonebooks are re-downloaded only every PHONEBOOK_REFRESH_INTERVAL
        # seconds; the number -> contact indexes are rebuilt with them.
        self._phonebooks: list[Phonebook] | None = None
        self._phonebooks_fetched = 0.0
        self._deflections: list[Deflection] = []
        self._alarm_clocks: list[AlarmClock] = []
        self._blocked: list[PhonebookContact] | None = None
        self._blocked_fetched = 0.0
        self._voip_lines: list[VoipLine] = []
        self._phones: Phones | None = None
        self._phones_read_at = 0.0
        # Phones the user hid in the options (e.g. FON sockets with nothing
        # plugged in) and everything the box offers, hidden or not.
        self.hidden_phones: frozenset[str] = frozenset(entry.options.get(CONF_HIDDEN_PHONES) or [])
        self.all_dial_phones: list[str] = []
        # Secondary reads that failed and were already reported.
        self._read_warned: set[str] = set()
        self._contacts_by_number: dict[str, tuple[str, bool]] = {}
        self._contacts_by_digits: dict[str, tuple[str, bool]] = {}
        # Change detection for the logbook events. `None` means "no poll
        # yet": the first cycle only records the baseline, otherwise every
        # restart would report the whole call list as brand new.
        self._known_call_ids: set[str] | None = None
        self._known_missed_ids: set[str] | None = None
        # The "new calls" sensors while they exist; the button moves all their markers.
        self.new_calls_sensors: list[Any] = []
        self._known_new_messages: dict[int, set[str]] | None = None
        self._pending_contexts: dict[str, Context] = {}
        # The opt-in call history (history.py); set up by async_setup_entry.
        self.history: CallHistory | None = None
        scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )

    def _prefixes(self) -> list[str]:
        raw = self.entry.options.get(CONF_PREFIXES, "")
        return [p.strip() for p in raw.split(",") if p.strip()]

    def _country_prefix(self) -> str:
        """Dial prefix of the country the box is in (e.g. "+49").

        The optional `prefixes` setting wins; without it the country
        configured in Home Assistant decides.
        """
        prefixes = self._prefixes()
        if prefixes:
            return prefixes[0]
        country = self.hass.config.country
        if country:
            code = phonenumbers.country_code_for_region(country)
            if code:
                return f"+{code}"
        return DEFAULT_COUNTRY_PREFIX

    def _region_code(self) -> str:
        """ISO region code (e.g. "DE") derived from the configured country
        prefix, for offline number geocoding."""
        digits = self._country_prefix().lstrip("+")
        try:
            return phonenumbers.region_code_for_country_code(int(digits)) or "DE"
        except (ValueError, TypeError):
            return "DE"

    def normalize_number(self, number: str | None) -> str | None:
        """Canonical (E.164) form of a number as the box reports it."""
        return normalize_phone_number(
            number, self._region_code(), self._country_prefix(), self._get_own_area_code()
        )

    def _load_own_area_code(self) -> None:
        """Fetch the box's own area code once (see
        FritzBoxPhoneClient.get_own_area_code - this never changes without a
        manual reconfiguration of the box, so no point asking again every
        poll cycle). Blocking: only for the executor (the poll)."""
        if not self._own_area_code_fetched:
            self._own_area_code = self.client.get_own_area_code()
            self._own_area_code_fetched = True

    def _get_own_area_code(self) -> str | None:
        """The cached area code; never talks to the box, so it is safe in the
        event loop. None until the first poll has loaded it."""
        return self._own_area_code

    def _build_phoneblock_client(self) -> PhoneBlockClient | None:
        options = self.entry.options
        if not options.get(CONF_PHONEBLOCK_ENABLED, DEFAULT_PHONEBLOCK_ENABLED):
            return None
        username = options.get(CONF_PHONEBLOCK_USERNAME)
        password = options.get(CONF_PHONEBLOCK_PASSWORD)
        if not username or not password:
            _LOGGER.warning(
                "PhoneBlock aktiviert, aber Benutzername/Kennwort fehlen - "
                "Spam-Abgleich wird übersprungen."
            )
            return None
        threshold = options.get(CONF_PHONEBLOCK_THRESHOLD, DEFAULT_PHONEBLOCK_THRESHOLD)
        return PhoneBlockClient(
            session=async_get_clientsession(self.hass),
            username=username,
            password=password,
            country_prefix=self._country_prefix(),
            spam_threshold=threshold,
            cache=self._phoneblock_cache,
        )

    def _build_tellows_client(self) -> TellowsClient | None:
        options = self.entry.options
        if not options.get(CONF_REVERSE_LOOKUP_ENABLED, DEFAULT_REVERSE_LOOKUP_ENABLED):
            return None
        # No account/credentials needed - Tellows' /basic/num API is public.
        return TellowsClient(session=async_get_clientsession(self.hass), cache=self._tellows_cache)

    async def _async_update_data(self) -> FritzBoxPhoneData:
        try:
            data = await self.hass.async_add_executor_job(self._update)
        except (FritzAuthorizationError, FritzSecurityError) as err:
            raise ConfigEntryAuthFailed(redact(err)) from err
        except (
            FritzConnectionException,
            requests.RequestException,
            ET.ParseError,
            ValueError,
            OSError,
        ) as err:
            # Keeping the previous data (UpdateFailed) matters: a failed
            # poll must never look like an empty call list, or the change
            # detection below would report every call as removed and then
            # as new again.
            raise UpdateFailed(f"{type(err).__name__}: {redact(err)}") from err
        await self._async_enrich_online(data)
        if self.history is not None:
            self.history.async_merge(call_record(call) for call in data.calls)
        self.async_update_repairs()
        # Fire before returning: the coordinator notifies its entities the
        # moment this returns, and they need the Contexts to already be
        # parked when they write their new state.
        self._async_report_changes(data)
        return data

    @property
    def _lookup_settings(self) -> dict[str, Any]:
        """What the stored ratings depend on; a change makes them stale."""
        options = self.entry.options
        return {
            "threshold": options.get(CONF_PHONEBLOCK_THRESHOLD, DEFAULT_PHONEBLOCK_THRESHOLD),
            "country": self._country_prefix(),
        }

    def _lookup_data(self) -> dict[str, Any]:
        return {
            "settings": self._lookup_settings,
            "phoneblock": self._phoneblock_cache.dump(asdict),
            "tellows": self._tellows_cache.dump(asdict),
        }

    @callback
    def _schedule_lookup_save(self) -> None:
        self._lookup_store.async_delay_save(self._lookup_data, LOOKUP_SAVE_DELAY)

    async def async_load_lookups(self) -> None:
        """Take back the lookup results of the last run (if still valid)."""
        data = await self._lookup_store.async_load()
        if not isinstance(data, dict):
            return
        if self.phoneblock is not None and data.get("settings") == self._lookup_settings:
            self._phoneblock_cache.load(data.get("phoneblock"), lambda raw: PhoneBlockInfo(**raw))
        if self.tellows is not None:
            self._tellows_cache.load(data.get("tellows"), lambda raw: TellowsInfo(**raw))

    async def async_save_lookups(self) -> None:
        """Write now (on unload) instead of waiting for the delayed save."""
        await self._lookup_store.async_save(self._lookup_data())

    @staticmethod
    async def async_delete_lookups(hass: HomeAssistant, entry_id: str) -> None:
        await Store(
            hass, LOOKUP_STORAGE_VERSION, lookup_storage_key(entry_id), private=True
        ).async_remove()

    @property
    def _phoneblock_issue_id(self) -> str:
        return f"phoneblock_credentials_{self.entry.entry_id}"

    @callback
    def async_update_repairs(self) -> None:
        """Raise (or clear) the repair for rejected PhoneBlock credentials.

        Only this case needs the user to act and cannot be noticed from the
        results: a rejected login looks exactly like "no spam found".
        """
        if self.phoneblock is not None and self.phoneblock.health.credentials_rejected:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._phoneblock_issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="phoneblock_credentials_rejected",
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, self._phoneblock_issue_id)

    @callback
    def async_clear_repairs(self) -> None:
        ir.async_delete_issue(self.hass, DOMAIN, self._phoneblock_issue_id)

    @callback
    def take_context(self, key: str) -> Context | None:
        """Hand out (once) the Context of the event explaining this update."""
        return self._pending_contexts.pop(key, None)

    def _event_base(self) -> dict[str, Any]:
        return {
            "config_entry_id": self.entry.entry_id,
            "host": self.entry.data[CONF_HOST],
        }

    @callback
    def _fire(self, event_type: str, context_key: str, data: dict[str, Any]) -> None:
        """Fire one logbook event and park its Context for the entity."""
        context = Context()
        self.hass.bus.async_fire(event_type, self._event_base() | data, context=context)
        self._pending_contexts[context_key] = context

    @callback
    def _async_report_changes(self, data: FritzBoxPhoneData) -> None:
        """Turn this poll's diff into events the logbook can describe."""
        self._pending_contexts.clear()
        self._report_call_list(data.calls)
        self._report_missed_calls(data.calls)
        self._report_tam_messages(data.tams)

    @callback
    def _report_call_list(self, calls: list[CallEntry]) -> None:
        current = {call.id for call in calls}
        known, self._known_call_ids = self._known_call_ids, current
        if known is None:
            return
        added = [call for call in calls if call.id not in known]
        removed = len(known - current)
        if not added and not removed:
            return
        self._fire(
            EVENT_CALL_LIST_CHANGED,
            CONTEXT_KEY_CALL_LIST,
            {
                "added": [self._call_payload(call) for call in added[:MAX_EVENT_ENTRIES]],
                "added_count": len(added),
                "removed": removed,
            },
        )

    @callback
    def _report_missed_calls(self, calls: list[CallEntry]) -> None:
        missed = [call for call in calls if call.type == MISSED_CALL_TYPE]
        current = {call.id for call in missed}
        known, self._known_missed_ids = self._known_missed_ids, current
        if known is None:
            return
        added = [call for call in missed if call.id not in known]
        removed = len(known - current)
        if not added and not removed:
            return
        self._fire(
            EVENT_MISSED_CALL,
            CONTEXT_KEY_MISSED_CALLS,
            {
                "added": [self._call_payload(call) for call in added[:MAX_EVENT_ENTRIES]],
                "added_count": len(added),
                "removed": removed,
            },
        )

    @callback
    def _report_tam_messages(self, tams: list[Tam]) -> None:
        # Keyed by timestamp and number rather than by message index: the
        # box renumbers its recordings whenever one is deleted, which
        # would otherwise look like a batch of new messages.
        current = {
            tam.index: {
                self.message_key(message) for message in tam.messages if message.new
            }
            for tam in tams
        }
        known, self._known_new_messages = self._known_new_messages, current
        if known is None:
            return
        for tam in tams:
            previous = known.get(tam.index)
            if previous is None:
                continue
            added = [
                message
                for message in tam.messages
                if message.new and self.message_key(message) not in previous
            ]
            removed = len(previous - current[tam.index])
            if not added and not removed:
                continue
            self._fire(
                EVENT_TAM_MESSAGE,
                CONTEXT_KEY_TAM.format(tam.index),
                {
                    "tam_index": tam.index,
                    "tam_name": tam.name,
                    "added": [
                        self._message_payload(message)
                        for message in added[:MAX_EVENT_ENTRIES]
                    ],
                    "added_count": len(added),
                    "removed": removed,
                },
            )

    @staticmethod
    def message_key(message: TamMessage) -> str:
        """What identifies a message across renumbering: date and caller."""
        return f"{message.date}|{message.number}"

    def _call_payload(self, call: CallEntry) -> dict[str, Any]:
        """The fields logbook.py needs to phrase a call list entry."""
        return {
            "type": call.type_name,
            "name": call.name,
            "number": self._call_counterpart_number(call),
            "area_name": call.area_name,
            "reverse_name": call.reverse_name,
            "is_spam": call.is_spam,
            "spam_confidence": call.spam_confidence,
            "date": call.date,
            "duration": call.duration,
            "duration_text": spoken_duration(call.duration),
            "is_fax": call.is_fax,
            "is_answering_machine": call.is_tam,
        }

    @staticmethod
    def _message_payload(message: TamMessage) -> dict[str, Any]:
        """The fields logbook.py needs to phrase an answering machine message."""
        return {
            "name": message.name,
            "number": message.number,
            "area_name": message.area_name,
            "reverse_name": message.reverse_name,
            "is_spam": message.is_spam,
            "spam_confidence": message.spam_confidence,
            "date": message.date,
            "duration": message.duration,
            "duration_text": spoken_duration(message.duration),
        }

    def _update(self) -> FritzBoxPhoneData:
        days = self.entry.options.get(CONF_CALL_LIST_DAYS, DEFAULT_CALL_LIST_DAYS)
        max_entries = self.entry.options.get(CONF_CALL_LIST_MAX, DEFAULT_CALL_LIST_MAX)
        self._load_own_area_code()
        calls = self.client.get_call_list(days=days, max_entries=max_entries)
        tams = self.client.get_tams()
        phonebooks = self._get_phonebooks()
        self._fill_names_from_phonebooks(calls, tams)
        self._enrich_calls_with_area_info(calls)
        self._enrich_tam_messages_with_area_info(tams)
        self._link_calls_to_messages(calls, tams)
        return FritzBoxPhoneData(
            phonebooks=phonebooks,
            calls=calls,
            tams=tams,
            deflections=self._get_deflections(),
            alarm_clocks=self._get_alarm_clocks(),
            voip_lines=self._get_voip_lines(),
            phones=self._get_phones(),
            blocked=self._get_blocked(),
        )

    def _read_failed(self, key: str, what: str, err: BaseException) -> None:
        """Say once per outage that a secondary read fails (debug afterwards)."""
        if key in self._read_warned:
            _LOGGER.debug("%s konnten nicht gelesen werden: %s", what, describe_error(err))
            return
        self._read_warned.add(key)
        _LOGGER.warning("%s konnten nicht gelesen werden: %s", what, describe_error(err))

    def _read_ok(self, key: str) -> None:
        self._read_warned.discard(key)

    def _get_deflections(self) -> list[Deflection]:
        # Secondary data: a box without forwarding rules, or one that
        # refuses the request, must not fail the whole poll.
        try:
            deflections = self.client.get_deflections()
        except Exception as err:  # noqa: BLE001
            self._read_failed("deflections", "Rufumleitungen", err)
            return self._deflections
        self._read_ok("deflections")
        self._deflections = deflections
        return deflections

    def _get_blocked(self) -> list[PhonebookContact] | None:
        # A download of its own, so it follows the phonebook rhythm and is
        # read again right after a number was blocked or released.
        age = time.monotonic() - self._blocked_fetched
        if self._blocked_fetched and age < PHONEBOOK_REFRESH_INTERVAL:
            return self._blocked
        try:
            blocked = self.client.get_blocked_numbers()
        except UNSUPPORTED_ERRORS as err:
            _LOGGER.debug("Rufsperre nicht lesbar: %s", type(err).__name__)
            blocked = None  # a box (or a box user) without call barring
        except Exception as err:  # noqa: BLE001
            self._read_failed("blocked", "Rufsperre", err)
            return self._blocked
        self._read_ok("blocked")
        self._blocked, self._blocked_fetched = blocked, time.monotonic()
        return blocked

    def invalidate_phones(self) -> None:
        """Have the next poll read the phones again (after the dial phone changed)."""
        self._phones_read_at = float("-inf")

    def invalidate_blocked(self) -> None:
        """Have the next poll read the call barring list again."""
        self._blocked_fetched = float("-inf")

    def _get_alarm_clocks(self) -> list[AlarmClock]:
        # Secondary data, like the forwarding rules.
        try:
            clocks = self.client.get_alarm_clocks()
        except Exception as err:  # noqa: BLE001
            self._read_failed("alarm_clocks", "Weckrufe", err)
            return self._alarm_clocks
        self._read_ok("alarm_clocks")
        self._alarm_clocks = clocks
        return clocks

    def _get_phones(self) -> Phones | None:
        # Handsets are rarely added or renamed: one read per hour is plenty
        # for the many requests it takes.
        now = time.monotonic()
        if self._phones is not None and now - self._phones_read_at < PHONES_REFRESH_SECONDS:
            self._refresh_handsets(self._phones)
            return self._phones
        try:
            phones = self.client.get_phones()
        except Exception as err:  # noqa: BLE001
            self._read_failed("phones", "Telefone", err)
            return self._phones
        self._read_ok("phones")
        self.all_dial_phones = list(phones.dial_phones)
        phones.dial_phones = [n for n in phones.dial_phones if n not in self.hidden_phones]
        self._phones, self._phones_read_at = phones, now
        return phones

    def _refresh_handsets(self, phones: Phones) -> None:
        """Whether a handset is in range changes at any time: read it every poll."""
        try:
            handsets = self.client.get_dect_handsets()
        except Exception as err:  # noqa: BLE001
            self._read_failed("dect_handsets", "Mobilteile", err)
            return
        self._read_ok("dect_handsets")
        phones.dect = handsets

    def _get_voip_lines(self) -> list[VoipLine]:
        # Secondary data, like the forwarding rules.
        try:
            lines = self.client.get_voip_lines()
        except Exception as err:  # noqa: BLE001
            self._read_failed("voip_lines", "Telefonleitungen", err)
            return self._voip_lines
        self._read_ok("voip_lines")
        for line in lines:
            if line.registered is None and (line.status or "").lower() not in ("disabled", "0"):
                key = f"voip_status_{line.status}"
                if key not in self._read_warned:
                    self._read_warned.add(key)
                    _LOGGER.warning(
                        "Die FRITZ!Box meldet für die Leitung %s den unbekannten Status %r",
                        line.number,
                        line.status,
                    )
        self._voip_lines = lines
        return lines

    @staticmethod
    def _link_calls_to_messages(calls: list[CallEntry], tams: list[Tam]) -> None:
        """Tell each answering-machine call which message holds its recording.

        The call list and the message list share no id, but both point at
        the same recording file, so matching on that path is exact - unlike
        guessing from number and time.
        """
        by_path = {
            key: (tam.index, message.index)
            for tam in tams
            for message in tam.messages
            if (key := path_key(message.path))
        }
        for call in calls:
            if (key := path_key(call.path)) and key in by_path:
                call.tam_index, call.tam_message_index = by_path[key]

    def invalidate_phonebooks(self) -> None:
        """Have the next poll fetch the phonebooks again (after adding a contact)."""
        self._phonebooks_fetched = float("-inf")

    def _get_phonebooks(self) -> list[Phonebook]:
        age = time.monotonic() - self._phonebooks_fetched
        if self._phonebooks is not None and age < PHONEBOOK_REFRESH_INTERVAL:
            return self._phonebooks
        try:
            phonebooks = self.client.get_phonebooks()
        except Exception as err:  # noqa: BLE001
            if self._phonebooks is None:
                raise
            # Contacts are secondary data: keep serving the copy we have
            # rather than failing the whole poll, and retry next time.
            _LOGGER.debug("Telefonbuch-Aktualisierung fehlgeschlagen: %s", redact(err))
            return self._phonebooks
        self._phonebooks = phonebooks
        self._phonebooks_fetched = time.monotonic()
        self._index_contacts(phonebooks)
        return phonebooks

    def _index_contacts(self, phonebooks: list[Phonebook]) -> None:
        by_number: dict[str, tuple[str, bool]] = {}
        by_digits: dict[str, tuple[str, bool]] = {}
        for phonebook in phonebooks:
            for contact in phonebook.contacts:
                for entry_number in contact.numbers:
                    value = (contact.name, contact.vip)
                    # An entry named like its own number must not shadow a
                    # real name for the same number.
                    named = not self._name_is_number(contact.name, entry_number.number)
                    for table, key in (
                        (by_number, self.normalize_number(entry_number.number)),
                        (by_digits, normalize_number(entry_number.number)),
                    ):
                        if not key:
                            continue
                        old = table.get(key)
                        if old is None or (
                            named and self._name_is_number(old[0], entry_number.number)
                        ):
                            table[key] = value
        self._contacts_by_number = by_number
        self._contacts_by_digits = by_digits

    def _call_counterpart_number(self, call: CallEntry) -> str | None:
        """The "other side" number for a call, direction-aware."""
        if call.type == OUTGOING_CALL_TYPE:
            return call.called_number or call.called
        return call.caller_number or call.caller

    def _fill_names_from_phonebooks(self, calls: list[CallEntry], tams: list[Tam]) -> None:
        """Name entries the box left unnamed when a phonebook knows the number.

        The box only names a caller when it matches the number spelling
        exactly (or it was added after the call/message was recorded), so
        the answering machine often shows a known contact as unknown.
        """
        for call in calls:
            number = self._call_counterpart_number(call)
            if call.name and self._name_is_number(call.name, number):
                call.name = None
            if call.type == OUTGOING_CALL_TYPE or call.name or not number:
                continue
            name = self.resolve_contact(number)[0]
            call.name = None if self._name_is_number(name, number) else name
        for tam in tams:
            for message in tam.messages:
                if message.name and self._name_is_number(message.name, message.number):
                    message.name = None
                    message.inbook = False
                if not message.name and message.number:
                    name = self.resolve_contact(message.number)[0]
                    if name and not self._name_is_number(name, message.number):
                        message.name = name
                        message.inbook = True

    def _name_is_number(self, name: str | None, number: str | None) -> bool:
        """True if a "name" is just the caller's own number.

        The box (or a phonebook entry) may echo the number as the name for a
        caller nobody named; that must count as unknown, or the card hides
        "Unknown" and "Add to phonebook". Only the same number counts, so a
        contact called "110" for another number stays a name.
        """
        if not name or not number or re.fullmatch(r"[\d\s+\-/().*#]+", name.strip()) is None:
            return False
        return bool(
            (canonical := self.normalize_number(name)) and canonical == self.normalize_number(number)
        ) or normalize_number(name) == normalize_number(number)

    def _enrich_calls_with_area_info(self, calls: list[CallEntry]) -> None:
        # Always on - purely local/offline lookup, no network call and no
        # third-party service involved (unlike the optional PhoneBlock
        # spam-check below), so there's no reason to gate this behind an
        # option.
        region = self._region_code()
        area_code = self._get_own_area_code()
        for call in calls:
            call.area_name = describe_number(
                self._call_counterpart_number(call), region, area_code
            )

    def _enrich_tam_messages_with_area_info(self, tams: list[Tam]) -> None:
        region = self._region_code()
        area_code = self._get_own_area_code()
        for tam in tams:
            for message in tam.messages:
                message.area_name = describe_number(message.number, region, area_code)

    # ------------------------------------------------------------------
    # Online enrichment (PhoneBlock spam check, Tellows reverse lookup)
    # ------------------------------------------------------------------

    def _enrichment_targets(self, data: FritzBoxPhoneData) -> list[tuple[CallEntry | TamMessage, str]]:
        """Entries worth an online lookup, with their canonical number."""
        targets: list[tuple[CallEntry | TamMessage, str]] = []
        for call in data.calls:
            if call.name or call.type == OUTGOING_CALL_TYPE:
                # Already resolved locally, or a number we called ourselves -
                # no point looking up either.
                continue
            if number := self.normalize_number(call.caller_number or call.caller):
                targets.append((call, number))
        for tam in data.tams:
            for message in tam.messages:
                if message.name:
                    continue
                if number := self.normalize_number(message.number):
                    targets.append((message, number))
        return targets

    async def _async_enrich_online(self, data: FritzBoxPhoneData) -> None:
        if self.phoneblock is None and self.tellows is None:
            return
        targets = self._enrichment_targets(data)
        if not targets:
            return
        # The very first refresh blocks Home Assistant's setup of the entry,
        # so it gets a much smaller budget than a regular poll. Lookups that
        # miss the budget keep running in the background and land in the
        # cache, so the next poll picks them up.
        budget = FIRST_ENRICHMENT_BUDGET if self.data is None else ENRICHMENT_BUDGET
        results = await self._async_lookup_many({number for _, number in targets}, budget)
        for target, number in targets:
            phoneblock_info, tellows_info = results.get(number, (None, None))
            if phoneblock_info is not None:
                target.spam_confidence = phoneblock_info.spam_confidence
                target.spam_rating = phoneblock_info.rating
                target.spam_location = phoneblock_info.location
                target.is_spam = phoneblock_info.is_spam
            if tellows_info is not None and tellows_info.name:
                target.reverse_name = tellows_info.name
                target.reverse_category = tellows_info.category

    async def _async_lookup_many(
        self, numbers: set[str], budget: float
    ) -> dict[str, tuple[PhoneBlockInfo | None, TellowsInfo | None]]:
        semaphore = asyncio.Semaphore(MAX_PARALLEL_LOOKUPS)

        async def lookup(number: str):
            async with semaphore:
                return number, (
                    await self.async_check_phoneblock(number),
                    await self.async_identify_caller(number),
                )

        tasks = [
            self.entry.async_create_background_task(
                self.hass, lookup(number), f"{DOMAIN} number lookup"
            )
            for number in numbers
        ]
        done, _pending = await asyncio.wait(tasks, timeout=budget)
        results: dict[str, tuple[PhoneBlockInfo | None, TellowsInfo | None]] = {}
        for task in done:
            if task.cancelled() or task.exception() is not None:
                continue
            number, outcome = task.result()
            results[number] = outcome
        return results

    async def async_check_phoneblock(self, number: str | None) -> PhoneBlockInfo | None:
        """Look up a number's PhoneBlock spam rating, if enabled."""
        if self.phoneblock is None or not number:
            return None
        return await self.phoneblock.check(self.normalize_number(number))

    async def async_identify_caller(self, number: str | None) -> TellowsInfo | None:
        """Look up a number via Tellows, if the online reverse-lookup is
        enabled."""
        if self.tellows is None or not number:
            return None
        return await self.tellows.lookup(self.normalize_number(number))


    async def async_lookup_number(self, number: str) -> dict[str, Any]:
        """Everything this integration knows about a phone number."""
        canonical = self.normalize_number(number)
        name, vip = self.resolve_contact(number)
        phoneblock, reverse = await asyncio.gather(
            self.async_check_phoneblock(number), self.async_identify_caller(number)
        )
        return {
            "number": canonical,
            "contact": {"name": name, "vip": vip} if name else None,
            "area_name": self.get_area_name(number),
            "spam": (
                {
                    "is_spam": phoneblock.is_spam,
                    "confidence": phoneblock.spam_confidence,
                    "rating": phoneblock.rating,
                    "location": phoneblock.location,
                }
                if phoneblock
                else None
            ),
            "reverse_lookup": (
                {
                    "name": reverse.name,
                    "category": reverse.category,
                    "score": reverse.score,
                    "is_spam": reverse.is_spam,
                }
                if reverse
                else None
            ),
        }

    def get_area_name(self, number: str | None) -> str | None:
        """Offline country/area-code description for a number (e.g. "Berlin").

        Always available, no network access involved (beyond the box's own
        area code, fetched once and cached).
        """
        return describe_number(number, self._region_code(), self._get_own_area_code())

    def get_voip_line(self, index: int) -> VoipLine | None:
        return next((line for line in self.data.voip_lines if line.index == index), None)

    def phone_name(self, extension: str | None) -> str | None:
        """The phone behind a CallMonitor extension (None when unknown)."""
        return phone_for_extension(self.data.phones if self.data else None, extension)

    def get_dect_handset(self, handset_id: str) -> dict[str, Any] | None:
        phones = self.data.phones
        return next((h for h in phones.dect if h.get("id") == handset_id), None) if phones else None

    def get_deflection(self, deflection_id: int) -> Deflection | None:
        return next((d for d in self.data.deflections if d.id == deflection_id), None)

    def get_alarm_clock(self, index: int) -> AlarmClock | None:
        return next((c for c in self.data.alarm_clocks if c.index == index), None)

    def get_tam(self, tam_index: int) -> Tam | None:
        return next((t for t in self.data.tams if t.index == tam_index), None)

    def resolve_contact(self, number: str) -> tuple[str | None, bool]:
        """Look up a phone number in the currently loaded phonebooks.

        An entry whose name is just this number is no contact (see
        `_name_is_number`), so it counts as unknown.
        """
        name, vip = self._lookup_contact(number)
        if self._name_is_number(name, number):
            return None, vip
        return name, vip

    def _lookup_contact(self, number: str) -> tuple[str | None, bool]:
        """Look up a phone number in the currently loaded phonebooks.

        Returns (name, vip) or (None, False) if unknown. The number is
        compared in canonical (E.164) form, so national, international and
        local-area spellings of the same number all match. The plain-digit
        comparison with the configured `prefixes` (e.g. "+49") stays as a
        fallback for numbers libphonenumber cannot interpret.
        """
        if not normalize_number(number):
            return None, False
        canonical = self.normalize_number(number)
        if canonical and canonical in self._contacts_by_number:
            return self._contacts_by_number[canonical]
        target = normalize_number(number)
        if target in self._contacts_by_digits:
            return self._contacts_by_digits[target]
        for prefix in self._prefixes():
            for candidate in (prefix + target, prefix + target.lstrip("0")):
                if candidate in self._contacts_by_digits:
                    return self._contacts_by_digits[candidate]
        return None, False

    def resolve_message(
        self,
        tam_index: int,
        message_index: int,
        message_key: str | None,
        key_is_digest: bool = False,
    ) -> TamMessage:
        """The message a caller means, checked against a fresh message list.

        The box renumbers its recordings whenever one is deleted, so an
        index taken from a card that has not refreshed yet may point at a
        different message. With the expected key (date and number) the
        message is verified, or found under its new index when it is the
        only one with that key; anything else is refused instead of
        touching a message nobody asked for. Without a key the index is
        taken as given. `key_is_digest`: the key is the digest a recording URL
        carries (views.key_digest). Blocking.
        """
        def key_of(message: TamMessage) -> str:
            key = self.message_key(message)
            return key_digest(key) if key_is_digest else key

        messages = self.client.get_tam_messages(tam_index)
        at_index = next((m for m in messages if m.index == message_index), None)
        if message_key is None:
            if at_index is None:
                raise ValueError(
                    f"Nachricht {message_index} auf Anrufbeantworter {tam_index} "
                    "wurde nicht gefunden"
                )
            return at_index
        if at_index is not None and key_of(at_index) == message_key:
            return at_index
        matches = [m for m in messages if key_of(m) == message_key]
        if len(matches) == 1:
            return matches[0]
        raise ValueError(
            f"Nachricht {message_index} auf Anrufbeantworter {tam_index} hat sich "
            "geändert oder wurde gelöscht - bitte die Ansicht aktualisieren"
        )

    def mark_message(
        self, tam_index: int, message_index: int, read: bool, message_key: str | None
    ) -> None:
        """Mark the verified message as read or unread. Blocking."""
        message = self.resolve_message(tam_index, message_index, message_key)
        self.client.mark_message(tam_index, message.index, read)

    def delete_message(
        self, tam_index: int, message_index: int, message_key: str | None
    ) -> None:
        """Delete the verified message. Blocking."""
        message = self.resolve_message(tam_index, message_index, message_key)
        self.client.delete_message(tam_index, message.index)

    def fetch_recording(
        self,
        tam_index: int,
        message_index: int,
        message_key: str | None = None,
        key_is_digest: bool = False,
    ) -> bytes:
        """The audio of one answering machine message. Blocking.

        The message list is fetched fresh instead of using the last polled
        data: AVM's download URLs embed a session-bound token that can
        expire well within the polling interval, so a URL that was valid at
        the last poll may already 404 by the time somebody presses play.
        """
        message = self.resolve_message(tam_index, message_index, message_key, key_is_digest)
        if not message.download_url:
            raise ValueError(
                f"Nachricht {message_index} auf Anrufbeantworter {tam_index} "
                "hat keine Aufnahme"
            )
        return self.client.download(message.download_url)

