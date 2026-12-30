/**
 * fritzbox-phone-card
 *
 * Lovelace custom card for the "fritzbox_phone" integration. Detects from
 * the configured entity what to show:
 *   - call list / missed calls  (`calls` attribute)      -> call log
 *   - answering machine         (`messages` attribute)   -> messages
 *   - phonebook                 (`contacts` attribute)   -> searchable contacts
 *   - call monitor              (idle/ringing/dialing/talking) -> current call
 *
 * Everything that comes from a call (names, numbers, lookups) is rendered as
 * text, never as HTML. A redraw (new state from Home Assistant) keeps what the
 * user was doing: opened rows, legend filters, a pending delete confirmation
 * and - above all - audio that is playing.
 */

const CARD_TAG = "fritzbox-phone-card";
const EDITOR_TAG = "fritzbox-phone-card-editor";

const DEFAULT_ROWS = 8;
// A signed recording URL is valid for an hour; reuse it for a bit less.
const SIGN_EXPIRES_SECONDS = 3600;
const SIGN_REUSE_MS = 50 * 60 * 1000;
// How long a tapped row in privacy mode stays readable.
const REVEAL_MS = 15 * 1000;

const TEXTS = {
  de: {
    choose_entity:
      "Bitte eine Entität auswählen (Anrufliste, Anrufbeantworter, Telefonbuch oder Anrufmonitor der Integration).",
    entity_missing: "Entität {entity} nicht gefunden.",
    entity_unavailable: "Entität {entity} ist nicht verfügbar.",
    stale: "Verbindung zur FRITZ!Box unterbrochen – Stand {time}",
    offline_action: "Nicht möglich, solange die Verbindung zur FRITZ!Box unterbrochen ist",
    wrong_entity:
      "Diese Entität liefert weder Anrufe, Nachrichten, Kontakte noch einen Anrufmonitor-Status - falsche Entität ausgewählt?",
    today: "heute",
    yesterday: "gestern",
    type_incoming: "Eingehend",
    type_outgoing: "Ausgehend",
    type_missed: "Verpasst",
    type_active_incoming: "Aktiv eingehend",
    type_rejected_incoming: "Abgewiesen",
    type_active_outgoing: "Aktiv ausgehend",
    cm_ringing: "Klingelt",
    cm_dialing: "Wählt",
    cm_talking: "Gespräch",
    cm_idle: "Kein aktiver Anruf",
    last_call: "Letzter Anruf: {name}",
    unknown: "Unbekannt",
    unknown_number: "Unbekannt ({number})",
    spam: "Spam",
    vip: "VIP",
    legend_out: "Ausgehend",
    legend_in: "Eingehend",
    legend_miss: "Verpasst",
    legend_ab: "AB",
    no_calls: "Keine Anrufe",
    no_filter_match: "Keine Anrufe für diese Auswahl",
    no_messages: "Keine Nachrichten",
    all_read: "Alles gelesen",
    n_new: "{n} neu",
    stats: "Heute: {calls} Anrufe, {missed} verpasst",
    stats_one: "Heute: 1 Anruf, {missed} verpasst",
    stats_none: "Heute: keine Anrufe",
    stats_days: "Letzte {days} Tage: {calls} Anrufe, {missed} verpasst",
    stats_one_days: "Letzte {days} Tage: 1 Anruf, {missed} verpasst",
    stats_none_days: "Letzte {days} Tage: keine Anrufe",
    stats_all: "Insgesamt: {calls} Anrufe, {missed} verpasst",
    stats_one_all: "Insgesamt: 1 Anruf, {missed} verpasst",
    no_period_match: "Keine Anrufe in diesem Zeitraum",
    show_all_calls: "Alle anzeigen",
    period_all: "Alle",
    period_today: "Heute",
    period_week: "7 Tage",
    period_month: "30 Tage",
    bar_title: "{date}: {calls} Anrufe, {missed} verpasst",
    bar_title_one: "{date}: 1 Anruf, {missed} verpasst",
    d_call_type: "Anruftyp",
    d_number: "Rufnummer",
    d_begin: "Beginn",
    d_end: "Ende",
    d_duration: "Dauer",
    dur_m: "{m} Min.",
    dur_lt1: "< 1 Min.",
    dur_h: "{h} Std.",
    dur_hm: "{h} Std. {m} Min.",
    d_place: "Ort/Land",
    d_own_extension: "Eigene Nebenstelle",
    d_own_number: "Eigene Nummer",
    d_fax: "Fax",
    d_tam: "Anrufbeantworter",
    d_message: "Nachricht",
    d_status: "Status",
    d_in_phonebook: "In Telefonbuch",
    d_spam_probability: "Spam-Wahrscheinlichkeit",
    d_rating: "Einstufung",
    d_phoneblock_place: "Ort (PhoneBlock)",
    d_source: "Quelle",
    d_category: "Kategorie",
    yes: "Ja",
    no: "Nein",
    msg_new: "Neu",
    msg_read: "Gelesen",
    source_tellows: "Tellows (Online-Rückwärtssuche)",
    rating_A_LEGITIMATE: "Unauffällig",
    rating_B_MISSED: "Negativ bewertet",
    rating_C_PING: "Ping-Anruf",
    rating_D_POLL: "Umfrage",
    rating_E_ADVERTISING: "Werbung",
    rating_F_GAMBLE: "Gewinnspiel",
    rating_G_FRAUD: "Betrugsversuch",
    play: "Abspielen",
    pause: "Pause",
    delete: "Löschen",
    cancel: "Abbrechen",
    confirm_delete: "Nachricht endgültig löschen?",
    seek: "Position in der Aufnahme",
    err_load: "Fehler beim Laden der Nachricht: {error}",
    err_delete: "Fehler beim Löschen: {error}",
    err_mark_read: "Die Nachricht wird abgespielt, konnte aber nicht als gelesen markiert werden: {error}",
    no_recording: "Zu dieser Nachricht gibt es keine Aufnahme.",
    callback: "Zurückrufen",
    redial: "Erneut anrufen",
    call: "Anrufen",
    dial_started: "Wählhilfe gestartet - das Telefon klingelt gleich.",
    dial_failed: "Anruf konnte nicht gestartet werden: {error}",
    block: "Sperren",
    confirm_block: "{number} in der FRITZ!Box sperren?",
    blocked: "{number} ist gesperrt.",
    block_failed: "Sperren fehlgeschlagen: {error}",
    add_contact: "Ins Telefonbuch",
    contact_prompt: "Name für {number}:",
    save: "Speichern",
    show_more: "{n} weitere anzeigen",
    only_new: "Nur neue Nachrichten anzeigen",
    show_all: "Wieder alles anzeigen",
    show_less: "Weniger anzeigen",
    contact_added: "{name} wurde ins Telefonbuch aufgenommen.",
    contact_failed: "Kontakt konnte nicht angelegt werden: {error}",
    search: "Kontakte durchsuchen",
    no_contacts: "Keine Kontakte",
    no_matches: "Keine Treffer",
    more_contacts: "{n} weitere - die Suche eingrenzen",
    contacts_count: "{n} Kontakte",
    contacts_count_one: "1 Kontakt",
    card_name: "FRITZ!Box Anrufliste / Anrufbeantworter / Telefonbuch / Anrufmonitor",
    card_description:
      "Zeigt Anrufliste, Anrufbeantworter-Nachrichten, Telefonbuch oder den aktiven Anruf einer fritzbox_phone-Entität, inkl. Abspielen, Löschen und Rückruf.",
    e_entity: "Entität",
    e_title: "Titel (optional, Standard: Name der Entität)",
    e_rows: "Anzahl Zeilen",
    e_show_legend: "Filter-Legende anzeigen",
    e_hidden_types: "Beim Öffnen ausgeblendet (Filter vorbelegen, braucht die Legende)",
    e_new_calls_entity: "Sensor „Neue Anrufe“ (optional) - hebt neue Anrufe in der Liste hervor",
    e_mark_seen_entity: "Button „Anrufe als gesehen markieren“ (optional) - wird gedrückt, sobald die Liste angezeigt wird",
    e_show_stats: "Zusammenfassung anzeigen (heute, 7 oder 30 Tage)",
    e_show_dial: "Anruf-Knöpfe anzeigen",
    e_dial_phone: "Telefon für Rückrufe",
    e_dial_phone_box: "Wie an der Box eingestellt",
    e_show_manage: "Knöpfe zum Sperren und Speichern anzeigen",
    e_tam_entity:
      "Verknüpfter Anrufbeantworter (optional) - zeigt dessen Nachrichten in derselben Karte",
    e_mark_read_on_play: "Beim Abspielen als gelesen markieren",
    e_tap_action: "Antippen",
    e_calls_entity: "Anrufliste (optional) - zeigt ohne eigenen letzten Anruf deren neuesten Eintrag",
    e_tap_expand: "Details aufklappen",
    e_tap_more_info: "Entität öffnen",
    e_privacy: "Namen und Nummern verbergen",
    e_privacy_auto: "Wie in der Integration eingestellt",
    e_privacy_on: "Immer verbergen",
    e_privacy_off: "Nie verbergen",
    hidden: "Verdeckt - zum Anzeigen antippen",
  },
  en: {
    choose_entity:
      "Please choose an entity (call list, answering machine, phonebook or call monitor of the integration).",
    entity_missing: "Entity {entity} not found.",
    entity_unavailable: "Entity {entity} is unavailable.",
    stale: "Connection to the FRITZ!Box lost – as of {time}",
    offline_action: "Not possible while the connection to the FRITZ!Box is lost",
    wrong_entity:
      "This entity provides neither calls, messages, contacts nor a call monitor state - wrong entity selected?",
    today: "today",
    yesterday: "yesterday",
    type_incoming: "Incoming",
    type_outgoing: "Outgoing",
    type_missed: "Missed",
    type_active_incoming: "Active incoming",
    type_rejected_incoming: "Rejected",
    type_active_outgoing: "Active outgoing",
    cm_ringing: "Ringing",
    cm_dialing: "Dialing",
    cm_talking: "In a call",
    cm_idle: "No active call",
    last_call: "Last call: {name}",
    unknown: "Unknown",
    unknown_number: "Unknown ({number})",
    spam: "Spam",
    vip: "VIP",
    legend_out: "Outgoing",
    legend_in: "Incoming",
    legend_miss: "Missed",
    legend_ab: "Voicemail",
    no_calls: "No calls",
    no_filter_match: "No calls match this selection",
    no_messages: "No messages",
    all_read: "All read",
    n_new: "{n} new",
    stats: "Today: {calls} calls, {missed} missed",
    stats_one: "Today: 1 call, {missed} missed",
    stats_none: "Today: no calls",
    stats_days: "Last {days} days: {calls} calls, {missed} missed",
    stats_one_days: "Last {days} days: 1 call, {missed} missed",
    stats_none_days: "Last {days} days: no calls",
    stats_all: "All: {calls} calls, {missed} missed",
    stats_one_all: "All: 1 call, {missed} missed",
    no_period_match: "No calls in this period",
    show_all_calls: "Show all",
    period_all: "All",
    period_today: "Today",
    period_week: "7 days",
    period_month: "30 days",
    bar_title: "{date}: {calls} calls, {missed} missed",
    bar_title_one: "{date}: 1 call, {missed} missed",
    d_call_type: "Call type",
    d_number: "Phone number",
    d_begin: "Start",
    d_end: "End",
    d_duration: "Duration",
    dur_m: "{m} min",
    dur_lt1: "< 1 min",
    dur_h: "{h} h",
    dur_hm: "{h} h {m} min",
    d_place: "Place/country",
    d_own_extension: "Own extension",
    d_own_number: "Own number",
    d_fax: "Fax",
    d_tam: "Answering machine",
    d_message: "Message",
    d_status: "Status",
    d_in_phonebook: "In phonebook",
    d_spam_probability: "Spam probability",
    d_rating: "Rating",
    d_phoneblock_place: "Place (PhoneBlock)",
    d_source: "Source",
    d_category: "Category",
    yes: "Yes",
    no: "No",
    msg_new: "New",
    msg_read: "Read",
    source_tellows: "Tellows (online reverse lookup)",
    rating_A_LEGITIMATE: "Legitimate",
    rating_B_MISSED: "Rated negatively",
    rating_C_PING: "Ping call",
    rating_D_POLL: "Survey",
    rating_E_ADVERTISING: "Advertising",
    rating_F_GAMBLE: "Gambling",
    rating_G_FRAUD: "Fraud attempt",
    play: "Play",
    pause: "Pause",
    delete: "Delete",
    cancel: "Cancel",
    confirm_delete: "Delete this message for good?",
    seek: "Position in the recording",
    err_load: "Could not load the message: {error}",
    err_delete: "Could not delete: {error}",
    err_mark_read: "The message is playing but could not be marked as read: {error}",
    no_recording: "This message has no recording.",
    callback: "Call back",
    redial: "Call again",
    call: "Call",
    dial_started: "Dial help started - your phone is about to ring.",
    dial_failed: "Could not start the call: {error}",
    block: "Block",
    confirm_block: "Block {number} on the FRITZ!Box?",
    blocked: "{number} is blocked.",
    block_failed: "Could not block: {error}",
    add_contact: "Add to phonebook",
    contact_prompt: "Name for {number}:",
    save: "Save",
    show_more: "Show {n} more",
    only_new: "Show new messages only",
    show_all: "Show everything again",
    show_less: "Show less",
    contact_added: "{name} was added to the phonebook.",
    contact_failed: "Could not create the contact: {error}",
    search: "Search contacts",
    no_contacts: "No contacts",
    no_matches: "No matches",
    more_contacts: "{n} more - narrow the search",
    contacts_count: "{n} contacts",
    contacts_count_one: "1 contact",
    card_name: "FRITZ!Box call list / answering machine / phonebook / call monitor",
    card_description:
      "Shows the call list, answering machine messages, phonebook or the active call of a fritzbox_phone entity, with play, delete and call back.",
    e_entity: "Entity",
    e_title: "Title (optional, default: entity name)",
    e_rows: "Number of rows",
    e_show_legend: "Show filter legend",
    e_hidden_types: "Hidden when opened (preset filters, needs the legend)",
    e_new_calls_entity: "\"New calls\" sensor (optional) - highlights new calls in the list",
    e_mark_seen_entity: "\"Mark calls as seen\" button (optional) - pressed once the list is shown",
    e_show_stats: "Show the summary (today, 7 or 30 days)",
    e_show_dial: "Show call buttons",
    e_dial_phone: "Phone for call backs",
    e_dial_phone_box: "As set on the box",
    e_show_manage: "Show block and save-contact buttons",
    e_tam_entity:
      "Linked answering machine (optional) - shows its messages in the same card",
    e_mark_read_on_play: "Mark as read when played",
    e_tap_action: "Tapping",
    e_calls_entity: "Call list (optional) - its newest entry is shown while the monitor has no last call",
    e_tap_expand: "Expand details",
    e_tap_more_info: "Open the entity",
    e_privacy: "Hide names and numbers",
    e_privacy_auto: "As set in the integration",
    e_privacy_on: "Always hide",
    e_privacy_off: "Never hide",
    hidden: "Hidden - tap to show",
  },
};

// The card follows Home Assistant's UI language; German and English are
// available, everything else falls back to English.
function makeTranslator(hass) {
  const raw = (hass && ((hass.locale && hass.locale.language) || hass.language)) || "en";
  const lang = String(raw).toLowerCase().startsWith("de") ? "de" : "en";
  const table = TEXTS[lang];
  const t = (key, vars) => {
    let text = table[key] ?? TEXTS.en[key] ?? key;
    if (vars) {
      for (const [name, value] of Object.entries(vars)) {
        text = text.split(`{${name}}`).join(String(value));
      }
    }
    return text;
  };
  t.lang = lang;
  return t;
}

const STYLE_CSS = `
  :host {
    display: block;
    /* Theme status colors are often pastel; mixing in the text color keeps
       them recognizable but readable on both light and dark backgrounds. */
    --fb-c-out: color-mix(in srgb, var(--success-color, #2e9e5b) 62%, var(--primary-text-color, #000));
    --fb-c-in: color-mix(in srgb, var(--info-color, #2f80ed) 62%, var(--primary-text-color, #000));
    --fb-c-miss: color-mix(in srgb, var(--error-color, #d93a3a) 70%, var(--primary-text-color, #000));
    --fb-c-ab: color-mix(in srgb, var(--warning-color, #d9901a) 55%, var(--primary-text-color, #000));
  }
  ha-card { overflow: hidden; }
  .fb-header {
    display: flex; align-items: baseline; justify-content: space-between;
    padding: 16px 16px 8px;
  }
  .fb-header h2 {
    margin: 0; font-size: 18px; font-weight: 500; letter-spacing: -0.012em;
  }
  .fb-pill {
    font-size: 11.5px; font-weight: 600;
    color: color-mix(in srgb, var(--warning-color, #c98a1f) 40%, var(--primary-text-color, #000));
    background: color-mix(in srgb, var(--warning-color, #c98a1f) 20%, transparent);
    padding: 3px 9px; border-radius: 999px; white-space: nowrap;
  }
  /* With new messages the pill is a button that filters the list to them. */
  button.fb-pill {
    display: inline-flex; align-items: center; gap: 4px; position: relative;
    font-family: inherit; line-height: inherit; border: 1px solid transparent; cursor: pointer;
  }
  button.fb-pill::after { content: ""; position: absolute; inset: -8px; }
  button.fb-pill:hover, button.fb-pill[aria-pressed="true"] {
    border-color: color-mix(in srgb, var(--warning-color, #c98a1f) 70%, transparent);
  }
  button.fb-pill[aria-pressed="true"] {
    background: color-mix(in srgb, var(--warning-color, #c98a1f) 38%, transparent);
  }
  button.fb-pill ha-icon { --mdc-icon-size: 13px; }
  .fb-content { padding: 0 16px 16px; }
  .fb-stale {
    display: flex; align-items: center; gap: 8px; margin: 0 0 8px; padding: 6px 10px;
    border-radius: 8px; font-size: 12px; color: var(--primary-text-color);
    background: color-mix(in srgb, var(--warning-color, #c98a1f) 22%, transparent);
  }
  .fb-stale ha-icon { --mdc-icon-size: 16px; flex-shrink: 0; }
  .fb-empty {
    padding: 16px 0; color: var(--secondary-text-color); font-size: 13px;
  }

  .fb-legend { display: flex; gap: 14px; flex-wrap: wrap; margin: 0 0 8px; }
  .fb-legend-item {
    display: inline-flex; align-items: center; gap: 6px; font: inherit; font-size: 12px;
    color: var(--primary-text-color); background: none; border: none; cursor: pointer;
    padding: 3px 6px; margin: -3px -6px; border-radius: 6px; -webkit-tap-highlight-color: transparent;
  }
  .fb-legend-item:hover { background: var(--secondary-background-color); }
  .fb-legend-item i { width: 10px; height: 10px; border-radius: 50%; display: inline-block; background: currentColor; }
  .fb-legend-item.fb-out i { color: var(--fb-c-out); }
  .fb-legend-item.fb-in i { color: var(--fb-c-in); }
  .fb-legend-item.fb-miss i { color: var(--fb-c-miss); }
  .fb-legend-item.fb-ab i { color: var(--fb-c-ab); }
  .fb-legend-item.inactive { opacity: .4; }
  .fb-row.fb-limit-hidden { display: none; }

  .fb-list { display: flex; flex-direction: column; }
  .fb-row {
    display: grid; grid-template-columns: 30px minmax(0, 1fr) auto; align-items: center; gap: 10px;
    padding: 8px 2px; border-top: 1px solid var(--divider-color);
  }
  .fb-row:first-child { border-top: none; }
  .fb-calls-body .fb-row { cursor: pointer; }
  .fb-calls-body .fb-row:hover { background: var(--secondary-background-color); }
  .fb-calls-body .fb-name { font-weight: 700; }

  .fb-icon {
    width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center;
    justify-content: center; background: var(--secondary-background-color);
    color: var(--secondary-text-color); position: relative; flex-shrink: 0;
  }
  .fb-icon ha-icon { --mdc-icon-size: 15px; }
  .fb-icon.fb-out { color: var(--fb-c-out); }
  .fb-icon.fb-in { color: var(--fb-c-in); }
  .fb-icon.fb-miss { color: var(--fb-c-miss); }
  .fb-row.is-new .fb-icon { color: var(--primary-color); }
  .fb-row.is-new .fb-icon::after {
    content: ""; position: absolute; top: -1px; right: -1px; width: 8px; height: 8px;
    border-radius: 50%; background: var(--fb-c-ab);
    border: 2px solid var(--card-background-color, #fff);
  }
  .fb-icon.fb-ab { color: var(--fb-c-ab); }

  .fb-main { min-width: 0; }
  .fb-name-row { display: flex; align-items: center; gap: 6px; min-width: 0; }
  .fb-name-row .fb-name { min-width: 0; }
  .fb-name { font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fb-row.is-new .fb-name { font-weight: 700; }
  .fb-meta {
    font-size: 11.5px; color: var(--secondary-text-color); display: flex; flex-wrap: nowrap;
    column-gap: 6px; margin-top: 1px; font-variant-numeric: tabular-nums; min-width: 0;
    white-space: nowrap;
  }
  .fb-meta > span { flex: 0 0 auto; }
  .fb-meta > .fb-meta-shrink { flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; }

  .fb-spam-badge {
    flex-shrink: 0; display: inline-flex; align-items: center;
    font-size: 9.5px; font-weight: 700; text-transform: uppercase; letter-spacing: .03em;
    color: color-mix(in srgb, var(--error-color, #e0453f) 65%, var(--primary-text-color, #000));
    background: color-mix(in srgb, var(--error-color, #e0453f) 16%, transparent);
    padding: 1px 6px; border-radius: 999px;
  }

  .fb-actions { display: flex; gap: 4px; }
  .fb-btn {
    width: 28px; height: 28px; border-radius: 50%; border: none; cursor: pointer;
    background: var(--secondary-background-color); color: var(--primary-text-color);
    display: flex; align-items: center; justify-content: center;
  }
  .fb-btn:disabled { opacity: .5; cursor: default; }
  .fb-btn ha-icon { --mdc-icon-size: 14px; }
  .fb-btn .icon-pause { display: none; }
  .fb-row.is-playing .fb-btn.fb-play {
    background: var(--primary-color); color: var(--text-primary-color, #fff);
  }
  .fb-row.is-playing .fb-btn.fb-play .icon-play { display: none; }
  .fb-row.is-playing .fb-btn.fb-play .icon-pause { display: inline-flex; }

  .fb-progress {
    grid-column: 1 / -1; height: 3px; background: var(--divider-color); border-radius: 2px;
    display: none;
  }
  .fb-row.is-playing .fb-progress { display: block; }
  .fb-progress > span {
    display: block; height: 100%; width: 0%; border-radius: inherit; background: var(--primary-color);
  }
  .fb-progress:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }

  .fb-confirm {
    grid-column: 1 / -1; display: none; align-items: center; justify-content: space-between;
    gap: 8px; padding: 6px 8px; margin-top: 2px; border-radius: 8px;
    background: color-mix(in srgb, var(--error-color, #e05a5a) 15%, transparent); font-size: 11.5px;
  }
  .fb-row.is-confirming .fb-confirm { display: flex; }
  .fb-confirm button {
    font: inherit; font-size: 11.5px; font-weight: 600; border: none; border-radius: 6px;
    padding: 4px 8px; cursor: pointer;
  }
  .fb-confirm .fb-confirm-no { background: transparent; color: var(--primary-text-color); }
  .fb-confirm .fb-confirm-yes {
    background: color-mix(in srgb, var(--error-color, #e05a5a) 78%, #000);
    color: var(--text-primary-color, #fff);
  }

  .fb-chevron {
    --mdc-icon-size: 18px; color: var(--secondary-text-color);
    transition: transform .15s ease; flex-shrink: 0; cursor: pointer;
  }
  .fb-row.is-expanded .fb-chevron { transform: rotate(180deg); }

  .fb-row-end { display: flex; align-items: center; gap: 6px; }

  .fb-vm .fb-main { cursor: pointer; border-radius: 6px; margin: -2px -4px; padding: 2px 4px; }
  .fb-vm .fb-main:hover { background: var(--secondary-background-color); }

  .fb-sr {
    position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
    white-space: nowrap;
  }
  .fb-details {
    grid-column: 1 / -1; display: none; font-size: 11.5px; color: var(--secondary-text-color);
    padding: 6px 4px 2px 40px; line-height: 1.7;
  }
  .fb-row.is-expanded .fb-details { display: block; }
  .fb-details b { color: var(--primary-text-color); font-weight: 500; margin-right: 4px; }

  .fb-cm { display: grid; grid-template-columns: 44px 1fr; align-items: center; gap: 12px; padding: 6px 2px; }
  .fb-cm-icon {
    width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center;
    justify-content: center; background: var(--secondary-background-color);
    color: var(--secondary-text-color); flex-shrink: 0;
  }
  .fb-row.fb-cm-row { display: block; padding: 0; }
  .fb-cm.fb-main { grid-template-columns: 44px minmax(0, 1fr) auto; cursor: pointer; border-radius: 8px; }
  .fb-cm.fb-main:hover { background: var(--secondary-background-color); }
  .fb-cm-row .fb-details { padding-left: 58px; }
  .fb-cm-idle { padding: 0 2px; }
  .fb-cm-idle .fb-cm-icon { width: 36px; height: 36px; }
  .fb-cm-icon ha-icon { --mdc-icon-size: 22px; }
  .fb-cm-icon.fb-cm-ringing { color: var(--fb-c-miss); animation: fb-cm-pulse 1.1s ease-in-out infinite; }
  .fb-cm-icon.fb-cm-dialing { color: var(--fb-c-in); }
  .fb-cm-icon.fb-cm-talking { color: var(--fb-c-out); }
  @keyframes fb-cm-pulse {
    0%, 100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--error-color, #f2585a) 45%, transparent); }
    50% { box-shadow: 0 0 0 8px color-mix(in srgb, var(--error-color, #f2585a) 0%, transparent); }
  }
  .fb-cm-main { min-width: 0; }
  .fb-cm-name-row { display: flex; align-items: center; gap: 6px; min-width: 0; }
  .fb-cm-name { font-size: 15px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fb-cm-idle .fb-cm-name, .fb-cm-idle .fb-cm-state { color: var(--secondary-text-color); font-weight: 400; }
  .fb-cm-state {
    font-size: 12px; font-weight: 600; margin-top: 1px;
  }
  /* Small text: the same mixed colors as the list keep it readable. */
  .fb-cm-state.fb-cm-state-ringing { color: var(--fb-c-miss); }
  .fb-cm-state.fb-cm-state-dialing { color: var(--fb-c-in); }
  .fb-cm-state.fb-cm-state-talking { color: var(--fb-c-out); }
  .fb-vip-badge {
    flex-shrink: 0; display: inline-flex; align-items: center;
    font-size: 9.5px; font-weight: 700; text-transform: uppercase; letter-spacing: .03em;
    color: color-mix(in srgb, var(--primary-color) 55%, var(--primary-text-color, #000));
    background: color-mix(in srgb, var(--primary-color) 16%, transparent);
    padding: 1px 6px; border-radius: 999px;
  }

  button:focus-visible,
  .fb-main[role="button"]:focus-visible,
  .fb-search:focus-visible {
    outline: 2px solid var(--primary-color); outline-offset: 2px;
  }
  .fb-progress { height: 6px; cursor: pointer; }
  .fb-stats-box { margin: 0 0 8px; }
  .fb-stats-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  .fb-stats { font-size: 12px; color: var(--secondary-text-color); }
  .fb-periods { display: flex; gap: 2px; }
  .fb-period {
    font: inherit; font-size: 11px; color: var(--secondary-text-color); background: none;
    border: none; border-radius: 999px; padding: 2px 8px; cursor: pointer;
  }
  .fb-period:hover { background: var(--secondary-background-color); }
  .fb-period[aria-pressed="true"] {
    color: var(--primary-text-color); background: var(--secondary-background-color); font-weight: 600;
  }
  .fb-filter-empty .fb-link-btn { margin: 0 0 0 8px; }
  .fb-bars { display: flex; align-items: flex-end; gap: 2px; height: 28px; margin: 6px 0 0; }
  .fb-bar {
    flex: 1; min-height: 3px; position: relative; overflow: hidden;
    border-radius: 2px 2px 0 0; background: var(--fb-c-in);
  }
  .fb-bar-empty { height: 3px; background: var(--divider-color); }
  .fb-bar-missed { position: absolute; left: 0; right: 0; bottom: 0; background: var(--fb-c-miss); }

  .fb-search {
    width: 100%; box-sizing: border-box; font: inherit; font-size: 13px; padding: 8px 10px;
    margin: 0 0 8px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: var(--primary-text-color);
  }
  .fb-link-btn {
    display: inline-flex; align-items: center; gap: 4px; font: inherit; font-size: 11.5px;
    font-weight: 600; border: none; border-radius: 999px; padding: 4px 10px; margin-top: 4px;
    cursor: pointer;
    color: color-mix(in srgb, var(--primary-color) 55%, var(--primary-text-color, #000));
    background: color-mix(in srgb, var(--primary-color) 14%, transparent);
  }
  .fb-link-btn:disabled { opacity: .5; cursor: default; }
  .fb-link-btn ha-icon { --mdc-icon-size: 14px; }
  .fb-contact .fb-numbers { display: flex; flex-direction: column; gap: 2px; margin-top: 2px; }
  .fb-number-line {
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    font-size: 11.5px; color: var(--secondary-text-color); font-variant-numeric: tabular-nums;
  }
  .fb-number-line .fb-link-btn { margin-top: 0; padding: 2px 8px; flex-shrink: 0; }
  .fb-number-text { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

  .fb-btn-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
  .fb-btn-row .fb-link-btn { margin-top: 0; }
  .fb-inline {
    display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin-top: 6px;
    padding: 8px; border-radius: 8px; line-height: 1.4;
    background: var(--secondary-background-color); color: var(--primary-text-color);
  }
  .fb-inline-text { flex: 1 1 100%; }
  .fb-inline input {
    flex: 1 1 140px; min-width: 0; box-sizing: border-box; font: inherit; font-size: 13px;
    padding: 6px 8px; border-radius: 6px; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: var(--primary-text-color);
  }
  .fb-inline-buttons { display: flex; gap: 6px; margin-left: auto; }
  .fb-inline button {
    font: inherit; font-size: 12px; font-weight: 600; border: none; border-radius: 6px;
    padding: 6px 10px; cursor: pointer; background: transparent; color: var(--primary-text-color);
  }
  .fb-inline button:disabled { opacity: .5; cursor: default; }
  .fb-inline .fb-inline-ok {
    background: var(--primary-color); color: var(--text-primary-color, #fff);
  }
  .fb-inline .fb-inline-ok.fb-danger {
    background: color-mix(in srgb, var(--error-color, #e05a5a) 78%, #000);
  }

  .fb-more-btn {
    display: block; margin: 6px auto 0; font: inherit; font-size: 12px; font-weight: 600;
    border: none; border-radius: 999px; padding: 6px 12px; cursor: pointer; background: none;
    color: color-mix(in srgb, var(--primary-color) 55%, var(--primary-text-color, #000));
  }
  .fb-more-btn:hover { background: var(--secondary-background-color); }

  /* Narrow cards (phone, sections column): the play and delete buttons of a
     message move below the caller, so the name keeps the full width. */
  ha-card { container-type: inline-size; }
  @container (max-width: 360px) {
    .fb-row-end { display: contents; }
    .fb-vm .fb-actions { grid-column: 2; grid-row: 2; justify-self: start; margin-top: 2px; }
    .fb-vm .fb-chevron { grid-column: 3; grid-row: 1; }
    /* The phonebook's call button keeps its icon and accessible name only,
       so the number itself is not cut. */
    .fb-number-line .fb-link-btn > span { display: none; }
    .fb-number-line .fb-link-btn { padding: 4px 8px; }
  }
  .fb-pill-quiet {
    color: var(--secondary-text-color); background: var(--secondary-background-color);
  }
  .fb-more { padding: 8px 0 0; font-size: 12px; color: var(--secondary-text-color); }

  @media (prefers-reduced-motion: reduce) {
    .fb-cm-icon.fb-cm-ringing { animation: none; }
    .fb-chevron { transition: none; }
  }
`;

function parseAvmDate(value) {
  const m = /^(\d{2})\.(\d{2})\.(\d{2})\s+(\d{2}):(\d{2})$/.exec(value || "");
  if (!m) return null;
  const [, d, mo, y, h, mi] = m;
  return new Date(2000 + Number(y), Number(mo) - 1, Number(d), Number(h), Number(mi));
}

function isSameDay(a, b) {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

function pad2(value) {
  return String(value).padStart(2, "0");
}

function formatDateObj(dt, t) {
  const now = new Date();
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  const hhmm = `${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`;
  if (isSameDay(dt, now)) return `${t("today")} ${hhmm}`;
  if (isSameDay(dt, yesterday)) return `${t("yesterday")} ${hhmm}`;
  const yy = String(dt.getFullYear()).slice(-2);
  return `${pad2(dt.getDate())}.${pad2(dt.getMonth() + 1)}.${yy} ${hhmm}`;
}

// Whole days between a call list date and today; "" without a readable date.
function daysAgo(value) {
  const dt = parseAvmDate(value);
  if (!dt) return "";
  const now = new Date();
  // Rounding absorbs the 23/25 hour days around a clock change.
  return Math.round(
    (new Date(now.getFullYear(), now.getMonth(), now.getDate()) -
      new Date(dt.getFullYear(), dt.getMonth(), dt.getDate())) /
      86400000
  );
}

function formatClockTime(dt) {
  return `${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`;
}

function formatDatum(value, t) {
  const dt = parseAvmDate(value);
  return dt ? formatDateObj(dt, t) : value || "";
}

// AVM's Duration field (call list and answering machine) is "hh:mm" (hours:minutes, minutes
// rounded up) - NOT minutes:seconds, despite looking like it at a glance
// (TR-064_Contact_SCPD.pdf, table 69: "Duration | String | hh:mm (minutes
// rounded up)"). A call showing "1:10" ran for ~1h10m, not 1m10s.
function parseCallDurationMinutes(value) {
  const m = /^(\d+):(\d{2})$/.exec(value || "");
  if (!m) return null;
  return Number(m[1]) * 60 + Number(m[2]);
}

// "0:12" from the box reads like 12 seconds but is 12 minutes; spell it out.
// Anything not in the hh:mm form is shown as it came.
function formatCallDuration(t, value) {
  const minutes = parseCallDurationMinutes(value);
  if (minutes == null) return value || null;
  if (minutes === 0) return null;
  // The box rounds up: "0:01" is anything from a second to a minute.
  if (minutes === 1) return t("dur_lt1");
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (!h) return t("dur_m", { m });
  if (!m) return t("dur_h", { h });
  return t("dur_hm", { h, m });
}

function callDurationText(t, call) {
  if (call.type === "missed") return null;
  return formatCallDuration(t, call.duration);
}

function callEndTime(call) {
  const start = parseAvmDate(call.date);
  const minutes = parseCallDurationMinutes(call.duration);
  if (!start || minutes == null) return null;
  return new Date(start.getTime() + minutes * 60000);
}

function callVisuals(call) {
  if (call.type === "outgoing") return { cls: "fb-out", icon: "mdi:phone-outgoing" };
  if (call.type === "missed" || call.type === "rejected_incoming") {
    return { cls: "fb-miss", icon: "mdi:phone-missed" };
  }
  return { cls: "fb-in", icon: "mdi:phone-incoming" };
}

function callNumber(call) {
  if (call.type === "outgoing") return call.called_number || call.called || "";
  return call.caller_number || call.caller || "";
}

// Only digits can be dialed; a caller "name" in the number slot cannot.
function dialableNumber(value) {
  const cleaned = String(value || "").replace(/[^\d+*#]/g, "");
  return /\d/.test(cleaned) ? cleaned : "";
}

// A "name" that is only the caller's own number (the box may echo it, also
// in older history entries) is no name: the card shows "Unknown" and offers
// "Add to phonebook". A contact "110" for another number stays a name.
function nameIsNumber(name, number) {
  if (!name || !number || !/^[\d\s+\-/().*#]+$/.test(String(name).trim())) return false;
  const a = normalizeNumberForMatch(name);
  const b = normalizeNumberForMatch(number);
  if (!a || !b) return false;
  if (a === b) return true;
  // Same number in another spelling: only a leading 0 versus a country code
  // (up to three digits, or 00 + that) differs, never a shared tail alone.
  const [short, long] = a.length <= b.length ? [a, b] : [b, a];
  const core = short.replace(/^0+/, "");
  const extra = long.length - core.length;
  return core.length >= 5 && long.endsWith(core) && extra > 0 && extra <= (long.startsWith("00") ? 5 : 3);
}

function displayName(t, name, reverseName, number) {
  if (name && !nameIsNumber(name, number)) return name;
  if (reverseName) return reverseName;
  return number ? t("unknown_number", { number }) : t("unknown");
}

function normalizeNumberForMatch(value) {
  return (value || "").replace(/\D/g, "");
}

// True if two numbers are "the same" for correlation purposes, tolerating
// national ("030123456") vs. international ("+4930123456"/"0049 30...")
// representations - the call-list and TAM APIs don't necessarily agree on
// which form they use, so a plain string/digit comparison can miss a real
// match. Compares trailing digits instead (a household's own call/message
// history is very unlikely to collide there).
function numbersLikelyMatch(a, b) {
  const da = normalizeNumberForMatch(a);
  const db = normalizeNumberForMatch(b);
  if (!da || !db) return false;
  if (da === db) return true;
  const tailLen = Math.min(da.length, db.length, 8);
  if (tailLen < 6) return false;
  return da.slice(-tailLen) === db.slice(-tailLen);
}

// Fallback for calls the integration could not link to a message by the shared
// recording path (older integration versions, or a box that words the two
// paths differently): match on caller number (tolerantly, see
// numbersLikelyMatch), then - if several messages came from that number - pick
// whichever is closest in time to the call. AVM's Date fields only have minute
// precision and the TAM records only after playing its announcement, so the
// call's and the message's Date commonly land in different minutes. `claimed`
// prevents the same message being linked to more than one call row.
function findMatchingTamMessage(call, messages, claimed) {
  const callerRaw = call.caller_number || call.caller;
  if (!callerRaw) return null;
  const candidates = messages.filter(
    (m) => !claimed.has(m.index) && numbersLikelyMatch(callerRaw, m.number)
  );
  if (candidates.length === 0) return null;

  let best = candidates[0];
  if (candidates.length > 1) {
    const callTime = parseAvmDate(call.date);
    let bestDiff = Infinity;
    for (const m of candidates) {
      const messageTime = parseAvmDate(m.date);
      const diff = callTime && messageTime ? Math.abs(messageTime.getTime() - callTime.getTime()) : Infinity;
      if (diff < bestDiff) {
        bestDiff = diff;
        best = m;
      }
    }
  }
  claimed.add(best.index);
  return best;
}

// Everything shown in the card that originates from the call itself (caller
// name/number, device, third-party lookups) is attacker-controlled - a SIP
// display name is chosen by the caller - so it is only ever inserted as
// text, never parsed as HTML.
function textSpan(text) {
  const span = document.createElement("span");
  span.textContent = String(text);
  return span;
}

// One line of small facts ("today 10:30 · Kitchen · 12 min"). It never wraps:
// a part given as { text, shrink: true } (a device or place name of any
// length) is cut with an ellipsis instead, so date and duration stay readable
// in a narrow card. The details below the row have everything in full.
function metaLine(parts) {
  const meta = document.createElement("div");
  meta.className = "fb-meta";
  parts
    .map((part) => (part && typeof part === "object" ? part : { text: part }))
    .filter((part) => part.text)
    .forEach((part, index) => {
      if (index > 0) {
        const sep = textSpan("·");
        sep.setAttribute("aria-hidden", "true");
        meta.appendChild(sep);
      }
      const span = textSpan(part.text);
      if (part.shrink) span.className = "fb-meta-shrink";
      meta.appendChild(span);
    });
  return meta;
}

function childWithClass(parent, className) {
  return parent ? [...parent.children].find((el) => el.classList.contains(className)) || null : null;
}

function isUnavailable(stateObj) {
  return ["unavailable", "unknown"].includes(stateObj.state);
}

function emptyNotice(text) {
  const box = document.createElement("div");
  box.className = "fb-empty";
  box.textContent = text;
  return box;
}

function formatSeconds(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

function haIcon(name, className) {
  const icon = document.createElement("ha-icon");
  icon.setAttribute("icon", name);
  if (className) icon.className = className;
  return icon;
}

function formatElapsed(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const ss = String(sec).padStart(2, "0");
  return h > 0 ? `${h}:${pad2(m)}:${ss}` : `${m}:${ss}`;
}

// Days the summary and the call list cover; "all" does not limit the list.
const STATS_PERIODS = { all: null, today: 1, week: 7, month: 30 };
const CALLMONITOR_STATES = ["idle", "ringing", "dialing", "talking"];

const CALLMONITOR_VISUALS = {
  ringing: { icon: "mdi:phone-ring", cls: "fb-cm-ringing" },
  dialing: { icon: "mdi:phone-outgoing", cls: "fb-cm-dialing" },
  talking: { icon: "mdi:phone-in-talk", cls: "fb-cm-talking" },
  idle: { icon: "mdi:phone-hangup", cls: "" },
};

function spamDetailItems(t, entity) {
  const items = [];
  if (entity.spam_confidence != null) {
    items.push([t("d_spam_probability"), `${entity.spam_confidence}% (PhoneBlock)`]);
  }
  if (entity.spam_rating) {
    const known = `rating_${entity.spam_rating}`;
    items.push([t("d_rating"), TEXTS.en[known] ? t(known) : entity.spam_rating]);
  }
  if (entity.spam_location) {
    items.push([t("d_phoneblock_place"), entity.spam_location]);
  }
  return items;
}

function reverseDetailItems(t, entity) {
  const items = [];
  if (!entity.name && entity.reverse_name) {
    items.push([t("d_source"), t("source_tellows")]);
    if (entity.reverse_category) items.push([t("d_category"), entity.reverse_category]);
  }
  return items;
}

function callTypeLabel(t, type) {
  const key = `type_${type}`;
  return TEXTS.en[key] ? t(key) : type || "-";
}

function callDetails(t, call, tamMessage) {
  const items = [
    [t("d_call_type"), callTypeLabel(t, call.type)],
    [t("d_number"), callNumber(call) || "-"],
  ];
  if (call.date) items.push([t("d_begin"), formatDatum(call.date, t)]);
  if (call.type !== "missed") {
    const end = callEndTime(call);
    if (end) items.push([t("d_end"), formatDateObj(end, t)]);
    const duration = callDurationText(t, call);
    if (duration) items.push([t("d_duration"), duration]);
  }
  if (call.area_name) items.push([t("d_place"), call.area_name]);
  if (call.type === "outgoing") {
    const own = call.caller_number || call.caller;
    if (own) items.push([t("d_own_extension"), own]);
  } else {
    const own = call.called_number || call.called;
    if (own) items.push([t("d_own_number"), own]);
  }
  if (call.is_fax) items.push([t("d_fax"), t("yes")]);
  if (call.is_answering_machine) items.push([t("d_tam"), t("yes")]);
  if (tamMessage) {
    items.push([t("d_message"), tamMessage.new ? t("msg_new") : t("msg_read")]);
    items.push([t("d_in_phonebook"), tamMessage.in_phonebook ? t("yes") : t("no")]);
  }
  items.push(...spamDetailItems(t, call));
  items.push(...reverseDetailItems(t, call));
  return items;
}

function messageDetails(t, message) {
  const items = [
    [t("d_number"), message.number || "-"],
    [t("d_status"), message.new ? t("msg_new") : t("msg_read")],
  ];
  if (message.area_name) items.push([t("d_place"), message.area_name]);
  if (message.called) items.push([t("d_own_number"), message.called]);
  items.push([t("d_in_phonebook"), message.in_phonebook ? t("yes") : t("no")]);
  items.push(...spamDetailItems(t, message));
  items.push(...reverseDetailItems(t, message));
  return items;
}

function buildDetails(items) {
  const box = document.createElement("div");
  box.className = "fb-details";
  for (const [label, value] of items) {
    const line = document.createElement("div");
    const labelEl = document.createElement("b");
    labelEl.textContent = `${label}:`;
    line.appendChild(labelEl);
    line.appendChild(document.createTextNode(` ${value}`));
    box.appendChild(line);
  }
  return box;
}

// The other party of the call the monitor attributes describe. A caller can
// withhold the number; the own number must never stand in for it.
function monitorParty(state, attrs) {
  const outgoing = attrs.type
    ? attrs.type === "outgoing"
    : state === "dialing" || (!attrs.from && !!attrs.to);
  return {
    outgoing,
    number: attrs.with || (outgoing ? attrs.to : attrs.from) || "",
    name: attrs.with_name || (outgoing ? attrs.to_name : attrs.from_name) || null,
    own: (outgoing ? attrs.from : attrs.to) || "",
  };
}

// Whether the monitor knows a call at all, with or without a number.
function hasMonitorCall(attrs) {
  return !!(attrs.type || attrs.with || attrs.from || attrs.to || attrs.closed);
}

function buildNameLine(t, text, isSpam, masked = false) {
  const wrap = document.createElement("div");
  wrap.className = "fb-name-row";
  const name = document.createElement("span");
  name.className = "fb-name";
  if (masked) {
    const dots = textSpan("••••••");
    dots.setAttribute("aria-hidden", "true");
    const hint = textSpan(t("hidden"));
    hint.className = "fb-sr";
    name.append(dots, hint);
  } else {
    name.textContent = text;
  }
  wrap.appendChild(name);
  if (isSpam) {
    const badge = document.createElement("span");
    badge.className = "fb-spam-badge";
    badge.textContent = t("spam");
    wrap.appendChild(badge);
  }
  return wrap;
}

class FritzboxPhoneCard extends HTMLElement {
  constructor() {
    super();
    this._t = makeTranslator(null);
    // The last list seen per entity, shown (as stale) while the entity is
    // unavailable (see _current).
    this._lastGood = new Map();
    // Privacy mode: rows the user tapped open for a moment (key -> timer).
    this._privacyOn = false;
    this._revealed = new Map();
    // Entities whose list is currently drawn from _lastGood: actions that
    // need the box are disabled for them.
    this._offline = new Set();
    // What the user is doing, kept across redraws (see _render).
    this._ui = {
      expanded: new Set(),
      confirming: new Set(),
      deleting: new Set(),
      filters: null,
      // Lists opened up past the `rows` limit, by list key.
      showAll: new Set(),
      // Set while the "N new" pill filters the list: the keys of the
      // messages that were new since it was switched on.
      onlyNew: null,
      // An open "add to phonebook" or "block" question, by row key:
      // { kind: "contact" | "block", value }.
      inline: new Map(),
    };
    this._search = "";
    // Audio lives outside the DOM so a redraw cannot interrupt it.
    this._players = new Map();
    this._rows = new Map();
  }

  static getStubConfig(hass) {
    const entity = Object.keys(hass.states || {}).find((id) => {
      if (!id.startsWith("sensor.")) return false;
      // "idle" is also the state of unrelated sensors (e.g. the backup manager).
      const entry = hass.entities && hass.entities[id];
      if (entry && entry.platform !== "fritzbox_phone") return false;
      const attrs = hass.states[id].attributes || {};
      return (
        Array.isArray(attrs.calls) ||
        Array.isArray(attrs.messages) ||
        Array.isArray(attrs.contacts) ||
        CALLMONITOR_STATES.includes(hass.states[id].state)
      );
    });
    return { entity: entity || "", rows: DEFAULT_ROWS };
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TAG);
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error(makeTranslator(null)("choose_entity"));
    }
    this._config = {
      rows: DEFAULT_ROWS,
      mark_read_on_play: true,
      show_legend: true,
      show_stats: true,
      show_dial: true,
      tap_action: "expand",
      privacy: "auto",
      ...config,
    };
    // A typed-in or YAML value like "abc" or 0 would empty the lists
    // silently; fall back to the default and keep it within the editor's range.
    const rows = Math.round(Number(this._config.rows));
    this._config.rows = Number.isFinite(rows) && rows >= 1 ? Math.min(rows, 50) : DEFAULT_ROWS;
    // The filter belongs to the entities it was switched on for.
    this._ui.onlyNew = null;
    // A changed preset of hidden call types applies at once.
    this._ui.filters = null;
    this._ui.abFilterSeen = false;
    this._ui.newIds = new Set();
    this._lastStateObj = undefined;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._t = makeTranslator(hass);
    this._render();
  }

  get hass() {
    return this._hass;
  }

  getCardSize() {
    const entityId = this._config && this._config.entity;
    const stateObj = this._hass && entityId && this._hass.states[entityId];
    if (stateObj && CALLMONITOR_STATES.includes(stateObj.state)) {
      return 2;
    }
    const rows = (this._config && this._config.rows) || DEFAULT_ROWS;
    const extra = this._config && this._config.tam_entity ? 2 : 0;
    return Math.max(2, Math.ceil(rows / 2) + 1) + extra;
  }

  // Sections-view sizing (Home Assistant 2024.11+).
  getGridOptions() {
    const entityId = this._config && this._config.entity;
    const stateObj = this._hass && entityId && this._hass.states[entityId];
    if (stateObj && CALLMONITOR_STATES.includes(stateObj.state)) {
      // "auto": a fixed single row clips the title, the caller and the timer
      // and the card below paints over them.
      return { columns: 12, rows: "auto", min_columns: 6 };
    }
    return { columns: 12, min_columns: 6, min_rows: 2 };
  }

  connectedCallback() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    // The call monitor's running timer is stopped on disconnect and has to
    // be rebuilt, even though the state itself did not change.
    this._lastStateObj = undefined;
    this._render();
  }

  // With `mark_seen_entity` the shown list counts as seen: press the button
  // once the card has been visible for a moment (not in the editor preview,
  // where editing the card would reset the counter).
  _scheduleMarkSeen() {
    const entityId = this._config.mark_seen_entity;
    if (!entityId || this._markSeenTimer) return;
    if (this.closest("hui-card-preview, hui-dialog-edit-card, hui-card-options")) return;
    this._markSeenTimer = setTimeout(() => {
      this._markSeenTimer = null;
      if (!this.isConnected || document.visibilityState !== "visible" || !this._hass) return;
      this._hass.callService("button", "press", { entity_id: entityId }).catch(() => {});
    }, 3000);
  }

  disconnectedCallback() {
    clearTimeout(this._markSeenTimer);
    this._markSeenTimer = null;
    this._stopCallMonitorTimer();
    clearTimeout(this._midnightTimer);
    for (const timer of this._revealed.values()) clearTimeout(timer);
    this._revealed.clear();
    // A card that left the page must not keep playing.
    for (const player of this._players.values()) player.pause();
    this._players.clear();
  }

  // "Today" in the summary changes without any state change: redraw once
  // the local day rolls over.
  _scheduleMidnightRefresh() {
    clearTimeout(this._midnightTimer);
    const now = new Date();
    const next = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0, 1);
    this._midnightTimer = setTimeout(() => {
      this._lastStateObj = undefined;
      this._render();
    }, next - now);
  }

  _stopCallMonitorTimer() {
    if (this._cmInterval) {
      clearInterval(this._cmInterval);
      this._cmInterval = null;
    }
  }

  _toast(message) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true })
    );
  }

  _entityKind(stateObj) {
    const attrs = (stateObj && stateObj.attributes) || {};
    if (Array.isArray(attrs.calls)) return "calls";
    if (Array.isArray(attrs.messages)) return "messages";
    if (Array.isArray(attrs.contacts)) return "phonebook";
    if (stateObj && CALLMONITOR_STATES.includes(stateObj.state)) return "monitor";
    return "unknown";
  }

  _render() {
    if (!this._hass || !this._config || !this.shadowRoot) return;
    const t = this._t;
    const entityId = this._config.entity;
    const stateObj = this._hass.states[entityId];
    const tamEntityId = this._config.tam_entity;
    const tamStateObj = tamEntityId ? this._hass.states[tamEntityId] : undefined;

    // Skip the redraw if neither this entity's nor the linked TAM entity's
    // state object (nor the language) changed.
    // The "new calls" sensor counts too: it names the rows to highlight.
    const newStateObj = this._config.new_calls_entity
      ? this._hass.states[this._config.new_calls_entity]
      : undefined;
    const callsEntityId = this._config.calls_entity;
    const callsStateObj = callsEntityId ? this._hass.states[callsEntityId] : undefined;
    if (
      stateObj === this._lastStateObj &&
      callsStateObj === this._lastCallsStateObj &&
      tamStateObj === this._lastTamStateObj &&
      newStateObj === this._lastNewStateObj &&
      t.lang === this._lastLang
    ) {
      return;
    }
    this._lastStateObj = stateObj;
    this._lastCallsStateObj = callsStateObj;
    this._lastTamStateObj = tamStateObj;
    this._lastNewStateObj = newStateObj;
    this._lastLang = t.lang;
    // Marking the list as seen empties the sensor; the highlight stays for as
    // long as this card shows the list.
    const fresh = newStateObj && newStateObj.attributes && newStateObj.attributes.calls;
    if (Array.isArray(fresh)) {
      if (!this._ui.newIds) this._ui.newIds = new Set();
      for (const item of fresh) this._ui.newIds.add(String(item.id));
    }
    this._stopCallMonitorTimer();
    this._scheduleMidnightRefresh();
    this._rows = new Map();

    const focus = this._focusInfo();
    this.shadowRoot.replaceChildren();
    const style = document.createElement("style");
    style.textContent = STYLE_CSS;
    this.shadowRoot.appendChild(style);

    // While the box is unreachable its sensors turn unavailable and carry
    // no data. A list the card has already seen stays on screen, marked as
    // stale, instead of being replaced by an empty notice.
    const stale = [];
    const current = this._current(entityId, stateObj, stale);
    const tamCurrent = this._current(tamEntityId, tamStateObj, stale);
    // Only the call monitor uses a linked call list.
    const isMonitor = !!current && this._entityKind(current) === "monitor";
    const needsList = isMonitor && current.state === "idle" && !hasMonitorCall(current.attributes || {});
    const callsCurrent = needsList ? this._current(callsEntityId, callsStateObj, stale) : undefined;
    this._offline = new Set(
      [
        callsCurrent !== undefined && callsCurrent !== callsStateObj && callsEntityId,
        current !== stateObj && entityId,
        tamCurrent !== tamStateObj && tamEntityId,
      ].filter(Boolean)
    );
    const staleSince = stale.length
      ? stale.reduce((a, b) => (Date.parse(a) <= Date.parse(b) ? a : b))
      : null;

    // The call monitor stays readable in privacy mode.
    this._privacyOn = !isMonitor && this._privacyEnabled(current, tamCurrent);

    const card = document.createElement("ha-card");
    const attrs = (current && current.attributes) || {};
    const kind = this._entityKind(current);
    const unavailable = !!current && isUnavailable(current);
    const tamContext =
      kind === "calls" && tamCurrent && Array.isArray(tamCurrent.attributes.messages)
        ? {
            entityId: tamCurrent.entity_id,
            tamIndex: tamCurrent.attributes.tam_index,
            messages: tamCurrent.attributes.messages,
          }
        : null;
    // Without an answering machine there is no pill to end the filter with.
    if (kind === "calls" && !tamContext) this._ui.onlyNew = null;

    const title =
      this._config.title || (current && (attrs.friendly_name || entityId)) || entityId;
    const header = document.createElement("div");
    header.className = "fb-header";
    const h2 = document.createElement("h2");
    h2.textContent = title;
    header.appendChild(h2);
    if (!unavailable && (kind === "messages" || tamContext)) {
      // Same "X new" pill as the standalone answering machine card - counts
      // ALL new messages on the (linked) TAM entity, not just the ones that
      // happened to get matched to a currently-visible call row.
      const pill =
        kind === "messages"
          ? this._buildNewPill(attrs.messages, entityId)
          : this._buildNewPill(tamContext.messages, tamContext.entityId);
      if (pill) header.appendChild(pill);
    } else if (!unavailable && kind === "phonebook") {
      const pill = document.createElement("span");
      pill.className = "fb-pill fb-pill-quiet";
      const count = attrs.contacts.length;
      pill.textContent = count === 1 ? t("contacts_count_one") : t("contacts_count", { n: count });
      header.appendChild(pill);
    }
    card.appendChild(header);

    const content = document.createElement("div");
    content.className = "fb-content";
    if (staleSince) content.appendChild(this._buildStaleNotice(staleSince));
    if (!current) {
      content.appendChild(emptyNotice(t("entity_missing", { entity: entityId })));
    } else if (unavailable) {
      content.appendChild(emptyNotice(t("entity_unavailable", { entity: entityId })));
    } else if (kind === "calls") {
      content.appendChild(this._buildCallsList(attrs.calls, tamContext, entityId));
    } else if (kind === "messages") {
      content.appendChild(this._buildMessagesList(attrs.messages, entityId));
    } else if (kind === "phonebook") {
      content.appendChild(this._buildPhonebook(attrs.contacts, entityId));
    } else if (kind === "monitor") {
      content.appendChild(this._buildCallMonitor(current, callsCurrent));
    } else {
      content.appendChild(emptyNotice(t("wrong_entity")));
    }
    card.appendChild(content);
    this.shadowRoot.appendChild(card);
    this._restoreFocus(focus);
  }

  // The "N new" pill of the header. While something is new it is a button
  // that narrows the list down to those messages. A message heard meanwhile
  // stays listed until the filter is switched off, so its row does not
  // vanish during playback.
  _buildNewPill(messages, entityId) {
    const t = this._t;
    const keys = messages.map((m) => this._messageKey(entityId, m));
    const fresh = keys.filter((key, i) => messages[i].new);
    if (this._ui.onlyNew) {
      const kept = keys.filter((key, i) => messages[i].new || this._ui.onlyNew.has(key));
      // Nothing left to show (all of them deleted): back to the full list.
      this._ui.onlyNew = kept.length ? new Set(kept) : null;
    }
    const active = !!this._ui.onlyNew;
    // Nothing new and no filter to end: no pill at all.
    if (!active && fresh.length === 0) return null;
    const pill = document.createElement("button");
    pill.className = "fb-pill";
    pill.textContent = fresh.length > 0 ? t("n_new", { n: fresh.length }) : t("all_read");

    pill.type = "button";
    const action = t(active ? "show_all" : "only_new");
    pill.title = action;
    // The tooltip is not reliably announced: put the action into the name.
    pill.setAttribute("aria-label", `${pill.textContent} – ${action}`);
    pill.setAttribute("aria-pressed", String(active));
    if (active) {
      const close = haIcon("mdi:close");
      close.setAttribute("aria-hidden", "true");
      pill.appendChild(close);
    }
    pill.addEventListener("click", () => {
      // A message that is playing stays listed, or it could not be stopped.
      const playing = keys.filter((key) => {
        const player = this._players.get(key);
        return player && (!player.paused || player._starting);
      });
      this._ui.onlyNew = active ? null : new Set([...fresh, ...playing]);
      this._lastStateObj = undefined;
      this._render();
    });
    return pill;
  }

  // While the pill filters, every matching row is shown: neither the row
  // limit nor the legend applies.
  _showOnlyNew(list, rows) {
    for (const row of rows) {
      row.classList.toggle("fb-limit-hidden", !this._ui.onlyNew.has(row.dataset.key));
    }
    const button = childWithClass(list.parentElement, "fb-more-btn");
    if (button) button.remove();
  }

  // A redraw replaces every element. Remember which control of which row had
  // the focus (and the caret in a text field) so keyboard users and someone
  // typing a name do not lose their place when a new call comes in.
  _focusInfo() {
    const active = this.shadowRoot && this.shadowRoot.activeElement;
    if (active && active.classList.contains("fb-pill")) return { pill: true };
    const row = active && active.closest(".fb-row");
    if (!row || !row.dataset.key) return null;
    let selector = ".fb-main";
    if (active.matches(".fb-inline input")) selector = ".fb-inline input";
    else if (active.closest(".fb-inline")) selector = ".fb-inline button";
    else if (active.dataset.inline) selector = `[data-inline="${active.dataset.inline}"]`;
    else if (active.classList.contains("fb-play")) selector = ".fb-play";
    else if (active.classList.contains("fb-del")) selector = ".fb-del";
    else if (active.classList.contains("fb-link-btn")) selector = ".fb-btn-row .fb-link-btn";
    return {
      key: row.dataset.key,
      selector,
      caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
    };
  }

  _restoreFocus(info) {
    if (!info) return;
    if (info.pill) {
      // With nothing new left the pill is gone: go on to the first row.
      const target =
        this.shadowRoot.querySelector("button.fb-pill") ||
        this.shadowRoot.querySelector(".fb-row:not(.fb-limit-hidden) .fb-main");
      if (target) target.focus({ preventScroll: true });
      return;
    }
    const row =
      [...this.shadowRoot.querySelectorAll(".fb-row")].find((r) => r.dataset.key === info.key) ||
      // The monitor's row is keyed by the number, which changes with the call.
      (info.key.includes("|cm|") && this.shadowRoot.querySelector(".fb-cm-row"));
    if (!row) return;
    const target = row.querySelector(info.selector) || row.querySelector(".fb-main");
    if (!target) return;
    target.focus({ preventScroll: true });
    if (info.caret != null && typeof target.setSelectionRange === "function") {
      target.setSelectionRange(info.caret, info.caret);
    }
  }

  // Privacy mode: names and numbers are replaced by dots until a row is
  // tapped, then readable for REVEAL_MS. The card option wins over the
  // integration's setting (`privacy_mode` attribute of its sensors).
  _privacyEnabled(...states) {
    const setting = this._config.privacy;
    if (setting === true || setting === "on") return true;
    if (setting === false || setting === "off") return false;
    return states.some((stateObj) => stateObj && stateObj.attributes.privacy_mode === true);
  }

  _isMasked(key) {
    return this._privacyOn && !this._revealed.has(key);
  }

  _reveal(key) {
    clearTimeout(this._revealed.get(key));
    this._revealed.set(
      key,
      setTimeout(() => {
        this._revealed.delete(key);
        this._ui.expanded.delete(key);
        this._redraw();
      }, REVEAL_MS)
    );
    this._redraw(key);
  }

  // Draws everything again, e.g. after the privacy state of a row changed,
  // and gives the focus back to the row that was in use.
  _redraw(focusKey) {
    this._lastStateObj = undefined;
    this._render();
    if (!focusKey || !this.shadowRoot) return;
    const rows = [...this.shadowRoot.querySelectorAll(".fb-row")];
    const row = rows.find((candidate) => candidate.dataset.key === focusKey);
    const main = row && row.querySelector(".fb-main");
    if (main) main.focus();
  }

  // The state to draw for an entity: the live one, or - when it is
  // unavailable and a list was seen before - the last good one, in which
  // case its timestamp is added to `stale`.
  _current(entityId, stateObj, stale) {
    if (!entityId || !stateObj) return stateObj;
    if (!isUnavailable(stateObj)) {
      const kind = this._entityKind(stateObj);
      if (kind === "calls" || kind === "messages" || kind === "phonebook") {
        this._lastGood.set(entityId, {
          stateObj,
          since: stateObj.last_updated || new Date().toISOString(),
        });
      }
      return stateObj;
    }
    const known = this._lastGood.get(entityId);
    if (!known) return stateObj;
    stale.push(known.since);
    return known.stateObj;
  }

  _buildStaleNotice(since) {
    const t = this._t;
    const when = new Date(since);
    const sameDay = when.toDateString() === new Date().toDateString();
    const time = sameDay
      ? when.toLocaleTimeString(t.lang, { hour: "2-digit", minute: "2-digit" })
      : when.toLocaleString(t.lang, { dateStyle: "short", timeStyle: "short" });
    const notice = document.createElement("div");
    notice.className = "fb-stale";
    notice.setAttribute("role", "status");
    notice.appendChild(haIcon("mdi:lan-disconnect"));
    notice.appendChild(textSpan(t("stale", { time })));
    return notice;
  }

  // ------------------------------------------------------------------
  // Shared row behaviour
  // ------------------------------------------------------------------

  // Makes the clickable part of a row reachable and operable by keyboard.
  _makeToggle(main, row, key, entityId) {
    main.setAttribute("role", "button");
    main.tabIndex = 0;
    main.setAttribute("aria-expanded", String(row.classList.contains("is-expanded")));
    const activate = () => {
      if (this._isMasked(key)) {
        // First tap in privacy mode only uncovers the row.
        if (this._config.tap_action !== "more-info") this._ui.expanded.add(key);
        this._reveal(key);
      } else if (this._config.tap_action === "more-info") {
        this.dispatchEvent(
          new CustomEvent("hass-more-info", {
            detail: { entityId },
            bubbles: true,
            composed: true,
          })
        );
      } else {
        this._toggleExpanded(row, main, key);
      }
    };
    main.addEventListener("click", activate);
    main.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        activate();
      }
    });
  }

  _toggleExpanded(row, main, key) {
    const open = row.classList.toggle("is-expanded");
    if (open) this._ui.expanded.add(key);
    else this._ui.expanded.delete(key);
    main.setAttribute("aria-expanded", String(open));
  }

  _buildChevron(row, main, key) {
    const chevron = haIcon("mdi:chevron-down", "fb-chevron");
    chevron.setAttribute("aria-hidden", "true");
    chevron.addEventListener("click", () => this._toggleExpanded(row, main, key));
    return chevron;
  }

  _deviceId(entityId) {
    const entry = this._hass.entities && this._hass.entities[entityId];
    return entry ? entry.device_id : undefined;
  }

  // "Call back" - rings the phone chosen in the box's dial help first.
  // labelKey: "callback" for someone who called, "redial" for a number we called.
  _buildDialButton(number, entityId, labelKey = "callback") {
    const t = this._t;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "fb-link-btn";
    button.appendChild(haIcon("mdi:phone-outgoing"));
    button.appendChild(textSpan(t(labelKey)));
    button.setAttribute("aria-label", `${t(labelKey)}: ${number}`);
    if (this._offline.has(entityId)) {
      button.disabled = true;
      button.title = t("offline_action");
    }
    button.addEventListener("click", async (event) => {
      event.stopPropagation();
      button.disabled = true;
      try {
        const deviceId = this._deviceId(entityId);
        await this._hass.callService(
          "fritzbox_phone",
          "dial",
          // A phone chosen in the card rings for this call only; without one
          // the box uses the phone set in its dial help.
          this._config.dial_phone ? { number, phone: this._config.dial_phone } : { number },
          deviceId ? { device_id: deviceId } : undefined
        );
        this._toast(t("dial_started"));
      } catch (err) {
        this._toast(t("dial_failed", { error: (err && err.message) || err }));
      } finally {
        button.disabled = false;
      }
    });
    return button;
  }

  // The buttons under an opened call or message: call back, and - opt-in
  // (`show_manage`), since blocking a number is not something to hand out by
  // default - "Add to phonebook" and "Block". Those two ask inside the row
  // (no browser dialog, which cannot be themed and may not show in the
  // companion apps); an open question survives a redraw.
  _appendRowButtons(details, { key, entityId, number, item, outgoing, dial, dialLabel, manage }) {
    const t = this._t;
    const bar = document.createElement("div");
    bar.className = "fb-btn-row";
    if (dial) bar.appendChild(this._buildDialButton(number, entityId, dialLabel));
    if (manage) {
      const make = (icon, labelKey, kind) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "fb-link-btn";
        button.dataset.inline = kind;
        button.appendChild(haIcon(icon));
        button.appendChild(textSpan(t(labelKey)));
        button.setAttribute("aria-label", `${t(labelKey)}: ${number}`);
        if (this._offline.has(entityId)) {
          button.disabled = true;
          button.title = t("offline_action");
        }
        button.addEventListener("click", (event) => {
          event.stopPropagation();
          const open = this._ui.inline.get(key);
          if (open && open.kind === kind) {
            this._closeInline(details, key, button);
            return;
          }
          this._ui.inline.set(key, { kind, value: kind === "contact" ? item.reverse_name || "" : "" });
          this._showInline(details, key, number, entityId, true);
        });
        return button;
      };
      if (!item.name || nameIsNumber(item.name, number)) bar.appendChild(make("mdi:account-plus", "add_contact", "contact"));
      if (!outgoing) bar.appendChild(make("mdi:phone-off", "block", "block"));
    }
    if (bar.childElementCount > 0) details.appendChild(bar);
    if (manage && this._ui.inline.has(key) && !this._offline.has(entityId)) {
      this._showInline(details, key, number, entityId, false);
    } else {
      this._ui.inline.delete(key);
    }
  }

  _closeInline(details, key, focusTo) {
    this._ui.inline.delete(key);
    const panel = childWithClass(details, "fb-inline");
    if (panel) panel.remove();
    if (focusTo) focusTo.focus();
  }

  _showInline(details, key, number, entityId, focus) {
    const t = this._t;
    const state = this._ui.inline.get(key);
    const old = childWithClass(details, "fb-inline");
    if (old) old.remove();
    const opener = details.querySelector(`.fb-btn-row [data-inline="${state.kind}"]`);
    const isContact = state.kind === "contact";

    const panel = document.createElement("div");
    panel.className = "fb-inline";
    panel.setAttribute("role", "group");
    const question = isContact ? t("contact_prompt", { number }) : t("confirm_block", { number });
    panel.setAttribute("aria-label", question);
    panel.addEventListener("click", (event) => event.stopPropagation());

    let input = null;
    if (isContact) {
      const label = document.createElement("label");
      label.className = "fb-inline-text";
      label.textContent = question;
      input = document.createElement("input");
      input.type = "text";
      input.maxLength = 64;
      input.autocomplete = "off";
      input.value = state.value;
      input.setAttribute("aria-label", question);
      input.addEventListener("input", () => {
        state.value = input.value;
      });
      panel.append(label, input);
    } else {
      panel.appendChild(Object.assign(textSpan(question), { className: "fb-inline-text" }));
    }

    const buttons = document.createElement("span");
    buttons.className = "fb-inline-buttons";
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.textContent = t("cancel");
    const ok = document.createElement("button");
    ok.type = "button";
    ok.className = isContact ? "fb-inline-ok" : "fb-inline-ok fb-danger";
    ok.textContent = isContact ? t("save") : t("block");
    buttons.append(cancel, ok);
    panel.appendChild(buttons);

    cancel.addEventListener("click", () => this._closeInline(details, key, opener));
    panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        // Close the question only, not a dialog the card may sit in.
        event.stopPropagation();
        this._closeInline(details, key, opener);
      } else if (event.key === "Enter" && event.target === input) {
        event.preventDefault();
        ok.click();
      }
    });
    ok.addEventListener("click", async () => {
      const deviceId = this._deviceId(entityId);
      const target = deviceId ? { device_id: deviceId } : undefined;
      const name = input ? input.value.trim() : "";
      if (input && !name) {
        input.focus();
        return;
      }
      ok.disabled = true;
      cancel.disabled = true;
      try {
        if (isContact) {
          await this._hass.callService("fritzbox_phone", "add_contact", { number, name }, target);
          this._toast(t("contact_added", { name }));
        } else {
          await this._hass.callService("fritzbox_phone", "block_number", { number }, target);
          this._toast(t("blocked", { number }));
        }
        this._closeInline(details, key, opener);
      } catch (err) {
        const error = (err && err.message) || err;
        this._toast(t(isContact ? "contact_failed" : "block_failed", { error }));
        ok.disabled = false;
        cancel.disabled = false;
      }
    });

    details.appendChild(panel);
    // Blocking is the risky answer: start on "Cancel".
    if (focus) (input || cancel).focus();
  }

  // ------------------------------------------------------------------
  // Call monitor
  // ------------------------------------------------------------------

  _buildCallMonitor(stateObj, callsStateObj) {
    const t = this._t;
    const state = stateObj.state;
    const attrs = stateObj.attributes || {};
    const visuals = CALLMONITOR_VISUALS[state] || CALLMONITOR_VISUALS.idle;

    const wrap = document.createElement("div");
    wrap.className = `fb-cm${state === "idle" ? " fb-cm-idle" : ""}`;
    const iconEl = document.createElement("div");
    iconEl.className = `fb-cm-icon ${visuals.cls}`;
    iconEl.appendChild(haIcon(visuals.icon));
    wrap.appendChild(iconEl);

    const main = document.createElement("div");
    main.className = "fb-cm-main";

    if (state === "idle") {
      const stateLine = document.createElement("div");
      stateLine.className = "fb-cm-state";
      stateLine.textContent = t("cm_idle");
      main.appendChild(stateLine);

      // The last DISCONNECT keeps the previous call's context (see
      // callmonitor.py) - "with"/"to"/"from" cover talking->idle, an
      // unanswered outgoing call, and a missed incoming call respectively.
      const party = monitorParty(state, attrs);
      const known = hasMonitorCall(attrs);
      // Without one (e.g. after a restart) a linked call list fills in.
      const listed =
        !known && callsStateObj && Array.isArray(callsStateObj.attributes.calls)
          ? callsStateObj.attributes.calls[0]
          : null;
      if (listed) {
        // The live call stays readable, an entry of the list does not.
        this._privacyOn = this._privacyEnabled(callsStateObj);
        const key = `${stateObj.entity_id}|cm|${callNumber(listed)}`;
        const masked = this._isMasked(key);
        const nameRow = document.createElement("div");
        nameRow.className = "fb-cm-name-row";
        const nameEl = document.createElement("span");
        nameEl.className = "fb-cm-name";
        if (masked) {
          nameRow.appendChild(buildNameLine(t, "", false, true));
        } else {
          nameEl.textContent = t("last_call", {
            name: displayName(t, listed.name, listed.reverse_name, callNumber(listed)),
          });
          nameRow.appendChild(nameEl);
        }
        main.appendChild(nameRow);
        main.appendChild(
          metaLine([formatDatum(listed.date, t), callDurationText(t, listed), { text: listed.device, shrink: true }])
        );
        wrap.appendChild(main);
        const number = dialableNumber(callNumber(listed));
        return this._buildMonitorRow(wrap, {
          entityId: callsStateObj.entity_id,
          key,
          masked,
          items: masked ? [] : callDetails(t, listed),
          number: masked || listed.is_fax ? "" : number,
          item: listed,
          outgoing: listed.type === "outgoing",
          dial: true,
        });
      }
      if (known) {
        const nameRow = document.createElement("div");
        nameRow.className = "fb-cm-name-row";
        const nameEl = document.createElement("span");
        nameEl.className = "fb-cm-name";
        nameEl.textContent = t("last_call", {
          name: displayName(t, party.name, attrs.reverse_name, party.number),
        });
        nameRow.appendChild(nameEl);
        main.appendChild(nameRow);

        const startDt = attrs.started ? new Date(attrs.started) : null;
        const endDt = attrs.closed ? new Date(attrs.closed) : null;
        const timeRange =
          startDt && endDt ? `${formatClockTime(startDt)}–${formatClockTime(endDt)}` : null;
        main.appendChild(
          metaLine([
            timeRange,
            { text: attrs.phone, shrink: true },
            { text: attrs.area_name, shrink: true },
            attrs.duration_formatted,
          ])
        );
      }

      wrap.appendChild(main);
      return this._buildMonitorRow(wrap, this._monitorCall(stateObj));
    }

    let name = null;
    let reverseName = null;
    let number = null;
    let timestampKey = null;
    if (state === "ringing") {
      name = attrs.from_name;
      reverseName = attrs.reverse_name;
      number = attrs.from;
      timestampKey = "initiated";
    } else if (state === "dialing") {
      name = attrs.to_name;
      number = attrs.to;
      timestampKey = "initiated";
    } else if (state === "talking") {
      name = attrs.with_name;
      reverseName = attrs.reverse_name;
      number = attrs.with;
      timestampKey = "accepted";
    }

    const nameRow = document.createElement("div");
    nameRow.className = "fb-cm-name-row";
    const nameEl = document.createElement("span");
    nameEl.className = "fb-cm-name";
    nameEl.textContent = displayName(t, name, reverseName, number);
    nameRow.appendChild(nameEl);
    if (attrs.vip) {
      const vipBadge = document.createElement("span");
      vipBadge.className = "fb-vip-badge";
      vipBadge.textContent = t("vip");
      nameRow.appendChild(vipBadge);
    }
    if (attrs.is_spam) {
      const spamBadge = document.createElement("span");
      spamBadge.className = "fb-spam-badge";
      spamBadge.textContent = t("spam");
      nameRow.appendChild(spamBadge);
    }
    main.appendChild(nameRow);

    const stateLine = document.createElement("div");
    stateLine.className = `fb-cm-state fb-cm-state-${state}`;
    stateLine.textContent = t(`cm_${state}`);
    main.appendChild(stateLine);

    const meta = metaLine([
      { text: attrs.phone, shrink: true },
      { text: attrs.area_name, shrink: true },
    ]);
    if (timestampKey && attrs[timestampKey]) {
      if (meta.childElementCount > 0) {
        const sep = textSpan("·");
        sep.setAttribute("aria-hidden", "true");
        meta.appendChild(sep);
      }
      const timerSpan = document.createElement("span");
      timerSpan.className = "fb-cm-timer";
      meta.appendChild(timerSpan);
      this._startCallMonitorTimer(timerSpan, attrs[timestampKey]);
    }
    main.appendChild(meta);

    wrap.appendChild(main);
    return this._buildMonitorRow(wrap, this._monitorCall(stateObj));
  }

  // What the details and buttons under the monitor are about.
  _monitorCall(stateObj) {
    const t = this._t;
    const state = stateObj.state;
    const attrs = stateObj.attributes || {};
    const { outgoing, number: raw, name, own } = monitorParty(state, attrs);
    const item = { ...attrs, name };
    const items = [];
    if (hasMonitorCall(attrs)) {
      if (raw) items.push([t("d_number"), raw]);
      const began = attrs.started || attrs.initiated;
      if (state === "idle" && began) items.push([t("d_begin"), formatDateObj(new Date(began), t)]);
      if (state === "idle" && attrs.closed) items.push([t("d_end"), formatDateObj(new Date(attrs.closed), t)]);
      if (state === "idle" && attrs.duration_formatted) items.push([t("d_duration"), attrs.duration_formatted]);
      if (attrs.area_name) items.push([t("d_place"), attrs.area_name]);
      if (own && own !== raw) items.push([t(outgoing ? "d_own_extension" : "d_own_number"), own]);
      items.push(...spamDetailItems(t, item), ...reverseDetailItems(t, item));
    }
    return {
      entityId: stateObj.entity_id,
      key: `${stateObj.entity_id}|cm|${raw}`,
      items,
      number: dialableNumber(raw),
      item,
      outgoing,
      // While a call is going on there is nothing to call back.
      dial: state === "idle",
    };
  }

  // Makes the monitor tappable: details and buttons for the call it shows,
  // the entity's dialog while there is no call (or with `more-info`).
  _buildMonitorRow(wrap, { entityId, key, items, number, item, outgoing, dial, masked }) {
    const row = document.createElement("div");
    row.className = `fb-row fb-cm-row${this._ui.expanded.has(key) ? " is-expanded" : ""}`;
    row.dataset.key = key;
    // Screen readers announce a call as it starts ringing.
    const live = document.createElement("div");
    live.setAttribute("role", "status");
    live.setAttribute("aria-live", "polite");
    wrap.classList.add("fb-main");
    live.appendChild(wrap);
    row.appendChild(live);

    // A hidden entry is uncovered by the first tap, so it has to be a toggle.
    if (!masked && (items.length === 0 || this._config.tap_action === "more-info")) {
      const open = () =>
        this.dispatchEvent(
          new CustomEvent("hass-more-info", {
            detail: { entityId: this._config.entity },
            bubbles: true,
            composed: true,
          })
        );
      wrap.setAttribute("role", "button");
      wrap.tabIndex = 0;
      wrap.addEventListener("click", open);
      wrap.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        open();
      });
      return row;
    }

    this._makeToggle(wrap, row, key, entityId);
    const chevron = haIcon("mdi:chevron-down", "fb-chevron");
    chevron.setAttribute("aria-hidden", "true");
    wrap.appendChild(chevron);
    const details = buildDetails(items);
    if (number) {
      this._appendRowButtons(details, {
        key,
        entityId,
        number,
        item,
        outgoing,
        dial: dial && this._config.show_dial !== false,
        dialLabel: outgoing ? "redial" : "callback",
        manage: this._config.show_manage === true,
      });
    }
    row.appendChild(details);
    return row;
  }

  _startCallMonitorTimer(el, isoTimestamp) {
    const start = new Date(isoTimestamp).getTime();
    if (Number.isNaN(start)) return;
    const tick = () => {
      el.textContent = formatElapsed((Date.now() - start) / 1000);
    };
    tick();
    this._cmInterval = setInterval(tick, 1000);
  }

  // ------------------------------------------------------------------
  // Call list
  // ------------------------------------------------------------------

  _callKey(entityId, call) {
    return `${entityId}|call|${call.id || `${call.date}|${callNumber(call)}`}`;
  }

  // The message holding a call's recording: exact via the recording path the
  // integration matched, else the number/time heuristic.
  _messageForCall(call, tamContext, claimed) {
    if (!tamContext || !call.is_answering_machine) return null;
    const sameMachine =
      call.tam_index == null ||
      tamContext.tamIndex == null ||
      call.tam_index === tamContext.tamIndex;
    if (call.tam_message_index != null && sameMachine) {
      const exact = tamContext.messages.find((m) => m.index === call.tam_message_index);
      if (exact) {
        claimed.add(exact.index);
        return exact;
      }
    }
    return findMatchingTamMessage(call, tamContext.messages, claimed);
  }

  // Summary line with a switch between today, 7 and 30 days. The longer
  // periods add one bar per day. It only knows the calls the box still lists.
  _buildStats(calls, onChange) {
    const t = this._t;
    const period = this._ui.period || "all";
    const days = STATS_PERIODS[period];
    const today = new Date();
    const first = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 29);
    const perDay = Array.from({ length: 30 }, () => ({ calls: 0, missed: 0 }));
    let any = false;
    for (const call of calls) {
      const dt = parseAvmDate(call.date);
      if (!dt) continue;
      // Rounding absorbs the 23/25 hour days around a clock change.
      const index = Math.round(
        (new Date(dt.getFullYear(), dt.getMonth(), dt.getDate()) - first) / 86400000
      );
      if (index < 0 || index > 29) continue;
      any = true;
      perDay[index].calls += 1;
      if (call.type === "missed") perDay[index].missed += 1;
    }
    if (!any) return null;

    const shown = days ? perDay.slice(30 - days) : [];
    const counted = days ? shown : [{ calls: calls.length, missed: calls.filter((c) => c.type === "missed").length }];
    const total = counted.reduce((sum, day) => sum + day.calls, 0);
    const missed = counted.reduce((sum, day) => sum + day.missed, 0);
    const box = document.createElement("div");
    box.className = "fb-stats-box";

    const head = document.createElement("div");
    head.className = "fb-stats-head";
    const line = document.createElement("div");
    line.className = "fb-stats";
    const suffix = !days ? "_all" : days === 1 ? "" : "_days";
    const key = total === 0 ? "stats_none" : total === 1 ? "stats_one" : "stats";
    line.textContent = t(key + suffix, { calls: total, missed, days });
    head.appendChild(line);

    const switcher = document.createElement("div");
    switcher.className = "fb-periods";
    for (const name of Object.keys(STATS_PERIODS)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "fb-period";
      button.textContent = t(`period_${name}`);
      button.dataset.period = name;
      button.setAttribute("aria-pressed", String(name === period));
      button.addEventListener("click", () => {
        this._ui.period = name;
        const fresh = this._buildStats(calls, onChange);
        box.replaceWith(fresh);
        fresh.querySelector('[aria-pressed="true"]').focus();
        onChange();
      });
      switcher.appendChild(button);
    }
    head.appendChild(switcher);
    box.appendChild(head);

    if (days > 1) {
      const peak = Math.max(1, ...shown.map((day) => day.calls));
      const bars = document.createElement("div");
      bars.className = "fb-bars";
      bars.setAttribute("aria-hidden", "true");
      shown.forEach((day, i) => {
        const bar = document.createElement("span");
        bar.className = day.calls ? "fb-bar" : "fb-bar fb-bar-empty";
        bar.style.height = day.calls ? `${Math.round((day.calls / peak) * 100)}%` : "";
        const date = new Date(first.getFullYear(), first.getMonth(), first.getDate() + 30 - days + i);
        bar.title = t(day.calls === 1 ? "bar_title_one" : "bar_title", {
          date: date.toLocaleDateString(t.lang, { day: "numeric", month: "numeric" }),
          calls: day.calls,
          missed: day.missed,
        });
        if (day.missed) {
          const part = document.createElement("span");
          part.className = "fb-bar-missed";
          part.style.height = `${Math.round((day.missed / day.calls) * 100)}%`;
          bar.appendChild(part);
        }
        bars.appendChild(bar);
      });
      box.appendChild(bars);
    }
    return box;
  }

  _buildCallsList(calls, tamContext, entityId) {
    const t = this._t;
    const body = document.createElement("div");
    body.className = "fb-calls-body";
    const allTypes = ["fb-out", "fb-in", "fb-miss", ...(tamContext ? ["fb-ab"] : [])];
    // Types the card config hides at first; the legend still switches them on.
    // Without the legend there would be no way to switch them back on.
    const hiddenTypes =
      this._config.show_legend !== false && Array.isArray(this._config.hidden_types)
        ? this._config.hidden_types
        : [];
    const hidden = new Set(
      hiddenTypes.map(
        (type) => HIDDEN_TYPE_CLASSES[type]
      )
    );
    if (!this._ui.filters) this._ui.filters = new Set(allTypes.filter((cls) => !hidden.has(cls)));
    const activeTypes = this._ui.filters;
    // The AB filter appears once an answering machine is known; switch it on
    // only that first time so the user can still turn it off.
    if (tamContext && !this._ui.abFilterSeen) {
      this._ui.abFilterSeen = true;
      if (!hidden.has("fb-ab")) activeTypes.add("fb-ab");
    }

    const list = document.createElement("div");
    list.className = "fb-list";
    list.dataset.listKey = `calls|${entityId}`;

    // The statistics describe all calls, not the filtered messages below.
    if (this._config.show_stats !== false && !this._ui.onlyNew) {
      const stats = this._buildStats(calls, () => this._applyCallFilter(list, activeTypes));
      if (stats) {
        body.appendChild(stats);
        list.dataset.byPeriod = "1";
      }
    }
    if (this._config.show_legend !== false && !this._ui.onlyNew) {
      body.appendChild(
        this._buildLegend(activeTypes, () => this._applyCallFilter(list, activeTypes), !!tamContext)
      );
    }
    body.appendChild(list);
    this._scheduleMarkSeen();

    if (calls.length === 0 && !(tamContext && tamContext.messages.length)) {
      list.appendChild(emptyNotice(t("no_calls")));
      return body;
    }

    // Each matched TAM message can only be linked to one call row.
    const claimedMessages = tamContext ? new Set() : null;
    const entries = [];
    for (const call of calls) {
      const tamMessage = this._messageForCall(call, tamContext, claimedMessages);
      const dt = parseAvmDate(call.date);
      entries.push({
        time: dt ? dt.getTime() : null,
        el: this._buildCallRow(call, entityId, tamMessage ? tamContext.entityId : null, tamMessage),
      });
    }
    // Messages without a matching call-list entry (older than the loaded
    // list, unmatched number) would otherwise be unreachable from the card.
    if (tamContext) {
      for (const message of tamContext.messages) {
        if (claimedMessages.has(message.index)) continue;
        const dt = parseAvmDate(message.date);
        const time = dt ? dt.getTime() : null;
        const el = this._buildCallRow(
          {
            type: "incoming",
            date: message.date,
            duration: message.duration,
            name: message.name,
            reverse_name: message.reverse_name,
            caller: message.number,
            caller_number: message.number,
            is_answering_machine: true,
            is_spam: message.is_spam,
          },
          entityId,
          tamContext.entityId,
          message
        );
        // Calls are newest first: slot the message before the first older entry.
        const at = entries.findIndex((e) => time != null && e.time != null && e.time < time);
        if (at === -1) entries.push({ time, el });
        else entries.splice(at, 0, { time, el });
      }
    }
    for (const entry of entries) list.appendChild(entry.el);

    const filterEmpty = emptyNotice(t("no_filter_match"));
    filterEmpty.classList.add("fb-filter-empty");
    filterEmpty.style.display = "none";
    list.appendChild(filterEmpty);

    this._applyCallFilter(list, activeTypes);
    return body;
  }

  _buildCallRow(call, entityId, tamEntityId, tamMessage) {
    const t = this._t;
    const visuals = callVisuals(call);
    // A call that went to the answering machine gets its own filter/color
    // category ("AB"), same idea as "Missed" already being its own category
    // instead of just staying tagged "Incoming".
    const cls = tamMessage ? "fb-ab" : visuals.cls;
    const icon = tamMessage ? "mdi:voicemail" : visuals.icon;
    const key = tamMessage ? this._messageKey(tamEntityId, tamMessage) : this._callKey(entityId, call);

    const row = document.createElement("div");
    row.className = `fb-row ${cls}${tamMessage ? " fb-vm" : ""}${
      (tamMessage && tamMessage.new) ||
      (!tamMessage && this._ui.newIds && this._ui.newIds.has(String(call.id)))
        ? " is-new"
        : ""
    }${this._ui.expanded.has(key) ? " is-expanded" : ""}`;
    row.dataset.type = cls;
    row.dataset.key = key;
    row.dataset.age = daysAgo(call.date);
    const masked = this._isMasked(key);

    const iconEl = document.createElement("div");
    iconEl.className = `fb-icon ${cls}`;
    iconEl.appendChild(haIcon(icon));
    row.appendChild(iconEl);

    const main = document.createElement("div");
    main.className = "fb-main";
    main.appendChild(
      buildNameLine(
        t,
        displayName(t, call.name, call.reverse_name, callNumber(call)),
        call.is_spam,
        masked
      )
    );
    main.appendChild(
      metaLine([
        formatDatum(call.date, t),
        callDurationText(t, call),
        // Last, so a long device name is what gets cut.
        { text: call.device, shrink: true },
      ])
    );
    row.appendChild(main);
    this._makeToggle(main, row, key, entityId);
    const chevron = this._buildChevron(row, main, key);

    if (tamMessage) {
      // Play/Delete sit next to the chevron in the same row-end area, so
      // both the expand affordance and the AB controls stay available.
      const endWrap = document.createElement("div");
      endWrap.className = "fb-row-end";
      row.appendChild(endWrap);
      this._appendTamActions(row, tamEntityId, tamMessage, key, endWrap);
      endWrap.appendChild(chevron);
    } else {
      row.appendChild(chevron);
    }

    const details = masked
      ? buildDetails([])
      : buildDetails(callDetails(t, call, tamMessage));
    const number = dialableNumber(callNumber(call));
    if (!masked && number && !call.is_fax) {
      this._appendRowButtons(details, {
        key,
        entityId,
        number,
        item: call,
        outgoing: call.type === "outgoing",
        dial: this._config.show_dial !== false,
        dialLabel: call.type === "outgoing" ? "redial" : "callback",
        manage: this._config.show_manage === true,
      });
    }
    row.appendChild(details);
    return row;
  }

  // Legend clicks toggle membership in `activeTypes`; the row limit is then
  // re-applied to the *filtered* set so exactly `rows` matching entries stay
  // visible (backfilling from further down the list) instead of just
  // hiding whatever happened to be in the first `rows` unfiltered rows.
  _applyCallFilter(list, activeTypes) {
    const rows = Array.from(list.querySelectorAll(".fb-row"));
    if (this._ui.onlyNew) {
      this._showOnlyNew(list, rows);
      return;
    }
    const days = list.dataset.byPeriod ? STATS_PERIODS[this._ui.period || "all"] : null;
    const ofType = rows.filter((row) => activeTypes.has(row.dataset.type));
    const inPeriod = days ? ofType.filter((row) => row.dataset.age !== "" && Number(row.dataset.age) < days) : ofType;
    const shown = this._applyRowLimit(list, inPeriod, rows, () => this._applyCallFilter(list, activeTypes));
    const emptyMsg = list.querySelector(".fb-filter-empty");
    if (!emptyMsg) return;
    emptyMsg.style.display = shown === 0 && rows.length > 0 ? "block" : "none";
    // Say which filter is the reason, and offer the way out of the period.
    const byPeriod = inPeriod.length === 0 && ofType.length > 0;
    // "No calls in this period" only if there really are none, of any type.
    const quiet = byPeriod && rows.every((row) => row.dataset.age === "" || Number(row.dataset.age) >= days);
    emptyMsg.replaceChildren(textSpan(this._t(quiet ? "no_period_match" : "no_filter_match")));
    if (!byPeriod) return;
    const all = document.createElement("button");
    all.type = "button";
    all.className = "fb-link-btn";
    all.textContent = this._t("show_all_calls");
    all.addEventListener("click", () => list.parentElement.querySelector('[data-period="all"]').click());
    emptyMsg.appendChild(all);
  }

  // Shows the first `rows` of `candidates` (all of them once the list was
  // opened up) and hides every other row. Below the list a button says how
  // many more there are, so older entries stay reachable from the card.
  // Returns how many rows are visible.
  _applyRowLimit(list, candidates, allRows, reapply) {
    const listKey = list.dataset.listKey;
    const showAll = this._ui.showAll.has(listKey);
    const limit = showAll ? Infinity : this._config.rows;
    const visible = new Set(candidates.slice(0, limit));
    for (const row of allRows) row.classList.toggle("fb-limit-hidden", !visible.has(row));

    const hidden = candidates.length - visible.size;
    let button = childWithClass(list.parentElement, "fb-more-btn");
    if (!showAll && hidden === 0) {
      if (button) button.remove();
      return visible.size;
    }
    if (!button) {
      button = document.createElement("button");
      button.type = "button";
      button.className = "fb-more-btn";
      list.after(button);
    }
    button.textContent = showAll ? this._t("show_less") : this._t("show_more", { n: hidden });
    button.setAttribute("aria-expanded", String(showAll));
    button.onclick = () => {
      if (this._ui.showAll.has(listKey)) this._ui.showAll.delete(listKey);
      else this._ui.showAll.add(listKey);
      reapply();
      const again = childWithClass(list.parentElement, "fb-more-btn");
      if (again) again.focus();
    };
    return visible.size;
  }

  _buildLegend(activeTypes, onChange, includeAb) {
    const t = this._t;
    const legend = document.createElement("div");
    legend.className = "fb-legend";
    const types = [
      { cls: "fb-out", label: t("legend_out") },
      { cls: "fb-in", label: t("legend_in") },
      { cls: "fb-miss", label: t("legend_miss") },
    ];
    if (includeAb) types.push({ cls: "fb-ab", label: t("legend_ab") });
    for (const type of types) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = `fb-legend-item ${type.cls}`;
      const active = activeTypes.has(type.cls);
      chip.classList.toggle("inactive", !active);
      chip.setAttribute("aria-pressed", String(active));
      chip.appendChild(document.createElement("i"));
      chip.appendChild(document.createTextNode(type.label));
      chip.addEventListener("click", () => {
        const nowInactive = chip.classList.toggle("inactive");
        chip.setAttribute("aria-pressed", String(!nowInactive));
        if (nowInactive) activeTypes.delete(type.cls);
        else activeTypes.add(type.cls);
        onChange();
      });
      legend.appendChild(chip);
    }
    return legend;
  }

  // ------------------------------------------------------------------
  // Answering machine
  // ------------------------------------------------------------------

  // Messages are renumbered by the box when one is deleted, so the index is
  // no identity; date and caller are.
  _messageKey(entityId, message) {
    return `${entityId}|msg|${message.date}|${message.number}`;
  }

  // Players and opened rows of messages that are gone would pile up for as
  // long as the card stays open.
  _pruneMessageState(messages, entityId) {
    const prefix = `${entityId}|msg|`;
    const current = new Set(messages.map((m) => this._messageKey(entityId, m)));
    for (const [key, player] of [...this._players]) {
      if (key.startsWith(prefix) && !current.has(key) && player.paused) {
        this._players.delete(key);
      }
    }
    for (const key of [...this._ui.expanded]) {
      if (key.startsWith(prefix) && !current.has(key)) this._ui.expanded.delete(key);
    }
  }

  _buildMessagesList(messages, entityId) {
    const t = this._t;
    this._pruneMessageState(messages, entityId);
    const body = document.createElement("div");
    const list = document.createElement("div");
    list.className = "fb-list";
    list.dataset.listKey = `messages|${entityId}`;
    body.appendChild(list);

    if (messages.length === 0) {
      list.appendChild(emptyNotice(t("no_messages")));
      return body;
    }
    const rows = messages.map((message) => this._buildMessageRow(message, entityId));
    for (const row of rows) list.appendChild(row);
    const apply = () => this._applyRowLimit(list, rows, rows, apply);
    if (this._ui.onlyNew) this._showOnlyNew(list, rows);
    else apply();
    return body;
  }

  _buildMessageRow(message, entityId) {
    const t = this._t;
    const key = this._messageKey(entityId, message);
    const row = document.createElement("div");
    row.className =
      "fb-row fb-vm" + (message.new ? " is-new" : "") + (this._ui.expanded.has(key) ? " is-expanded" : "");
    row.dataset.key = key;
    const masked = this._isMasked(key);

    const iconEl = document.createElement("div");
    iconEl.className = "fb-icon";
    iconEl.appendChild(haIcon("mdi:voicemail"));
    row.appendChild(iconEl);

    const main = document.createElement("div");
    main.className = "fb-main";
    main.appendChild(
      buildNameLine(
        t,
        displayName(t, message.name, message.reverse_name, message.number),
        message.is_spam,
        masked
      )
    );
    main.appendChild(metaLine([formatDatum(message.date, t), formatCallDuration(t, message.duration)]));
    row.appendChild(main);
    this._makeToggle(main, row, key, entityId);

    this._appendTamActions(row, entityId, message, key);
    const details = masked ? buildDetails([]) : buildDetails(messageDetails(t, message));
    const number = dialableNumber(message.number);
    if (!masked && number) {
      this._appendRowButtons(details, {
        key,
        entityId,
        number,
        item: message,
        outgoing: false,
        dial: this._config.show_dial !== false,
        dialLabel: "callback",
        manage: this._config.show_manage === true,
      });
    }
    row.appendChild(details);
    return row;
  }

  _getPlayer(key) {
    let player = this._players.get(key);
    if (!player) {
      player = new Audio();
      player.preload = "none";
      for (const name of ["play", "pause", "ended", "timeupdate", "loadedmetadata"]) {
        player.addEventListener(name, () => this._syncPlayerUi(key));
      }
      // A recording that cannot be loaded (box gone, session expired) leaves
      // the element "not paused" for good. Stop it, sign the URL again on the
      // next try, and say so - unless play() itself failed, which reports it.
      player.addEventListener("error", () => {
        player._signedAt = 0;
        if (!player.paused) player.pause();
        if (!player._starting) {
          const err = player.error;
          this._toast(this._t("err_load", { error: (err && (err.message || `code ${err.code}`)) || "?" }));
        }
        this._syncPlayerUi(key);
      });
      this._players.set(key, player);
    }
    return player;
  }

  _syncPlayerUi(key) {
    const player = this._players.get(key);
    const row = this._rows.get(key);
    if (player && row && row.isConnected) this._applyPlayerUi(row, player);
  }

  _applyPlayerUi(row, player) {
    const t = this._t;
    const playing = !player.paused && !player.ended && !player.error;
    row.classList.toggle("is-playing", playing);
    const percent = player.duration ? (player.currentTime / player.duration) * 100 : 0;
    const bar = row.querySelector(".fb-progress > span");
    if (bar) bar.style.width = `${percent}%`;
    const progress = row.querySelector(".fb-progress");
    if (progress) {
      const total = Number.isFinite(player.duration) ? player.duration : 0;
      progress.setAttribute("aria-valuemax", String(Math.round(total)));
      progress.setAttribute("aria-valuenow", String(Math.round(player.currentTime || 0)));
      progress.setAttribute(
        "aria-valuetext",
        `${formatSeconds(player.currentTime || 0)} / ${formatSeconds(total)}`
      );
    }
    const playBtn = row.querySelector(".fb-play");
    if (playBtn) {
      const label = playBtn.dataset.offline
        ? t("offline_action")
        : playing
          ? t("pause")
          : t("play");
      playBtn.setAttribute("aria-label", label);
      playBtn.title = label;
    }
  }

  // Play/Delete buttons, playback progress bar and delete-confirm box -
  // shared between a standalone TAM message row and a call-list row for a
  // call that went to the answering machine (linked via the card's optional
  // `tam_entity` option). `actionsContainer` lets the play/delete buttons land
  // in a different element than `row` itself (the merged call-row view groups
  // them with the chevron in a small end-of-row wrapper).
  _appendTamActions(row, entityId, message, key, actionsContainer) {
    const t = this._t;
    this._rows.set(key, row);
    const player = this._getPlayer(key);

    const actions = document.createElement("div");
    actions.className = "fb-actions";

    const playBtn = document.createElement("button");
    playBtn.type = "button";
    playBtn.className = "fb-btn fb-play";
    playBtn.appendChild(haIcon("mdi:play", "icon-play"));
    playBtn.appendChild(haIcon("mdi:pause", "icon-pause"));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "fb-btn fb-del";
    delBtn.title = t("delete");
    delBtn.setAttribute("aria-label", t("delete"));
    delBtn.appendChild(haIcon("mdi:trash-can-outline"));

    // Without the box neither the recording nor a delete can work. A
    // recording that is already playing can still be paused.
    const offline = this._offline.has(entityId);
    if (offline) {
      delBtn.disabled = true;
      delBtn.title = t("offline_action");
      delBtn.setAttribute("aria-label", t("offline_action"));
      if (player.paused) {
        playBtn.disabled = true;
        playBtn.dataset.offline = "1";
      }
      this._ui.confirming.delete(key);
    }

    actions.appendChild(playBtn);
    actions.appendChild(delBtn);
    (actionsContainer || row).appendChild(actions);

    const progress = document.createElement("div");
    progress.className = "fb-progress";
    progress.setAttribute("role", "slider");
    progress.tabIndex = 0;
    progress.setAttribute("aria-label", t("seek"));
    progress.setAttribute("aria-valuemin", "0");
    progress.setAttribute("aria-valuemax", "0");
    progress.setAttribute("aria-valuenow", "0");
    progress.appendChild(document.createElement("span"));
    progress.addEventListener("click", (event) => {
      if (!player.duration) return;
      const box = progress.getBoundingClientRect();
      player.currentTime = ((event.clientX - box.left) / box.width) * player.duration;
    });
    progress.addEventListener("keydown", (event) => {
      if (!player.duration) return;
      const steps = { ArrowLeft: -5, ArrowDown: -5, ArrowRight: 5, ArrowUp: 5, PageDown: -15, PageUp: 15 };
      let target;
      if (event.key in steps) target = player.currentTime + steps[event.key];
      else if (event.key === "Home") target = 0;
      else if (event.key === "End") target = player.duration;
      else return;
      event.preventDefault();
      player.currentTime = Math.min(Math.max(target, 0), player.duration);
    });
    row.appendChild(progress);

    const confirm = document.createElement("div");
    confirm.className = "fb-confirm";
    confirm.setAttribute("role", "alertdialog");
    confirm.setAttribute("aria-label", t("confirm_delete"));
    confirm.appendChild(textSpan(t("confirm_delete")));
    const buttons = document.createElement("span");
    const no = document.createElement("button");
    no.type = "button";
    no.className = "fb-confirm-no";
    no.textContent = t("cancel");
    const yes = document.createElement("button");
    yes.type = "button";
    yes.className = "fb-confirm-yes";
    yes.textContent = t("delete");
    buttons.appendChild(no);
    buttons.appendChild(yes);
    confirm.appendChild(buttons);
    row.appendChild(confirm);
    if (this._ui.confirming.has(key)) row.classList.add("is-confirming");
    yes.disabled = this._ui.deleting.has(key);

    this._applyPlayerUi(row, player);

    playBtn.addEventListener("click", () => this._handlePlay(entityId, message, key, playBtn));
    delBtn.addEventListener("click", () => {
      row.classList.add("is-confirming");
      this._ui.confirming.add(key);
      // Deleting cannot be undone: start on "Cancel".
      no.focus();
    });
    const cancelConfirm = () => {
      row.classList.remove("is-confirming");
      this._ui.confirming.delete(key);
      delBtn.focus();
    };
    no.addEventListener("click", cancelConfirm);
    confirm.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      // Close the question only, not a dialog the card may sit in.
      event.stopPropagation();
      cancelConfirm();
    });
    yes.addEventListener("click", () => this._handleDelete(entityId, message, key, row));
  }

  async _handlePlay(entityId, message, key, playBtn) {
    const t = this._t;
    const player = this._getPlayer(key);
    if (!player.paused && !player.error) {
      player.pause();
      return;
    }
    if (!message.recording_path) {
      this._toast(t("no_recording"));
      return;
    }
    for (const other of this._players.values()) {
      if (other !== player) other.pause();
    }
    playBtn.disabled = true;
    player._starting = true;
    try {
      // The recording is streamed from the box by the integration, behind
      // Home Assistant's login. A plain <audio> element cannot send the
      // auth header, so it gets a short-lived signed URL instead.
      if (
        !player.src ||
        !player._signedAt ||
        player._path !== message.recording_path ||
        Date.now() - player._signedAt > SIGN_REUSE_MS
      ) {
        const signed = await this._hass.callWS({
          type: "auth/sign_path",
          path: message.recording_path,
          expires: SIGN_EXPIRES_SECONDS,
        });
        player.src = signed.path;
        player._signedAt = Date.now();
        player._path = message.recording_path;
      }
      await player.play();
      if (this._config.mark_read_on_play !== false && message.new) {
        this._hass
          .callService("fritzbox_phone", "mark_message_read", {
            entity_id: entityId,
            message_index: message.index,
            message_key: message.key,
            read: true,
          })
          .catch((err) => {
            this._toast(t("err_mark_read", { error: (err && err.message) || err }));
          });
      }
    } catch (err) {
      player._signedAt = 0;
      if (!player.paused) player.pause();
      this._syncPlayerUi(key);
      this._toast(t("err_load", { error: (err && err.message) || err }));
    } finally {
      player._starting = false;
      playBtn.disabled = false;
    }
  }

  async _handleDelete(entityId, message, key, row) {
    const t = this._t;
    // The box renumbers its messages after a delete, so a second request
    // for the same row must never go out while the first is still running.
    // The row may be redrawn meanwhile, hence the card-level set.
    if (this._ui.deleting.has(key)) return;
    this._ui.deleting.add(key);
    const yes = row.querySelector(".fb-confirm-yes");
    if (yes) yes.disabled = true;
    try {
      await this._hass.callService("fritzbox_phone", "delete_message", {
        entity_id: entityId,
        message_index: message.index,
        message_key: message.key,
      });
      const player = this._players.get(key);
      if (player) {
        player.pause();
        this._players.delete(key);
      }
      this._ui.confirming.delete(key);
      this._ui.expanded.delete(key);
      // The focused button disappears with the row: hand the focus to the
      // neighbouring row so keyboard users do not start from the top again.
      const visible = [...row.parentElement.querySelectorAll(".fb-row:not(.fb-limit-hidden)")];
      const at = visible.indexOf(row);
      const neighbour = visible[at + 1] || visible[at - 1];
      const hadFocus = row.contains(this.shadowRoot.activeElement);
      row.remove();
      const next =
        hadFocus &&
        (neighbour
          ? neighbour.querySelector(".fb-main")
          : this.shadowRoot.querySelector("button.fb-pill"));
      if (next) next.focus();
    } catch (err) {
      row.classList.remove("is-confirming");
      this._ui.confirming.delete(key);
      this._toast(t("err_delete", { error: (err && err.message) || err }));
    } finally {
      this._ui.deleting.delete(key);
      if (yes) yes.disabled = false;
    }
  }

  // ------------------------------------------------------------------
  // Phonebook
  // ------------------------------------------------------------------

  _buildPhonebook(contacts, entityId) {
    const t = this._t;
    const body = document.createElement("div");
    body.className = "fb-phonebook";

    const input = document.createElement("input");
    input.type = "search";
    input.className = "fb-search";
    input.placeholder = t("search");
    input.setAttribute("aria-label", t("search"));
    input.value = this._search;
    body.appendChild(input);

    const list = document.createElement("div");
    list.className = "fb-list";
    body.appendChild(list);

    const sorted = [...contacts].sort((a, b) =>
      String(a.name).localeCompare(String(b.name), this._t.lang)
    );
    const renderList = () => {
      list.replaceChildren();
      const query = this._search.trim().toLowerCase();
      const queryDigits = query.replace(/\D/g, "");
      const matches = sorted.filter(
        (contact) =>
          !query ||
          String(contact.name).toLowerCase().includes(query) ||
          (queryDigits.length > 0 &&
            contact.numbers.some((n) => normalizeNumberForMatch(n.number).includes(queryDigits)))
      );
      if (matches.length === 0) {
        list.appendChild(emptyNotice(contacts.length === 0 ? t("no_contacts") : t("no_matches")));
        return;
      }
      const shown = matches.slice(0, this._config.rows);
      for (const contact of shown) list.appendChild(this._buildContactRow(contact, entityId));
      if (matches.length > shown.length) {
        const more = document.createElement("div");
        more.className = "fb-more";
        more.textContent = t("more_contacts", { n: matches.length - shown.length });
        list.appendChild(more);
      }
    };
    input.addEventListener("input", () => {
      this._search = input.value;
      renderList();
    });
    renderList();
    return body;
  }

  _buildContactRow(contact, entityId) {
    const row = document.createElement("div");
    row.className = "fb-row fb-contact";
    const key = `contact:${entityId}:${contact.uniqueid || contact.name}`;
    row.dataset.key = key;
    const masked = this._isMasked(key);

    const iconEl = document.createElement("div");
    iconEl.className = "fb-icon";
    iconEl.appendChild(haIcon(contact.vip ? "mdi:star" : "mdi:account"));
    row.appendChild(iconEl);

    const main = document.createElement("div");
    main.className = "fb-main";
    const nameRow = document.createElement("div");
    nameRow.className = "fb-name-row";
    const name = document.createElement("span");
    name.className = "fb-name";
    if (masked) {
      const dots = textSpan("••••••");
      dots.setAttribute("aria-hidden", "true");
      const hint = textSpan(this._t("hidden"));
      hint.className = "fb-sr";
      name.append(dots, hint);
    } else {
      name.textContent = contact.name;
    }
    nameRow.appendChild(name);
    if (contact.vip) {
      const badge = document.createElement("span");
      badge.className = "fb-vip-badge";
      badge.textContent = this._t("vip");
      nameRow.appendChild(badge);
    }
    main.appendChild(nameRow);

    const numbers = document.createElement("div");
    numbers.className = "fb-numbers";
    for (const entry of masked ? [] : contact.numbers) {
      const line = document.createElement("div");
      line.className = "fb-number-line";
      const text = textSpan(entry.type ? `${entry.type}: ${entry.number}` : entry.number);
      text.className = "fb-number-text";
      line.appendChild(text);
      const dialable = dialableNumber(entry.number);
      if (this._config.show_dial !== false && dialable) {
        line.appendChild(this._buildDialButton(dialable, entityId, "call"));
      }
      numbers.appendChild(line);
    }
    main.appendChild(numbers);
    row.appendChild(main);
    if (masked) {
      main.setAttribute("role", "button");
      main.tabIndex = 0;
      main.addEventListener("click", () => this._reveal(key));
      main.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          this._reveal(key);
        }
      });
    }
    return row;
  }
}

// Values of the card option `hidden_types` -> the legend's filter classes.
const HIDDEN_TYPE_CLASSES = {
  outgoing: "fb-out",
  incoming: "fb-in",
  missed: "fb-miss",
  answering_machine: "fb-ab",
};

class FritzboxPhoneCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  connectedCallback() {
    this._render();
  }

  // Only the options that mean something for the chosen entity are offered.
  _kind() {
    const stateObj = this._hass && this._config && this._hass.states[this._config.entity];
    const attrs = (stateObj && stateObj.attributes) || {};
    if (Array.isArray(attrs.calls)) return "calls";
    if (Array.isArray(attrs.messages)) return "messages";
    if (Array.isArray(attrs.contacts)) return "phonebook";
    if (stateObj && CALLMONITOR_STATES.includes(stateObj.state)) return "monitor";
    return "unknown";
  }

  // The integration also has plain number sensors (calls/talk time today)
  // the card cannot show, so the pickers list only the usable ones.
  _pickable(wanted) {
    if (wanted === "calls") return this._pickCallLists();
    const states = (this._hass && this._hass.states) || {};
    const ids = Object.keys(states).filter((id) => {
      if (!id.startsWith("sensor.")) return false;
      const entry = this._hass.entities && this._hass.entities[id];
      if (entry && entry.platform !== "fritzbox_phone") return false;
      const attrs = states[id].attributes || {};
      return (
        (wanted !== "messages" && (Array.isArray(attrs.calls) || Array.isArray(attrs.contacts))) ||
        Array.isArray(attrs.messages) ||
        (wanted !== "messages" && CALLMONITOR_STATES.includes(states[id].state))
      );
    });
    return { entity: { domain: "sensor", integration: "fritzbox_phone", include_entities: ids } };
  }

  _pickCallLists() {
    const all = this._pickable().entity.include_entities;
    const ids = all.filter((id) => Array.isArray((this._hass.states[id].attributes || {}).calls));
    return { entity: { domain: "sensor", integration: "fritzbox_phone", include_entities: ids } };
  }

  // The phones the box can ring for a call back, from the integration's
  // phones sensor (attribute dial_phones).
  _dialPhones() {
    const states = (this._hass && this._hass.states) || {};
    for (const id of Object.keys(states)) {
      if (!id.startsWith("sensor.")) continue;
      const entry = this._hass.entities && this._hass.entities[id];
      if (entry && entry.platform !== "fritzbox_phone") continue;
      const phones = (states[id].attributes || {}).dial_phones;
      if (Array.isArray(phones) && phones.length) return phones;
    }
    return [];
  }

  _schema() {
    const t = makeTranslator(this._hass);
    const ownEntities = this._pickable();
    const tamEntities = this._pickable("messages");
    const kind = this._kind();
    const schema = [
      { name: "entity", selector: ownEntities },
      { name: "title", selector: { text: {} } },
    ];
    if (["calls", "messages", "phonebook"].includes(kind)) {
      schema.push({ name: "rows", selector: { number: { min: 1, max: 50, mode: "box" } } });
    }
    if (kind === "calls") {
      schema.push(
        { name: "show_legend", selector: { boolean: {} } },
        {
          name: "new_calls_entity",
          selector: { entity: { domain: "sensor", integration: "fritzbox_phone" } },
        },
        {
          name: "mark_seen_entity",
          selector: { entity: { domain: "button", integration: "fritzbox_phone" } },
        },
        {
          name: "hidden_types",
          selector: {
            select: {
              multiple: true,
              mode: "list",
              options: [
                { value: "outgoing", label: t("legend_out") },
                { value: "incoming", label: t("legend_in") },
                { value: "missed", label: t("legend_miss") },
                { value: "answering_machine", label: t("legend_ab") },
              ],
            },
          },
        },
        { name: "show_stats", selector: { boolean: {} } },
        { name: "tam_entity", selector: tamEntities }
      );
    }
    if (kind === "monitor") {
      schema.push({ name: "calls_entity", selector: this._pickable("calls") });
    }
    if (kind === "messages") {
      schema.push({ name: "mark_read_on_play", selector: { boolean: {} } });
    }
    if (["calls", "messages", "phonebook", "monitor"].includes(kind)) {
      schema.push({ name: "show_dial", selector: { boolean: {} } });
      const phones = this._dialPhones();
      if (phones.length) {
        schema.push({
          name: "dial_phone",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "", label: t("e_dial_phone_box") },
                ...phones.map((phone) => ({ value: phone, label: phone })),
              ],
            },
          },
        });
      }
    }
    if (["calls", "messages", "monitor"].includes(kind)) {
      schema.push({ name: "show_manage", selector: { boolean: {} } });
    }
    if (["calls", "messages", "phonebook"].includes(kind)) {
      schema.push({
        name: "privacy",
        selector: {
          select: {
            mode: "dropdown",
            options: [
              { value: "auto", label: t("e_privacy_auto") },
              { value: "on", label: t("e_privacy_on") },
              { value: "off", label: t("e_privacy_off") },
            ],
          },
        },
      });
    }
    if (["calls", "messages", "monitor"].includes(kind)) {
      schema.push({
        name: "tap_action",
        selector: {
          select: {
            mode: "dropdown",
            options: [
              { value: "expand", label: t("e_tap_expand") },
              { value: "more-info", label: t("e_tap_more_info") },
            ],
          },
        },
      });
    }
    return schema;
  }

  _render() {
    if (!this._hass || !this._config) return;
    const t = makeTranslator(this._hass);
    let form = this.querySelector("ha-form");
    if (!form) {
      this.replaceChildren();
      form = document.createElement("ha-form");
      form.addEventListener("value-changed", (ev) => {
        ev.stopPropagation();
        this._config = ev.detail.value;
        this.dispatchEvent(
          new CustomEvent("config-changed", {
            detail: { config: this._config },
            bubbles: true,
            composed: true,
          })
        );
      });
      this.appendChild(form);
    }
    form.hass = this._hass;
    form.schema = this._schema();
    form.data = {
      rows: DEFAULT_ROWS,
      mark_read_on_play: true,
      show_legend: true,
      show_stats: true,
      show_dial: true,
      tap_action: "expand",
      privacy: "auto",
      ...this._config,
    };
    form.computeLabel = (schemaItem) => t(`e_${schemaItem.name}`);
  }
}

// The integration loads this file itself and an older setup may have added it
// as a dashboard resource too: defining the elements twice would throw.
if (!customElements.get(CARD_TAG)) {
  customElements.define(CARD_TAG, FritzboxPhoneCard);
  customElements.define(EDITOR_TAG, FritzboxPhoneCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === CARD_TAG)) {
  // No hass object exists at load time; the browser language picks the text.
  const t = makeTranslator({ language: navigator.language });
  window.customCards.push({
    type: CARD_TAG,
    name: t("card_name"),
    description: t("card_description"),
    preview: true,
  });
}
