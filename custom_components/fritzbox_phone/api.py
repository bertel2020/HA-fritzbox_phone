"""Synchronous TR-064 client for phonebook, call list and TAM access.

All methods on FritzBoxPhoneClient perform blocking network I/O and must
only be called from an executor thread (see coordinator.py).

Based on the AVM specifications:
- TR-064_Contact_SCPD.pdf (service X_AVM-DE_OnTel1): phonebooks, call list
- TR-064_TAM.pdf (service X_AVM-DE_TAM1): answering machine(s)
- TR-064_VoIP.pdf (service X_VoIP1): own area code (X_AVM-DE_GetVoIPCommonAreaCode)
"""
from __future__ import annotations

from dataclasses import dataclass, field
import logging
import re
import threading
import time
from typing import Any
from urllib.parse import parse_qs, parse_qsl, urlparse
from xml.etree import ElementTree as ET

import requests

from fritzconnection import FritzConnection
from fritzconnection.core.exceptions import (
    FritzActionError,
    FritzArrayIndexError,
    FritzLookUpError,
    FritzConnectionException,
    FritzSecurityError,
    FritzServiceError,
)
from fritzconnection.core.utils import get_xml_root

from .const import CALL_TYPE_NAMES, FAX_PORT, MAX_RECORDING_BYTES, TAM_PORT, TAM_PORT_RANGE
from .health import describe_error
from .phone_numbers import normalize

_LOGGER = logging.getLogger(__name__)

# A box/firmware that simply lacks a feature answers with one of these. They
# are the only errors treated as "feature not available" - everything else
# (timeouts, authorization, internal errors) must reach the coordinator, which
# keeps the last good data instead of mistaking a failed request for an empty
# call list.
# Also missing permissions (TR-064 error 606): a box user without the right
# for a feature should lose the feature, not the whole integration.
# Upper bound for one recording download (seconds).
DOWNLOAD_DEADLINE = 120

_SID_IN_TEXT = re.compile(r"(sid=)[0-9a-fA-F]+")


def redact(error: object) -> str:
    """An error text without the session id the box puts into its URLs.

    Messages of the HTTP layer quote the full URL (".../calllist.lua?sid=..."),
    and the sid is a login for as long as it lives.
    """
    return _SID_IN_TEXT.sub(r"\1***", str(error))


def _without_xml_secrets(text: str) -> str:
    """An XML answer with the values of credential-like elements blanked.

    Some answers (X_AVM-DE_GetClients) carry whole lists as one XML string,
    which the top-level field filter cannot see into.
    """
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return "***"  # not readable, so not provably free of credentials
    for element in root.iter():
        if _SECRET_FIELD.search(element.tag):
            element.text = "***"
        for name in element.attrib:
            if _SECRET_FIELD.search(name):
                element.set(name, "***")
    return ET.tostring(root, encoding="unicode")


_NOT_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


_ENTRY_DECLARATION = '<?xml version="1.0" encoding="utf-8"?>'


def _entry_xml(contact: ET.Element) -> str:
    """A phonebook entry as sent to the box: pure ASCII, umlauts as character references.

    Without an XML declaration the box reads the entry as Latin-1 and stores "Ä" as mojibake,
    whether it comes as raw UTF-8 or as a character reference (issue #19, checked against a
    real box). The UTF-8 declaration makes it decode the entry properly.

    Characters XML cannot carry at all (control characters, ...) are dropped.
    """
    for element in contact.iter():
        if element.text:
            element.text = _NOT_XML.sub("", element.text)
        for name, value in element.attrib.items():
            element.set(name, _NOT_XML.sub("", value))
    return _ENTRY_DECLARATION + ET.tostring(contact, encoding="us-ascii").decode("ascii")


class RecordingTooLarge(ValueError):
    """The box offered a recording bigger than MAX_RECORDING_BYTES."""


_SECRET_FIELD = re.compile(r"password|username|clientid|secret|token", re.IGNORECASE)

UNSUPPORTED_ERRORS = (FritzServiceError, FritzActionError, FritzSecurityError)
# The box answers 713 (no such array index) and 714 (no such entry) with these;
# neither is a FritzActionError.
NO_SUCH_ENTRY_ERRORS = (FritzArrayIndexError, FritzLookUpError)
# A phone group that cannot be read must not take the other groups down.
GROUP_ERRORS = (FritzConnectionException,) + (requests.RequestException, OSError, ValueError)

ONTEL_SERVICE = "X_AVM-DE_OnTel1"
TAM_SERVICE = "X_AVM-DE_TAM1"
DEVICEINFO_SERVICE = "DeviceInfo1"
VOIP_SERVICE = "X_VoIP1"
# More rules than this are not expected; it only bounds the requests per poll.
MAX_DEFLECTIONS = 32
MAX_ALARM_CLOCKS = 3
DECT_SERVICE = "X_AVM-DE_Dect1"
# Upper bounds that only limit the requests per refresh.
MAX_PHONE_PORTS = 20
MAX_DECT_HANDSETS = 16
# The box has room for 20 telephone numbers; this only bounds the requests per poll.
MAX_VOIP_ACCOUNTS = 20


# A FRITZ!Box stalls for about a second on the request that follows a large
# answer on the same keep-alive connection (measured on a 7590 AX: no stall
# after 22 KB, one after 34 KB). A new connection costs a few milliseconds.
LARGE_ANSWER = 16 * 1024


class FreshAfterLargeAdapter(requests.adapters.HTTPAdapter):
    """Does not reuse a connection that carried a large answer."""

    _drop = False

    def send(self, request: requests.PreparedRequest, *args: Any, **kwargs: Any) -> requests.Response:
        if self._drop:
            self._drop = False
            # Closes idle connections only; a download still being read keeps its own.
            self.poolmanager.clear()
        response = super().send(request, *args, **kwargs)
        length = response.headers.get("Content-Length", "")
        if length.isdigit() and int(length) > LARGE_ANSWER:
            self._drop = True
        return response


class PhoneConnection(FritzConnection):
    """FritzConnection with FreshAfterLargeAdapter in place from the first request.

    The constructor creates the session and reads the box's description in one
    go, so this hooks in where that reading starts.
    """

    def _load_router_api(self, *args: Any, **kwargs: Any) -> None:
        adapter = FreshAfterLargeAdapter()
        for scheme in ("http://", "https://"):
            self.session.mount(scheme, adapter)
        super()._load_router_api(*args, **kwargs)


def _log_duration(what: str, started: float) -> None:
    _LOGGER.debug("%s: %.0f ms", what, (time.monotonic() - started) * 1000)


@dataclass
class PhonebookNumber:
    number: str
    type: str | None = None


@dataclass
class PhonebookContact:
    name: str
    uniqueid: str | None
    vip: bool
    image_url: str | None
    numbers: list[PhonebookNumber] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)


@dataclass
class Phonebook:
    id: int
    name: str
    contacts: list[PhonebookContact] = field(default_factory=list)


@dataclass
class CallEntry:
    id: str
    type: int
    type_name: str
    name: str | None
    caller: str | None
    caller_number: str | None
    called: str | None
    called_number: str | None
    device: str | None
    port: str | None
    date: str | None
    duration: str | None
    count: str | None
    is_fax: bool
    is_tam: bool
    recording_url: str | None
    # Populated by the coordinator's enrichment passes (api.py itself has
    # no knowledge of PhoneBlock or offline geocoding - see coordinator.py).
    spam_confidence: int | None = None
    spam_rating: str | None = None
    spam_location: str | None = None
    is_spam: bool = False
    area_name: str | None = None
    reverse_name: str | None = None
    reverse_category: str | None = None
    # Raw download path of the recording (without session id) and, once the
    # coordinator has matched it to an answering machine message, which one.
    path: str | None = None
    tam_index: int | None = None
    tam_message_index: int | None = None


@dataclass
class TamMessage:
    index: int
    tam: int
    name: str | None
    number: str | None
    called: str | None
    date: str | None
    duration: str | None
    new: bool
    inbook: bool
    download_url: str | None
    spam_confidence: int | None = None
    spam_rating: str | None = None
    spam_location: str | None = None
    is_spam: bool = False
    area_name: str | None = None
    reverse_name: str | None = None
    reverse_category: str | None = None
    path: str | None = None


@dataclass
class Tam:
    index: int
    name: str
    enabled: bool
    running: bool
    capacity_minutes: int | None
    messages: list[TamMessage] = field(default_factory=list)
    # From GetInfo; missing when the box does not answer it.
    mode: str | None = None
    ring_seconds: int | None = None
    phone_numbers: list[str] = field(default_factory=list)
    stick: str | None = None


@dataclass
class Deflection:
    """A call forwarding rule of the box (X_AVM-DE_OnTel GetDeflection)."""

    id: int
    enabled: bool
    type: str | None
    number: str | None
    to_number: str | None
    mode: str | None
    outgoing: str | None = None
    phonebook_id: int | None = None


@dataclass
class AlarmClock:
    """An alarm clock of the box (X_VoIP GetAlarmClock)."""

    index: int
    enabled: bool
    name: str | None
    time: str | None
    weekdays: str | None
    phone_name: str | None


@dataclass
class VoipLine:
    """A telephone number the box registers with the provider (X_VoIP)."""

    index: int
    number: str | None
    status: str | None

    @property
    def registered(self) -> bool | None:
        """True while the number is registered, False if the box says it is not.

        None for everything else, including a number that is switched off on
        purpose ("disabled", probably "0": no fault) and statuses nobody knows.

        AVM documents the words disabled, not registered, registered,
        connected and unknown. "connected" means a call is running on the
        line, so the number is registered then too. A real box answers with
        numbers: "2" while idle and "3" during a call.
        """
        status = (self.status or "").strip().lower()
        if status in _LINE_REGISTERED:
            return True
        if status in _LINE_NOT_REGISTERED:
            return False
        return None

    @property
    def in_use(self) -> bool:
        """True while a call runs on the line."""
        return (self.status or "").strip().lower() in ("connected", "3")


_LINE_REGISTERED = ("registered", "connected", "2", "3")
_LINE_NOT_REGISTERED = ("not registered", "unregistered")


@dataclass
class Phones:
    """The telephones the box knows about."""

    # Names the dial help accepts (X_VoIP GetPhonePort), and the one it uses now.
    dial_phones: list[str] = field(default_factory=list)
    dial_phone: str | None = None
    dect: list[dict[str, Any]] = field(default_factory=list)
    ip: list[dict[str, Any]] = field(default_factory=list)


def _incoming_numbers(element: ET.Element | None) -> list[str]:
    """The own numbers a phone rings for, as a list; empty means all of them.

    The box lists them either as text ("123,456") or as nested items.
    """
    if element is None:
        return []
    # A real box nests <Item><Number/><Type/>...</Item>; an empty Number
    # (type eAllCalls) means "all numbers".
    parts = [
        child.findtext("Number") if len(child) else child.text
        for child in element
    ] or (element.text or "").split(",")
    return [part.strip() for part in parts if part and part.strip()]


def _field(item: ET.Element, name: str) -> str | None:
    """A child's text, whether the box prefixes the tag with X_AVM-DE_ or not."""
    return item.findtext(name) or item.findtext(f"X_AVM-DE_{name}")


# DECT devices that are no telephones but share the handset list.
_DECT_NON_PHONES = ("fritz!smart", "fritz!dect", "fritz!contact", "comet")


def phone_for_extension(phones: Phones | None, extension: str | None) -> str | None:
    """Name of the phone behind a CallMonitor extension number.

    The box numbers its connections: 0-2 are the FON sockets, 10-19 the DECT
    handsets (handset 1 = 10) and 20-29 the IP phones (internal number 620
    = 20). Anything else, such as the answering machine, has no name here.
    """
    if phones is None or not extension or not extension.strip().isdigit():
        return None
    number = int(extension)
    if 0 <= number <= 2:
        prefix = f"FON{number + 1}"
        return next((n for n in phones.dial_phones if n.upper().startswith(prefix)), None)
    if 10 <= number <= 19:
        return next(
            (h.get("name") for h in phones.dect if h.get("id") == str(number - 9)), None
        )
    if 20 <= number <= 29:
        return next(
            (
                p.get("name")
                for p in phones.ip
                if p.get("internal_number") == f"62{number - 20}"
            ),
            None,
        )
    return None


def internal_number_for(phones: Phones | None, name: str) -> str | None:
    """The internal number (**1, **610, **620 ...) that reaches the named phone.

    Takes a name from the phones sensor: a dial phone ("FON1: Telefon",
    "DECT: Mobilteil 1"), a DECT handset or an IP phone.
    """
    if phones is None or not name:
        return None
    wanted = name.strip().lower()
    for entry in phones.ip:
        if (entry.get("name") or "").strip().lower() == wanted and entry.get("internal_number"):
            return f"**{entry['internal_number']}"
    dect_name = wanted.removeprefix("dect:").strip()
    for handset in phones.dect:
        if (handset.get("name") or "").strip().lower() == dect_name:
            handset_id = str(handset.get("id") or "")
            if handset_id.isdigit() and 1 <= int(handset_id) <= 10:
                return f"**61{int(handset_id) - 1}"
    match = re.match(r"fon\s*([1-3])\b", wanted)
    if match:
        return f"**{match.group(1)}"
    return None


def path_key(path: str | None) -> tuple[str, tuple[tuple[str, str], ...]] | None:
    """Comparable form of a download path: the same file spelled with
    different session ids or parameter order compares equal."""
    if not path:
        return None
    parsed = urlparse(path)
    params = tuple(sorted((k, v) for k, v in parse_qsl(parsed.query) if k != "sid"))
    return parsed.path, params


def _to_int(value: str | None, default: int = 0) -> int:
    """int() for XML text fields the box occasionally leaves empty."""
    try:
        return int((value or "").strip())
    except ValueError:
        return default


class FritzBoxPhoneClient:
    """Thin wrapper around fritzconnection for phone-related TR-064 services."""

    def __init__(
        self,
        host: str,
        port: int | None,
        username: str,
        password: str,
        use_tls: bool,
        timeout: float = 15,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._use_tls = use_tls
        self._timeout = timeout
        self.fc: FritzConnection | None = None
        self.serial_number: str | None = None
        self.software_version: str | None = None
        # One requests.Session serves the poll, the entity services and
        # the recording download, each on its own executor thread.
        self._lock = threading.RLock()

    def _call(self, service: str, action: str, **arguments: Any) -> dict[str, Any]:
        with self._lock:
            started = time.monotonic()
            try:
                return self.fc.call_action(service, action, **arguments)
            finally:
                _log_duration(f"TR-064 {service} {action}", started)

    def _xml(self, url: str) -> ET.Element:
        with self._lock:
            started = time.monotonic()
            try:
                return get_xml_root(url, timeout=self._timeout, session=self.fc.session)
            finally:
                # The path only: the query carries the session id.
                _log_duration(f"Download {urlparse(url).path}", started)

    def connect(self) -> None:
        """Open the TR-064 connection and verify the credentials. Blocking.

        Opening the connection alone only reads the public device
        description, so a wrong password would go unnoticed until the
        first action. GetInfo needs authentication, which makes it a cheap
        credential check; FritzAuthorizationError / FritzSecurityError
        propagate to the caller.
        """
        started = time.monotonic()
        self.fc = PhoneConnection(
            address=self._host,
            port=self._port,
            user=self._username,
            password=self._password,
            use_tls=self._use_tls,
            timeout=self._timeout,
        )
        _log_duration("TR-064 Verbindungsaufbau", started)
        try:
            info = self._call(DEVICEINFO_SERVICE, "GetInfo")
        except FritzSecurityError as err:
            # Wrong credentials are FritzAuthorizationError; this is a user
            # without the right to read device info.
            _LOGGER.debug("GetInfo not permitted: %s", redact(err))
            info = {}
        self.serial_number = info.get("NewSerialNumber") or None
        self.software_version = info.get("NewSoftwareVersion") or None

    @property
    def model_name(self) -> str:
        return self.fc.modelname

    def get_own_area_code(self) -> str | None:
        """The box's own configured area code (Ortskennzahl), e.g. "07527".

        FRITZ!Box reports caller numbers from its own local area WITHOUT
        any area code at all (standard German local-dialing convention),
        which offline geocoding can't work with on its own - this fills
        that in (see geocoding.py). Not supported by every box/firmware,
        returns None in that case.
        """
        try:
            result = self._call(VOIP_SERVICE, "X_AVM-DE_GetVoIPCommonAreaCode")
        except UNSUPPORTED_ERRORS as err:
            _LOGGER.debug("X_AVM-DE_GetVoIPCommonAreaCode failed: %s", redact(err))
            return None
        prefix = result.get("NewX_AVM-DE_OKZPrefix") or ""
        okz = result.get("NewX_AVM-DE_OKZ") or ""
        area_code = f"{prefix}{okz}"
        return area_code or None

    # ------------------------------------------------------------------
    # Phonebooks
    # ------------------------------------------------------------------

    def get_phonebooks(self) -> list[Phonebook]:
        try:
            result = self._call(ONTEL_SERVICE, "GetPhonebookList")
        except UNSUPPORTED_ERRORS as err:
            _LOGGER.debug("GetPhonebookList unavailable: %s", redact(err))
            return []
        raw_ids = (result.get("NewPhonebookList") or "").strip()
        phonebooks: list[Phonebook] = []
        for id_str in raw_ids.split(","):
            id_str = id_str.strip()
            if not id_str.isdigit():
                continue
            pb_id = int(id_str)
            info = self._call(ONTEL_SERVICE, "GetPhonebook", NewPhonebookId=pb_id)
            url = info.get("NewPhonebookURL")
            name = info.get("NewPhonebookName") or f"Telefonbuch {pb_id}"
            contacts = self._download_phonebook(url) if url else []
            phonebooks.append(Phonebook(id=pb_id, name=name, contacts=contacts))
        return phonebooks

    def _download_phonebook(self, url: str) -> list[PhonebookContact]:
        sid = self._extract_sid(url)
        root = self._xml(url)
        contacts: list[PhonebookContact] = []
        for contact_el in root.iter("contact"):
            person = contact_el.find("person")
            image_url = (
                self._absolute_url(person.findtext("imageURL"), sid) if person is not None else None
            )
            name = person.findtext("realName", default="").strip() if person is not None else ""
            uniqueid = contact_el.findtext("uniqueid")
            # category == "1" marks the contact as VIP (TR-064_Contact_SCPD.pdf, table 68)
            vip = contact_el.findtext("category") == "1"
            numbers: list[PhonebookNumber] = []
            telephony = contact_el.find("telephony")
            if telephony is not None:
                for number_el in telephony.findall("number"):
                    number_value = (number_el.text or "").strip()
                    if number_value:
                        numbers.append(
                            PhonebookNumber(number=number_value, type=number_el.get("type"))
                        )
            emails = [
                (email_el.text or "").strip()
                for email_el in contact_el.findall("telephony/services/email")
                if (email_el.text or "").strip()
            ]
            contacts.append(
                PhonebookContact(
                    name=name or "?",
                    uniqueid=uniqueid,
                    vip=vip,
                    image_url=image_url,
                    numbers=numbers,
                    emails=emails,
                )
            )
        return contacts

    def add_contact(
        self,
        number: str,
        name: str,
        phonebook_id: int = 0,
        numbers: list[tuple[str, str]] | None = None,
        emails: list[str] | None = None,
        vip: bool = False,
    ) -> str | None:
        """Add a contact to a phonebook; returns its unique id.

        `numbers` are (number, type) pairs; without them the one `number` goes in as "home".
        """
        contact = ET.Element("contact")
        ET.SubElement(contact, "category").text = "1" if vip else "0"
        person = ET.SubElement(contact, "person")
        ET.SubElement(person, "realName").text = name
        self._fill_contact(contact, numbers or [(number, "home")], emails or [])
        info = self._call(
            ONTEL_SERVICE,
            "SetPhonebookEntryUID",
            NewPhonebookID=phonebook_id,
            NewPhonebookEntryData=_entry_xml(contact),
        )
        return info.get("NewPhonebookEntryUniqueID")

    @staticmethod
    def _fill_contact(contact: ET.Element, numbers: list[tuple[str, str]], emails: list[str]) -> None:
        """Replace the numbers and e-mail addresses of a contact element.

        Both live in <telephony> (e-mail addresses in <telephony><services>). Everything else in
        <telephony> (doorphone, ...) stays; a number that stays keeps its quickdial, vanity and
        prio, and an e-mail address its classifier.
        """
        telephony = contact.find("telephony")
        if telephony is None:
            telephony = ET.SubElement(contact, "telephony")
        old_numbers = telephony.findall("number")
        kept = {(el.text or "").strip(): dict(el.attrib) for el in old_numbers}
        at = list(telephony).index(old_numbers[0]) if old_numbers else len(telephony)
        for el in old_numbers:
            telephony.remove(el)
        had_prio = any(attrs.get("prio") == "1" for attrs in kept.values())
        for index, (value, kind) in enumerate(numbers):
            attrs = dict(kept.get(value, {}))
            attrs["type"] = kind
            if "prio" not in attrs:
                attrs["prio"] = "1" if index == 0 and not had_prio else "0"
            el = ET.Element("number", attrs)
            el.text = value
            telephony.insert(at + index, el)
        if "nid" in telephony.attrib:
            telephony.set("nid", str(len(numbers)))
        services = telephony.find("services")
        if services is None:
            services = ET.SubElement(telephony, "services")
        classifiers = {(el.text or "").strip(): el.get("classifier") for el in services.findall("email")}
        for old in services.findall("email"):
            services.remove(old)
        for address in emails:
            ET.SubElement(
                services, "email", classifier=classifiers.get(address) or "private"
            ).text = address

    def _read_contact(self, contact_id: str, phonebook_id: int) -> ET.Element:
        info = self._call(
            ONTEL_SERVICE,
            "GetPhonebookEntryUID",
            NewPhonebookID=phonebook_id,
            NewPhonebookEntryUniqueID=contact_id,
        )
        data = info.get("NewPhonebookEntryData")
        contact = ET.fromstring(data) if data else None
        if contact is None or contact.tag != "contact":
            raise FritzActionError(f"The box did not return the contact {contact_id}")
        return contact

    def _entry_exists(self, contact_id: str, phonebook_id: int) -> bool:
        try:
            info = self._call(
                ONTEL_SERVICE,
                "GetPhonebookEntryUID",
                NewPhonebookID=phonebook_id,
                NewPhonebookEntryUniqueID=contact_id,
            )
        except (FritzActionError, *NO_SUCH_ENTRY_ERRORS):  # 713/714: no such entry
            return False
        return bool(info.get("NewPhonebookEntryData"))

    def _write_contact(self, contact: ET.Element, contact_id: str, phonebook_id: int) -> None:
        """Write a changed entry back, the way the spec says: the entry with its <uniqueid>.

        The answer is the unique id of the changed entry. If it is the same, that is all. If it
        is another one, either the box replaced the entry and gave it a new id (the old id is
        gone: fine), or it added a second entry and left the old one (the old one is deleted, so
        there is one entry with the changes; if that fails the new one is taken away again and
        the call fails). Nothing is deleted unless the box has been asked for the old entry and
        has answered.
        """
        uniqueid = contact.find("uniqueid")
        if uniqueid is None:
            uniqueid = ET.SubElement(contact, "uniqueid")
        uniqueid.text = contact_id
        answer = self._call(
            ONTEL_SERVICE,
            "SetPhonebookEntryUID",
            NewPhonebookID=phonebook_id,
            NewPhonebookEntryData=_entry_xml(contact),
        )
        new_id = answer.get("NewPhonebookEntryUniqueID")
        if not new_id or str(new_id) == str(contact_id):
            return
        if not self._entry_exists(contact_id, phonebook_id):
            return
        try:
            self._call(
                ONTEL_SERVICE,
                "DeletePhonebookEntryUID",
                NewPhonebookID=phonebook_id,
                NewPhonebookEntryUniqueID=contact_id,
            )
        except Exception:
            self._call(
                ONTEL_SERVICE,
                "DeletePhonebookEntryUID",
                NewPhonebookID=phonebook_id,
                NewPhonebookEntryUniqueID=new_id,
            )
            raise

    def update_contact(
        self,
        contact_id: str,
        name: str,
        numbers: list[tuple[str, str]],
        emails: list[str],
        vip: bool,
        phonebook_id: int = 0,
    ) -> None:
        """Change name, numbers, e-mail addresses and VIP mark of a contact.

        The entry is read from the box and only these parts are replaced; everything else in it
        (image, other fields) is written back as it was. The unique id may change.
        """
        contact = self._read_contact(contact_id, phonebook_id)
        person = contact.find("person")
        if person is None:
            person = ET.Element("person")
            contact.insert(0, person)
        real_name = person.find("realName")
        if real_name is None:
            real_name = ET.SubElement(person, "realName")
        real_name.text = name
        category = contact.find("category")
        if category is None:
            category = ET.SubElement(contact, "category")
        category.text = "1" if vip else "0"
        self._fill_contact(contact, numbers, emails)
        self._write_contact(contact, contact_id, phonebook_id)

    def delete_contact(self, contact_id: str, phonebook_id: int = 0) -> None:
        """Delete a contact from a phonebook."""
        self._call(
            ONTEL_SERVICE,
            "DeletePhonebookEntryUID",
            NewPhonebookID=phonebook_id,
            NewPhonebookEntryUniqueID=contact_id,
        )

    def add_number_to_contact(
        self, contact_id: str, number: str, number_type: str = "home", phonebook_id: int = 0
    ) -> None:
        """Add one more number to a contact that is already in a phonebook.

        The entry is read from the box as it is, the number is added to it and the whole entry is
        written back with its unique id, so nothing else of the contact is lost. If the box
        answers with another id it made a new entry instead of changing the old one: that one is
        deleted again and the call fails.
        """
        contact = self._read_contact(contact_id, phonebook_id)
        numbers = [
            ((el.text or "").strip(), el.get("type") or "other")
            for el in contact.findall("telephony/number")
            if (el.text or "").strip()
        ]
        emails = [
            (el.text or "").strip()
            for el in contact.findall("telephony/services/email")
            if (el.text or "").strip()
        ]
        self._fill_contact(contact, [*numbers, (number, number_type)], emails)
        self._write_contact(contact, contact_id, phonebook_id)

    # ------------------------------------------------------------------
    # Call forwarding (Rufumleitung)
    # ------------------------------------------------------------------

    def get_deflections(self) -> list[Deflection]:
        count = _to_int(
            str(self._call(ONTEL_SERVICE, "GetNumberOfDeflections").get("NewNumberOfDeflections"))
        )
        deflections: list[Deflection] = []
        for deflection_id in range(min(count, MAX_DEFLECTIONS)):
            info = self._call(ONTEL_SERVICE, "GetDeflection", NewDeflectionId=deflection_id)
            deflections.append(
                Deflection(
                    id=deflection_id,
                    enabled=str(info.get("NewEnable")).lower() in ("1", "true"),
                    type=info.get("NewType") or None,
                    number=info.get("NewNumber") or None,
                    to_number=info.get("NewDeflectionToNumber") or None,
                    mode=info.get("NewMode") or None,
                    outgoing=info.get("NewOutgoing") or None,
                    phonebook_id=(
                        _to_int(str(info["NewPhonebookID"]))
                        if info.get("NewPhonebookID") not in (None, "")
                        else None
                    ),
                )
            )
        return deflections

    def set_deflection_enable(self, deflection_id: int, enable: bool) -> None:
        self._call(
            ONTEL_SERVICE,
            "SetDeflectionEnable",
            NewDeflectionId=deflection_id,
            NewEnable=int(enable),
        )

    # ------------------------------------------------------------------
    # Alarm clocks (Weckruf)
    # ------------------------------------------------------------------

    def get_alarm_clocks(self) -> list[AlarmClock]:
        count = _to_int(
            str(
                self._call(VOIP_SERVICE, "X_AVM-DE_GetNumberOfAlarmClocks").get(
                    "NewX_AVM-DE_NumberOfAlarmClocks"
                )
            )
        )
        clocks: list[AlarmClock] = []
        for index in range(min(count, MAX_ALARM_CLOCKS)):
            info = self._call(VOIP_SERVICE, "X_AVM-DE_GetAlarmClock", NewIndex=index)
            clocks.append(
                AlarmClock(
                    index=index,
                    enabled=str(info.get("NewX_AVM-DE_AlarmClockEnable")).lower() in ("1", "true"),
                    name=info.get("NewX_AVM-DE_AlarmClockName") or None,
                    time=info.get("NewX_AVM-DE_AlarmClockTime") or None,
                    weekdays=info.get("NewX_AVM-DE_AlarmClockWeekdays") or None,
                    phone_name=info.get("NewX_AVM-DE_AlarmClockPhoneName") or None,
                )
            )
        return clocks

    def set_alarm_clock_enable(self, index: int, enable: bool) -> None:
        self._call(
            VOIP_SERVICE,
            "X_AVM-DE_SetAlarmClockEnable",
            **{"NewIndex": index, "NewX_AVM-DE_AlarmClockEnable": int(enable)},
        )

    # ------------------------------------------------------------------
    # Telephone lines (registration with the provider)
    # ------------------------------------------------------------------

    def get_voip_lines(self) -> list[VoipLine]:
        """The box's telephone numbers and whether the provider accepts them.

        The status comes from GetVoIPAccount, which also hands out the
        account password; only number and status are read, the answer is
        dropped right here.
        """
        existing = _to_int(
            str(self._call(VOIP_SERVICE, "GetExistingVoIPNumbers").get("NewExistingVoIPNumbers"))
        )
        lines: list[VoipLine] = []
        for index in range(MAX_VOIP_ACCOUNTS):
            if len(lines) >= existing:
                break
            try:
                info = self._call(VOIP_SERVICE, "X_AVM-DE_GetVoIPAccount", NewVoIPAccountIndex=index)
            except (*UNSUPPORTED_ERRORS, *NO_SUCH_ENTRY_ERRORS):
                continue  # indices can have gaps (713)
            lines.append(
                VoipLine(
                    index=index,
                    number=info.get("NewVoIPNumber") or None,
                    status=info.get("NewX_AVM-DE_VoIPStatus") or None,
                )
            )
        return lines

    # ------------------------------------------------------------------
    # Call barring (Rufsperre)
    # ------------------------------------------------------------------

    def get_blocked_numbers(self) -> list[PhonebookContact]:
        """The entries of the box's call barring list."""
        info = self._call(ONTEL_SERVICE, "GetCallBarringList")
        url = info.get("NewPhonebookURL")
        return self._download_phonebook(url) if url else []

    def _blocked_entries(self, number: str) -> list[PhonebookContact]:
        wanted = normalize(number)
        return [
            contact
            for contact in self.get_blocked_numbers()
            if any(normalize(entry.number) == wanted for entry in contact.numbers)
        ]

    def block_number(self, number: str, name: str | None = None) -> bool:
        """Add `number` to the box's call barring; False if it was blocked already.

        The entry has the shape of a phonebook contact
        (TR-064_Contact_SCPD.pdf, SetCallBarringEntry).
        """
        if self._blocked_entries(number):
            return False
        contact = ET.Element("contact")
        person = ET.SubElement(contact, "person")
        ET.SubElement(person, "realName").text = name or number
        telephony = ET.SubElement(contact, "telephony")
        entry = ET.SubElement(telephony, "number", type="home", prio="1")
        entry.text = number
        self._call(
            ONTEL_SERVICE,
            "SetCallBarringEntry",
            NewPhonebookEntryData=_entry_xml(contact),
        )
        return True

    def unblock_number(self, number: str) -> int:
        """Remove `number` from the call barring; returns how many entries went."""
        entries = [contact for contact in self._blocked_entries(number) if contact.uniqueid]
        for contact in entries:
            self._call(
                ONTEL_SERVICE,
                "DeleteCallBarringEntryUID",
                NewPhonebookEntryUniqueID=contact.uniqueid,
            )
        return len(entries)

    # ------------------------------------------------------------------
    # Call list
    # ------------------------------------------------------------------

    def get_call_list(self, days: int, max_entries: int) -> list[CallEntry]:
        try:
            result = self._call(ONTEL_SERVICE, "GetCallList")
        except UNSUPPORTED_ERRORS as err:
            _LOGGER.debug("GetCallList unavailable: %s", redact(err))
            return []
        url = result.get("NewCallListURL")
        if not url:
            return []
        if days:
            url += f"&days={days}"
        if max_entries:
            url += f"&max={max_entries}"
        sid = self._extract_sid(url)
        root = self._xml(url)
        entries: list[CallEntry] = []
        for call_el in root.iter("Call"):
            call_type = _to_int(call_el.findtext("Type"))
            port = call_el.findtext("Port")
            path = call_el.findtext("Path")
            entries.append(
                CallEntry(
                    id=call_el.findtext("Id", default=""),
                    type=call_type,
                    type_name=CALL_TYPE_NAMES.get(call_type, "unknown"),
                    name=call_el.findtext("Name") or None,
                    caller=call_el.findtext("Caller") or None,
                    caller_number=call_el.findtext("CallerNumber") or None,
                    called=call_el.findtext("Called") or None,
                    called_number=call_el.findtext("CalledNumber") or None,
                    device=call_el.findtext("Device") or None,
                    port=port,
                    date=call_el.findtext("Date") or None,
                    duration=call_el.findtext("Duration") or None,
                    count=call_el.findtext("Count") or None,
                    is_fax=port == str(FAX_PORT),
                    is_tam=self._is_tam_port(port),
                    recording_url=self._absolute_url(path, sid) if path else None,
                    path=path or None,
                )
            )
        return entries

    @staticmethod
    def _is_tam_port(port: str | None) -> bool:
        if not port:
            return False
        try:
            port_int = int(port)
        except ValueError:
            return False
        return port_int == TAM_PORT or port_int in TAM_PORT_RANGE

    # ------------------------------------------------------------------
    # Answering machine(s) (TAM)
    # ------------------------------------------------------------------

    def get_tams(self) -> list[Tam]:
        try:
            result = self._call(TAM_SERVICE, "GetList")
        except UNSUPPORTED_ERRORS as err:
            # box/firmware without answering machine support
            _LOGGER.debug("X_AVM-DE_TAM GetList unavailable: %s", redact(err))
            return []
        raw_list = result.get("NewTAMList")
        if not raw_list:
            return []
        root = ET.fromstring(raw_list)
        running = root.findtext("TAMRunning") == "1"
        capacity_str = root.findtext("Capacity")
        capacity_minutes = int(capacity_str) if capacity_str and capacity_str.isdigit() else None
        tams: list[Tam] = []
        for item in root.findall("Item"):
            name = (item.findtext("Name") or "").strip()
            if not name:
                # unconfigured TAM slot
                continue
            index = _to_int(item.findtext("Index"))
            tam = Tam(
                index=index,
                name=name,
                enabled=item.findtext("Enable") == "1",
                running=running,
                capacity_minutes=capacity_minutes,
                messages=self.get_tam_messages(index),
            )
            self._fill_tam_info(tam)
            tams.append(tam)
        return tams

    def _fill_tam_info(self, tam: Tam) -> None:
        """Mode, ring time, numbers and storage of one answering machine."""
        try:
            info = self._call(TAM_SERVICE, "GetInfo", NewIndex=tam.index)
        except UNSUPPORTED_ERRORS as err:
            _LOGGER.debug("X_AVM-DE_TAM GetInfo(%s) unavailable: %s", tam.index, redact(err))
            return
        tam.mode = info.get("NewMode") or None
        ring = str(info.get("NewRingSeconds") or "")
        tam.ring_seconds = int(ring) if ring.isdigit() else None
        tam.phone_numbers = [
            part.strip() for part in str(info.get("NewPhoneNumbers") or "").split(",") if part.strip()
        ]
        tam.stick = info.get("NewStick") or None

    def get_tam_messages(self, index: int) -> list[TamMessage]:
        try:
            result = self._call(TAM_SERVICE, "GetMessageList", NewIndex=index)
        except UNSUPPORTED_ERRORS as err:
            _LOGGER.debug("GetMessageList(%s) unavailable: %s", index, redact(err))
            return []
        url = result.get("NewURL")
        if not url:
            return []
        sid = self._extract_sid(url)
        root = self._xml(url)
        messages: list[TamMessage] = []
        for msg_el in root.iter("Message"):
            # New=1 means unread. AVM's TR-064_TAM.pdf says the opposite,
            # but real boxes do not behave like that (issue #17).
            is_new = msg_el.findtext("New") == "1"
            path = msg_el.findtext("Path")
            messages.append(
                TamMessage(
                    index=_to_int(msg_el.findtext("Index")),
                    tam=_to_int(msg_el.findtext("Tam"), default=index),
                    name=msg_el.findtext("Name") or None,
                    number=msg_el.findtext("Number") or None,
                    called=msg_el.findtext("Called") or None,
                    date=msg_el.findtext("Date") or None,
                    duration=msg_el.findtext("Duration") or None,
                    new=is_new,
                    inbook=msg_el.findtext("Inbook") == "1",
                    download_url=self._absolute_url(path, sid) if path else None,
                    path=path or None,
                )
            )
        return messages

    def set_tam_enable(self, index: int, enable: bool) -> None:
        self._call(TAM_SERVICE, "SetEnable", NewIndex=index, NewEnable=int(enable))

    def mark_message(self, index: int, message_index: int, read: bool = True) -> None:
        self._call(
            TAM_SERVICE,
            "MarkMessage",
            NewIndex=index,
            NewMessageIndex=message_index,
            NewMarkedAsRead=int(read),
        )

    def delete_message(self, index: int, message_index: int) -> None:
        self._call(
            TAM_SERVICE,
            "DeleteMessage",
            NewIndex=index,
            NewMessageIndex=message_index,
        )

    def set_dial_phone(self, phone: str) -> None:
        """Make `phone` (a name from get_dial_phones) the dial help's phone."""
        if phone not in self.get_dial_phones():
            raise ValueError(f"Unknown phone: {phone}")
        self._call(VOIP_SERVICE, "X_AVM-DE_DialSetConfig", **{"NewX_AVM-DE_PhoneName": phone})

    def dial(self, number: str, phone: str | None = None) -> None:
        """Start a call from the box's dial help (Wählhilfe).

        The dial help has to be enabled on the box (Telefonie > Telefoniegeräte);
        the phone it rings first is the one chosen there, or `phone` (a name
        from get_dial_phones) for this one call: the box's own choice is put
        back afterwards.
        """
        if phone is None:
            self._dial(number)
            return
        if phone not in self.get_dial_phones():
            raise ValueError(f"Unknown phone: {phone}")
        previous = self._call(VOIP_SERVICE, "X_AVM-DE_DialGetConfig").get("NewX_AVM-DE_PhoneName")
        self._call(VOIP_SERVICE, "X_AVM-DE_DialSetConfig", **{"NewX_AVM-DE_PhoneName": phone})
        try:
            self._dial(number)
        finally:
            if previous and previous != phone:
                try:
                    self._call(
                        VOIP_SERVICE, "X_AVM-DE_DialSetConfig", **{"NewX_AVM-DE_PhoneName": previous}
                    )
                except (FritzConnectionException, requests.RequestException, OSError) as err:
                    _LOGGER.warning("Could not restore the dial help phone: %s", redact(err))

    def _dial(self, number: str) -> None:
        self._call(VOIP_SERVICE, "X_AVM-DE_DialNumber", **{"NewX_AVM-DE_PhoneNumber": number})

    def get_dial_phones(self) -> list[str]:
        """Names of the phones the dial help can ring."""
        names: list[str] = []
        for index in range(MAX_PHONE_PORTS):
            try:
                name = self._call(VOIP_SERVICE, "X_AVM-DE_GetPhonePort", NewIndex=index).get(
                    "NewX_AVM-DE_PhoneName"
                )
            except OSError:
                # A box that does not answer at all (timeouts included) would
                # cost the full timeout for every one of the ports.
                raise
            except GROUP_ERRORS:
                continue  # the index range starts at 1 on a real box; gaps are possible
            if name and name not in names:
                names.append(name)
        return names

    def probe_phones(self) -> dict[str, Any]:
        """The raw answers of the box to every phone request, for diagnosis.

        What the integration reads is a reading of these answers; when a box
        shows a phone wrongly, this is what to look at. Passwords, SIP
        credentials and client ids are left out.
        """
        def ask(service: str, action: str, **arguments: Any) -> Any:
            try:
                reply = self._call(service, action, **arguments)
            except Exception as err:  # noqa: BLE001
                return {"error": describe_error(err)}
            return {
                k: _without_xml_secrets(v) if isinstance(v, str) and v.lstrip().startswith("<") else v
                for k, v in reply.items()
                if not _SECRET_FIELD.search(k)
            }

        result: dict[str, Any] = {
            "dial_config": ask(VOIP_SERVICE, "X_AVM-DE_DialGetConfig"),
            "phone_ports": {
                str(i): ask(VOIP_SERVICE, "X_AVM-DE_GetPhonePort", NewIndex=i)
                for i in range(12)
            },
            "clients": ask(VOIP_SERVICE, "X_AVM-DE_GetClients"),
        }
        dect_count = _to_int(
            str(self._call_quiet(DECT_SERVICE, "GetNumberOfDectEntries", "NewNumberOfEntries"))
        )
        result["dect"] = [
            ask(DECT_SERVICE, "GetGenericDectEntry", NewIndex=i)
            for i in range(min(dect_count, MAX_DECT_HANDSETS))
        ]
        return result

    def _call_quiet(self, service: str, action: str, key: str) -> Any:
        try:
            return self._call(service, action).get(key)
        except Exception:  # noqa: BLE001
            return None

    def get_dect_handsets(self) -> list[dict[str, Any]]:
        """The DECT handsets and whether each has a radio link right now.

        AVM: "active" = currently connected. A resting handset (DECT Eco)
        reports inactive, so this is no measure of being reachable."""
        handsets: list[dict[str, Any]] = []
        count = _to_int(
            str(self._call(DECT_SERVICE, "GetNumberOfDectEntries").get("NewNumberOfEntries"))
        )
        for index in range(min(count, MAX_DECT_HANDSETS)):
            entry = self._call(DECT_SERVICE, "GetGenericDectEntry", NewIndex=index)
            if any(
                str(entry.get(key) or "").lower().startswith(_DECT_NON_PHONES)
                for key in ("NewModel", "NewName")
            ):
                continue
            handsets.append(
                {
                    "id": str(entry.get("NewID") or index),
                    "name": entry.get("NewName"),
                    "model": entry.get("NewModel") or None,
                    "active": str(entry.get("NewActive")).lower() in ("1", "true"),
                }
            )
        return handsets

    def get_phones(self) -> Phones:
        """The telephones of the box. Each group is optional: a box without
        DECT or IP phones just leaves it empty."""
        phones = Phones()
        try:
            phones.dial_phones = self.get_dial_phones()
        except OSError:
            raise  # no answer: keep the last read and try again next poll
        except GROUP_ERRORS as err:
            _LOGGER.debug("Wählhilfe-Telefone nicht lesbar: %s", redact(err))
        try:
            phones.dial_phone = (
                self._call(VOIP_SERVICE, "X_AVM-DE_DialGetConfig").get("NewX_AVM-DE_PhoneName")
                or None
            )
        except GROUP_ERRORS as err:
            _LOGGER.debug("Telefongruppe nicht lesbar: %s", redact(err))
        try:
            phones.dect = self.get_dect_handsets()
        except GROUP_ERRORS as err:
            _LOGGER.debug("Telefongruppe nicht lesbar: %s", redact(err))
        try:
            raw = self._call(VOIP_SERVICE, "X_AVM-DE_GetClients").get("NewX_AVM-DE_ClientList")
            root = ET.fromstring(raw) if raw else None
            # Only the phones themselves: a number list may nest its own Items.
            items = (root.findall("Item") or list(root.iter("Item"))) if root is not None else []
            for item in items:
                phones.ip.append(
                    {
                        "name": _field(item, "PhoneName"),
                        "number": _field(item, "OutGoingNumber"),
                        "internal_number": _field(item, "InternalNumber"),
                        "incoming_numbers": _incoming_numbers(
                            item.find("InComingNumbers")
                            if item.find("InComingNumbers") is not None
                            else item.find("X_AVM-DE_InComingNumbers")
                        ),
                    }
                )
        except (GROUP_ERRORS + (ET.ParseError,)) as err:
            _LOGGER.debug("Telefongruppe nicht lesbar: %s", redact(err))
        return phones

    def hangup(self) -> None:
        """Cancel the call setup started by dial()."""
        self._call(VOIP_SERVICE, "X_AVM-DE_DialHangup")

    def download(self, url: str) -> bytes:
        """Download a resource URL (e.g. a TAM recording) using the
        authenticated TR-064 session."""
        try:
            # The lock covers the request only: reading the body can take
            # minutes, and polling and every service call would wait behind it.
            with self._lock:
                response = self.fc.session.get(url, timeout=30, stream=True)
            with response:
                response.raise_for_status()
                return self._read_limited(response)
        except RecordingTooLarge:
            raise
        except requests.exceptions.HTTPError as err:
            status = err.response.status_code if err.response is not None else "?"
            raise ValueError(
                f"Aufnahme konnte nicht heruntergeladen werden (HTTP {status}) - "
                "möglicherweise wurde die Nachricht zwischenzeitlich gelöscht "
                "oder enthält keine Sprachaufnahme."
            ) from err

    @staticmethod
    def _read_limited(response: requests.Response) -> bytes:
        """The body of a response, refused as soon as it exceeds the limit."""
        too_large = RecordingTooLarge(
            "Die Aufnahme ist größer als "
            f"{MAX_RECORDING_BYTES // (1024 * 1024)} MB und wird nicht geladen"
        )
        declared = response.headers.get("Content-Length", "")
        if declared.isdigit() and int(declared) > MAX_RECORDING_BYTES:
            raise too_large
        # The request timeout applies to each socket read, not to the whole
        # transfer; a box trickling data would hold the connection for good.
        deadline = time.monotonic() + DOWNLOAD_DEADLINE
        body = bytearray()
        for chunk in response.iter_content(chunk_size=64 * 1024):
            if time.monotonic() > deadline:
                raise requests.exceptions.Timeout("Die Aufnahme wird zu langsam übertragen")
            body += chunk
            if len(body) > MAX_RECORDING_BYTES:
                raise too_large
        return bytes(body)

    # ------------------------------------------------------------------

    @staticmethod
    def _extract_sid(url: str) -> str | None:
        """Pull the "sid" query parameter out of a list URL (CallListURL /
        TAM GetMessageList's NewURL / PhonebookURL).

        AVM's own docs (TR-064_Contact_SCPD.pdf table 18/23, TR-064_TAM.pdf
        table 6) list "sid" as a supported parameter of these URLs, and the
        box embeds a valid one when it generates them. File references
        *inside* the downloaded XML (a message's Path, a contact's
        imageURL) are bare paths without their own sid though (see this
        same PDFs' XML examples) - reusing the list URL's sid is required
        to actually download them, digest auth alone is not sufficient for
        these particular endpoints.
        """
        query = urlparse(url).query
        values = parse_qs(query).get("sid")
        return values[0] if values else None

    def _absolute_url(self, path: str | None, sid: str | None = None) -> str | None:
        """Resolve a relative download.lua path returned inside phonebook /
        call-list / TAM XML content into an absolute URL, using the same
        host and port as the TR-064 connection (TR-064_Contact_SCPD.pdf,
        section 5.1.1.1 / 5.2.1.1)."""
        if not path:
            return None
        if path.startswith("http://") or path.startswith("https://"):
            return path
        # AVM reports an empty/"/"-only Path for messages without an actual
        # recording (e.g. an immediate hang-up with 0:00 duration) - without
        # this guard that turns into a request to the bare host:port, which
        # 404s with no useful information.
        if not path.startswith("/") or path.strip("/") == "":
            return None
        protocol = "https" if self._use_tls else "http"
        url = f"{protocol}://{self._host}:{self.fc.port}{path}"
        if sid:
            separator = "&" if "?" in path else "?"
            url = f"{url}{separator}sid={sid}"
        return url
