"""Constants for the FRITZ!Box phone integration."""

DOMAIN = "fritzbox_phone"

CONF_USE_TLS = "use_tls"
CONF_CALL_LIST_DAYS = "call_list_days"
CONF_CALL_LIST_MAX = "call_list_max"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_ENABLE_CALLMONITOR = "enable_call_monitor"
CONF_CALLMONITOR_PORT = "callmonitor_port"
CONF_PREFIXES = "prefixes"
CONF_PHONEBLOCK_ENABLED = "phoneblock_enabled"
CONF_PHONEBLOCK_USERNAME = "phoneblock_username"
CONF_PHONEBLOCK_PASSWORD = "phoneblock_password"
CONF_PHONEBLOCK_THRESHOLD = "phoneblock_spam_threshold"
CONF_REVERSE_LOOKUP_ENABLED = "reverse_lookup_enabled"
CONF_HIDDEN_PHONES = "hidden_phones"
CONF_PRIVACY_MODE = "privacy_mode"
CONF_PER_NUMBER_SENSORS = "per_number_sensors"
CONF_CALL_HISTORY_DAYS = "call_history_days"

DEFAULT_CALL_LIST_DAYS = 7
DEFAULT_CALL_LIST_MAX = 50
DEFAULT_SCAN_INTERVAL = 120
DEFAULT_ENABLE_CALLMONITOR = True
# CallMonitor protocol port. Must be activated once per box by dialing
# #96*5* from any connected phone (deactivate with #96*4*).
DEFAULT_CALLMONITOR_PORT = 1012
DEFAULT_PHONEBLOCK_ENABLED = False
DEFAULT_PHONEBLOCK_THRESHOLD = 50
DEFAULT_COUNTRY_PREFIX = "+49"
# The phonebooks change rarely and downloading them (plus their images)
# every poll is the most expensive part of an update.
PHONEBOOK_REFRESH_INTERVAL = 900  # seconds
DEFAULT_REVERSE_LOOKUP_ENABLED = False
DEFAULT_PRIVACY_MODE = False
# The call list is split per own number on its own; the other sensors only on request.
DEFAULT_PER_NUMBER_SENSORS = False
# Opt-in call history (history.py): 0 = off, nothing is written to disk.
DEFAULT_CALL_HISTORY_DAYS = 0
MAX_CALL_HISTORY_DAYS = 365

# X_AVM-DE_OnTel CallList "Type" values (TR-064_Contact_SCPD.pdf, table 70)
CALL_TYPE_NAMES = {
    1: "incoming",
    2: "missed",
    3: "outgoing",
    9: "active_incoming",
    10: "rejected_incoming",
    11: "active_outgoing",
}
MISSED_CALL_TYPE = 2
OUTGOING_CALL_TYPE = 3

# Port values that identify fax / answering-machine calls in the call list
# (TR-064_Contact_SCPD.pdf, section 5.2 Call List Content).
FAX_PORT = 5
TAM_PORT = 6
TAM_PORT_RANGE = range(40, 50)

ATTR_MESSAGE_INDEX = "message_index"
ATTR_READ = "read"
ATTR_MESSAGE_KEY = "message_key"
ATTR_MEDIA_PLAYER = "media_player"

ATTR_NUMBER = "number"
ATTR_MAX_RING_SECONDS = "max_ring_seconds"
ATTR_PHONE = "phone"
ATTR_NAME = "name"
ATTR_PHONEBOOK_ID = "phonebook_id"

SERVICE_DIAL = "dial"
SERVICE_CALL_PHONE = "call_phone"
ATTR_TARGET_PHONE = "target_phone"
SERVICE_HANGUP = "hangup"
SERVICE_TURN_ON_FOR = "turn_on_for"
ATTR_MINUTES = "minutes"
SERVICE_LOOKUP_NUMBER = "lookup_number"
SERVICE_PROBE_PHONES = "probe_phones"
SERVICE_ADD_CONTACT = "add_contact"
SERVICE_ADD_NUMBER = "add_number_to_contact"
SERVICE_UPDATE_CONTACT = "update_contact"
SERVICE_DELETE_CONTACT = "delete_contact"
ATTR_NUMBERS = "numbers"
ATTR_EMAILS = "emails"
ATTR_VIP = "vip"
ATTR_CONTACT_ID = "contact_id"
ATTR_NUMBER_TYPE = "number_type"
NUMBER_TYPES = ["home", "mobile", "work", "fax_work", "other"]
SERVICE_BLOCK_NUMBER = "block_number"
SERVICE_UNBLOCK_NUMBER = "unblock_number"
SERVICE_MARK_MESSAGE_READ = "mark_message_read"
SERVICE_MARK_CALLS_SEEN = "mark_calls_seen"
SERVICE_DELETE_MESSAGE = "delete_message"
SERVICE_PLAY_MESSAGE = "play_message"

# Authenticated delivery of answering machine recordings (views.py).
# A recording larger than this is refused instead of being held in memory
# (an answering machine message is a few hundred KB to a few MB), and at
# most this many are fetched from the box at the same time.
MAX_RECORDING_BYTES = 25 * 1024 * 1024
MAX_PARALLEL_RECORDINGS = 2
RECORDING_URL_TEMPLATE = "/api/fritzbox_phone/recording/{entry_id}/{tam_index}/{message_index}"
RECORDING_URL_PATTERN = "/api/fritzbox_phone/recording/{entry_id}/{tam_index}/{message_index}"

# Lovelace card frontend resource, served from the integration's www/ folder.
CARD_JS_FILENAME = "fritzbox-phone-card.js"
CARD_JS_URL = "/fritzbox_phone_static/fritzbox-phone-card.js"

# CallMonitor sensor states (mirrors homeassistant.components.fritzbox_callmonitor)
CALLMONITOR_STATE_IDLE = "idle"
CALLMONITOR_STATE_RINGING = "ringing"
CALLMONITOR_STATE_DIALING = "dialing"
CALLMONITOR_STATE_TALKING = "talking"

# Events fired by this integration. They exist so that Home Assistant's
# logbook can put a human-readable reason ("Was ist passiert") on the
# entity state changes they cause: every event is fired with a fresh
# Context that the affected entity then adopts before writing its state,
# and logbook.py turns the event back into German plain text.
#
# On purpose the payloads carry no entity_id: an entity-filtered logbook
# query matches external events by event_data.entity_id, so including it
# would list every event a second time next to the state change it
# already explains. Use `config_entry_id`/`host` to filter in automations.
EVENT_CALL = f"{DOMAIN}_call"
EVENT_CALL_LIST_CHANGED = f"{DOMAIN}_call_list_changed"
EVENT_MISSED_CALL = f"{DOMAIN}_missed_call"
EVENT_TAM_MESSAGE = f"{DOMAIN}_tam_message"
EVENT_NUMBER_BLOCKED = f"{DOMAIN}_number_blocked"
EVENT_NUMBER_UNBLOCKED = f"{DOMAIN}_number_unblocked"

# Context keys under which the coordinator parks the Context belonging to
# a just-fired event, for the matching entity to pick up (see
# FritzBoxPhoneEntity._handle_coordinator_update).
CONTEXT_KEY_CALL_LIST = "call_list"
CONTEXT_KEY_MISSED_CALLS = "missed_calls"
CONTEXT_KEY_TAM = "tam_{}"
