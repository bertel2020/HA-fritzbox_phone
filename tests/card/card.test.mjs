import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";

import { JSDOM } from "jsdom";

const here = dirname(fileURLToPath(import.meta.url));
const SOURCE = readFileSync(
  process.env.CARD_FILE ||
    join(here, "../../custom_components/fritzbox_phone/www/fritzbox-phone-card.js"),
  "utf-8"
);

// A stand-in for <audio>: remembers what happened to it, plays instantly.
class FakeAudio extends EventTarget {
  constructor() {
    super();
    this.paused = true;
    this.ended = false;
    this.duration = 10;
    this.currentTime = 0;
    this.src = "";
    FakeAudio.instances.push(this);
  }
  async play() {
    this.paused = false;
    this.dispatchEvent(new Event("play"));
  }
  pause() {
    if (this.paused) return;
    this.paused = true;
    this.dispatchEvent(new Event("pause"));
  }
}
FakeAudio.instances = [];

// Cards keep a timer for the next midnight; closing the windows lets the
// test process exit.
const windows = [];
after(() => windows.forEach((window) => window.close()));

function load() {
  const dom = new JSDOM("<!doctype html><body></body>", { runScripts: "outside-only", pretendToBeVisual: true });
  const { window } = dom;
  windows.push(window);
  window.Audio = FakeAudio;
  FakeAudio.instances = [];
  window.eval(SOURCE);
  return window;
}

function makeHass(states, extra = {}) {
  const calls = [];
  return {
    states,
    language: "en",
    locale: { language: "en" },
    entities: { "sensor.calls": { device_id: "dev1" } },
    calls,
    async callService(domain, service, data, target) {
      calls.push({ domain, service, data, target });
    },
    async callWS(msg) {
      calls.push({ ws: msg });
      return { path: `${msg.path}?authSig=abc` };
    },
    ...extra,
  };
}

function state(entityId, value, attributes = {}) {
  return { entity_id: entityId, state: value, attributes: { friendly_name: entityId, ...attributes } };
}

function mount(window, config, hass) {
  const card = window.document.createElement("fritzbox-phone-card");
  window.document.body.appendChild(card);
  card.setConfig(config);
  card.hass = hass;
  return card;
}

const call = (id, extra = {}) => ({
  id,
  type: "incoming",
  name: null,
  caller_number: "030123456",
  called_number: "0301111",
  device: "Phone",
  date: "01.01.26 10:00",
  duration: "0:01",
  is_fax: false,
  is_answering_machine: false,
  ...extra,
});

const message = (index, extra = {}) => ({
  index,
  number: "030123456",
  date: `01.01.26 10:0${index}`,
  key: `k${index}`,
  duration: "0:10",
  new: true,
  in_phonebook: false,
  recording_path: `/api/fritzbox_phone/recording/e1/0/${index}`,
  ...extra,
});

const root = (card) => card.shadowRoot;
const text = (card) => root(card).textContent;

test("caller data is rendered as text, never as markup", () => {
  const window = load();
  const evil = '<img src=x onerror="alert(1)"><script>alert(2)</script>';
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", {
      calls: [
        call("1", {
          name: evil,
          caller_number: evil,
          device: evil,
          area_name: evil,
          spam_location: evil,
          reverse_category: evil,
        }),
      ],
    }),
  });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  assert.equal(root(card).querySelectorAll("img, script").length, 0);
  assert.ok(text(card).includes(evil));
});

test("redraws keep opened rows and legend filters", () => {
  const window = load();
  const calls = [call("1"), call("2", { type: "outgoing" })];
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "2", { calls }) });
  const card = mount(window, { entity: "sensor.calls" }, hass);

  root(card).querySelector('.fb-row[data-type="fb-in"] .fb-main').click();
  root(card).querySelector(".fb-legend-item.fb-out").click();

  // Home Assistant delivers a new state object.
  card.hass = makeHass({ "sensor.calls": state("sensor.calls", "2", { calls: [...calls] }) });

  const incoming = root(card).querySelector('.fb-row[data-type="fb-in"]');
  assert.ok(incoming.classList.contains("is-expanded"));
  assert.equal(incoming.querySelector(".fb-main").getAttribute("aria-expanded"), "true");
  const outgoing = root(card).querySelector('.fb-row[data-type="fb-out"]');
  assert.ok(outgoing.classList.contains("fb-limit-hidden"));
  assert.equal(root(card).querySelector(".fb-legend-item.fb-out").getAttribute("aria-pressed"), "false");
});

test("rows can be operated with the keyboard", () => {
  const window = load();
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call("1")] }) });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  const main = root(card).querySelector(".fb-main");
  assert.equal(main.getAttribute("role"), "button");
  assert.equal(main.tabIndex, 0);
  main.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  assert.equal(main.getAttribute("aria-expanded"), "true");
  main.dispatchEvent(new window.KeyboardEvent("keydown", { key: " ", bubbles: true }));
  assert.equal(main.getAttribute("aria-expanded"), "false");
});

test("audio keeps playing when the state is redrawn", async () => {
  const window = load();
  const messages = [message(1), message(2, { number: "030999" })];
  const first = makeHass({ "sensor.tam": state("sensor.tam", "2", { messages }) });
  const card = mount(window, { entity: "sensor.tam" }, first);

  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));

  assert.equal(FakeAudio.instances.length, 2); // one player per message, none in the DOM
  const player = FakeAudio.instances[0];
  assert.equal(player.paused, false);
  assert.match(player.src, /authSig=abc$/);
  assert.ok(first.calls.some((c) => c.ws && c.ws.type === "auth/sign_path"));
  assert.ok(first.calls.some((c) => c.service === "mark_message_read"));

  // marking it read changes the state -> the card is redrawn
  const read = [message(1, { new: false }), message(2, { number: "030999" })];
  card.hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: read }) });

  assert.equal(player.paused, false, "playback must survive the redraw");
  assert.ok(root(card).querySelector(".fb-row.is-playing"));
  assert.equal(root(card).querySelector(".fb-play").getAttribute("aria-label"), "Pause");

  // pausing works on the redrawn button
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(player.paused, true);
  assert.equal(root(card).querySelector(".fb-row.is-playing"), null);
});

test("a message without a recording says so instead of failing", async () => {
  const window = load();
  const hass = makeHass({
    "sensor.tam": state("sensor.tam", "1", { messages: [message(1, { recording_path: null })] }),
  });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  const notices = [];
  card.addEventListener("hass-notification", (e) => notices.push(e.detail.message));
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(notices, ["This message has no recording."]);
});

test("delete asks first, then removes the row", async () => {
  const window = load();
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  const row = root(card).querySelector(".fb-row");

  root(card).querySelector(".fb-del").click();
  assert.ok(row.classList.contains("is-confirming"));
  // deleting cannot be undone: the focus starts on "Cancel"
  assert.equal(root(card).activeElement, root(card).querySelector(".fb-confirm-no"));
  // a redraw while the question is open keeps it open
  const redrawn = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  card.hass = redrawn;
  assert.ok(root(card).querySelector(".fb-row").classList.contains("is-confirming"));

  root(card).querySelector(".fb-confirm-yes").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.ok(redrawn.calls.some((c) => c.service === "delete_message" && c.data.message_index === 1 && c.data.message_key === "k1"));
  assert.equal(root(card).querySelectorAll(".fb-row").length, 0);
});

test("escape closes the delete question and returns the focus", () => {
  const window = load();
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  const row = root(card).querySelector(".fb-row");

  root(card).querySelector(".fb-del").click();
  assert.ok(row.classList.contains("is-confirming"));
  root(card)
    .querySelector(".fb-confirm-yes")
    .dispatchEvent(new window.KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  assert.equal(row.classList.contains("is-confirming"), false);
  assert.equal(root(card).activeElement, root(card).querySelector(".fb-del"));
  assert.equal(hass.calls.some((c) => c.service === "delete_message"), false);
});

test("after a delete the focus moves to the next row", async () => {
  const window = load();
  const messages = [message(1), message(2)];
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "2", { messages }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);

  root(card).querySelector(".fb-del").click();
  const yes = root(card).querySelector(".fb-confirm-yes");
  yes.focus();
  yes.click();
  await new Promise((resolve) => setTimeout(resolve, 0));

  assert.equal(root(card).querySelectorAll(".fb-row").length, 1);
  assert.equal(root(card).activeElement, root(card).querySelector(".fb-main"));
});

test("a failed mark-as-read is reported while the message keeps playing", async () => {
  const window = load();
  const messages = [message(1)];
  const hass = makeHass(
    { "sensor.tam": state("sensor.tam", "1", { messages }) },
    {
      async callService(domain, service) {
        if (service === "mark_message_read") throw new Error("box offline");
      },
    }
  );
  const card = mount(window, { entity: "sensor.tam" }, hass);
  const notes = [];
  card.addEventListener("hass-notification", (event) => notes.push(event.detail.message));

  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));

  assert.equal(FakeAudio.instances[0].paused, false);
  assert.equal(notes.length, 1);
  assert.match(notes[0], /box offline/);
});

test("the seek bar is a slider that arrow keys can move", async () => {
  const window = load();
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));

  const player = FakeAudio.instances[0];
  const bar = root(card).querySelector(".fb-progress");
  assert.equal(bar.getAttribute("role"), "slider");
  assert.equal(bar.tabIndex, 0);
  assert.equal(bar.getAttribute("aria-valuemax"), "10");

  const press = (key) =>
    bar.dispatchEvent(new window.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  press("ArrowRight");
  assert.equal(player.currentTime, 5);
  press("ArrowRight");
  press("ArrowRight");
  assert.equal(player.currentTime, 10); // stops at the end
  press("Home");
  assert.equal(player.currentTime, 0);
  press("ArrowLeft");
  assert.equal(player.currentTime, 0); // and at the start
  player.currentTime = 7;
  player.dispatchEvent(new Event("timeupdate"));
  assert.equal(bar.getAttribute("aria-valuenow"), "7");
  assert.equal(bar.getAttribute("aria-valuetext"), "0:07 / 0:10");
});

test("a double click on delete sends one request only", async () => {
  const window = load();
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);

  root(card).querySelector(".fb-del").click();
  const yes = root(card).querySelector(".fb-confirm-yes");
  yes.click();
  yes.click();
  assert.equal(yes.disabled, true);
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(hass.calls.filter((c) => c.service === "delete_message").length, 1);
});

test("a list stays visible as stale while the entity is unavailable", () => {
  const window = load();
  const live = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  live.states["sensor.tam"].last_updated = "2026-01-01T10:15:00+00:00";
  const card = mount(window, { entity: "sensor.tam" }, live);
  assert.equal(root(card).querySelector(".fb-stale"), null);

  card.hass = makeHass({ "sensor.tam": { entity_id: "sensor.tam", state: "unavailable", attributes: {} } });
  assert.equal(root(card).querySelectorAll(".fb-row").length, 1);
  const notice = root(card).querySelector(".fb-stale");
  assert.ok(notice);
  assert.equal(notice.getAttribute("role"), "status");
  assert.match(notice.textContent, /Connection to the FRITZ!Box lost/);
  assert.doesNotMatch(text(card), /is unavailable/);

  card.hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  assert.equal(root(card).querySelector(".fb-stale"), null);
});

test("without a list seen before an unavailable entity shows the plain notice", () => {
  const window = load();
  const down = makeHass({ "sensor.tam": { entity_id: "sensor.tam", state: "unavailable", attributes: {} } });
  const card = mount(window, { entity: "sensor.tam" }, down);
  assert.equal(root(card).querySelector(".fb-stale"), null);
  assert.match(text(card), /sensor\.tam is unavailable/);
});

test("a linked answering machine going down marks the call list as partly stale", () => {
  const window = load();
  const calls = [call("1", { is_answering_machine: true, tam_index: 0, tam_message_index: 1 })];
  const up = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls }),
    "sensor.tam": state("sensor.tam", "1", { tam_index: 0, messages: [message(1)] }),
  });
  const card = mount(window, { entity: "sensor.calls", tam_entity: "sensor.tam" }, up);

  card.hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls }),
    "sensor.tam": { entity_id: "sensor.tam", state: "unavailable", attributes: {} },
  });
  assert.ok(root(card).querySelector(".fb-stale"));
  assert.ok(root(card).querySelector(".fb-play"), "the recording row is still there");
});

test("actions that need the box are disabled while the list is stale", () => {
  const window = load();
  const calls = [call("1", { is_answering_machine: true, tam_index: 0, tam_message_index: 1 })];
  const up = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls }),
    "sensor.tam": state("sensor.tam", "1", { tam_index: 0, messages: [message(1)] }),
  });
  const card = mount(window, { entity: "sensor.calls", tam_entity: "sensor.tam" }, up);
  const dial = () => root(card).querySelector(".fb-link-btn");
  assert.equal(root(card).querySelector(".fb-play").disabled, false);
  assert.equal(dial().disabled, false);

  // only the answering machine is down: recordings are locked, dialling is not
  card.hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls }),
    "sensor.tam": { entity_id: "sensor.tam", state: "unavailable", attributes: {} },
  });
  assert.equal(root(card).querySelector(".fb-play").disabled, true);
  assert.equal(root(card).querySelector(".fb-del").disabled, true);
  assert.match(root(card).querySelector(".fb-del").title, /Not possible/);
  assert.equal(dial().disabled, false);

  // the call list is down as well: dialling is locked too
  card.hass = makeHass({
    "sensor.calls": { entity_id: "sensor.calls", state: "unavailable", attributes: {} },
    "sensor.tam": { entity_id: "sensor.tam", state: "unavailable", attributes: {} },
  });
  assert.equal(dial().disabled, true);

  // and everything is back when the box is
  card.hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls }),
    "sensor.tam": state("sensor.tam", "1", { tam_index: 0, messages: [message(1)] }),
  });
  assert.equal(root(card).querySelector(".fb-play").disabled, false);
  assert.equal(root(card).querySelector(".fb-del").disabled, false);
  assert.equal(dial().disabled, false);
});

test("an open delete question closes when the connection drops", () => {
  const window = load();
  const messages = [message(1)];
  const card = mount(window, { entity: "sensor.tam" }, makeHass({ "sensor.tam": state("sensor.tam", "1", { messages }) }));
  root(card).querySelector(".fb-del").click();
  assert.ok(root(card).querySelector(".fb-row").classList.contains("is-confirming"));

  card.hass = makeHass({ "sensor.tam": { entity_id: "sensor.tam", state: "unavailable", attributes: {} } });
  assert.equal(root(card).querySelector(".fb-row").classList.contains("is-confirming"), false);
});

const privateCalls = () => [
  call("1", { name: "Anna Schmidt", caller_number: "03055512345", device: "Wohnzimmer" }),
];

test("privacy mode hides names and numbers until a row is tapped", () => {
  const window = load();
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls: privateCalls(), privacy_mode: true }),
  });
  const card = mount(window, { entity: "sensor.calls" }, hass);

  assert.doesNotMatch(text(card), /Anna|03055512345/);
  assert.match(text(card), /••••••/);
  assert.match(text(card), /Wohnzimmer/); // time and device are not sensitive
  assert.equal(root(card).querySelector(".fb-link-btn"), null, "no call back button while hidden");

  root(card).querySelector(".fb-main").click();
  assert.match(text(card), /Anna Schmidt/);
  assert.match(text(card), /03055512345/);
  assert.ok(root(card).querySelector(".fb-row").classList.contains("is-expanded"));
  assert.ok(root(card).querySelector(".fb-link-btn"));
});

test("a revealed row is hidden again after a while", () => {
  const window = load();
  const timers = [];
  window.setTimeout = (fn, ms) => timers.push({ fn, ms }) && timers.length;
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls: privateCalls(), privacy_mode: true }),
  });
  const card = mount(window, { entity: "sensor.calls" }, hass);

  root(card).querySelector(".fb-main").click();
  assert.match(text(card), /Anna Schmidt/);
  // The other timer on the card is the one for the next midnight.
  timers.findLast((timer) => timer.ms < 60_000).fn();
  assert.doesNotMatch(text(card), /Anna|03055512345/);
  assert.equal(root(card).querySelector(".fb-row").classList.contains("is-expanded"), false);
});

test("the card option overrides the integration's privacy setting", () => {
  const window = load();
  const on = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: privateCalls(), privacy_mode: false }) });
  assert.doesNotMatch(text(mount(window, { entity: "sensor.calls", privacy: "on" }, on)), /Anna/);

  const off = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: privateCalls(), privacy_mode: true }) });
  assert.match(text(mount(window, { entity: "sensor.calls", privacy: "off" }, off)), /Anna Schmidt/);
});

test("privacy mode hides phonebook contacts and answering machine callers too", () => {
  const window = load();
  const book = makeHass({
    "sensor.book": state("sensor.book", "1", {
      contacts: [{ name: "Anna Schmidt", vip: false, numbers: [{ type: "Mobil", number: "0171 1234567" }] }],
      privacy_mode: true,
    }),
  });
  const phonebook = mount(window, { entity: "sensor.book" }, book);
  assert.doesNotMatch(text(phonebook), /Anna|1234567/);
  root(phonebook).querySelector(".fb-contact .fb-main").click();
  assert.match(text(phonebook), /Anna Schmidt/);
  assert.match(text(phonebook), /1234567/);

  const tam = makeHass({
    "sensor.tam": state("sensor.tam", "1", { messages: [message(1, { name: "Anna Schmidt" })], privacy_mode: true }),
  });
  const messages = mount(window, { entity: "sensor.tam" }, tam);
  assert.doesNotMatch(text(messages), /Anna|030123456/);
  assert.ok(root(messages).querySelector(".fb-play"), "the recording stays playable");
});

test("a call is linked to its message by the integration's index", () => {
  const window = load();
  const calls = [
    call("1", { is_answering_machine: true, caller_number: "999", tam_index: 0, tam_message_index: 2 }),
  ];
  const messages = [message(1, { number: "999" }), message(2, { number: "000" })];
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls }),
    "sensor.tam": state("sensor.tam", "2", { tam_index: 0, messages }),
  });
  const card = mount(window, { entity: "sensor.calls", tam_entity: "sensor.tam" }, hass);
  const rows = [...root(card).querySelectorAll(".fb-row")];
  // message 2 is the exact match even though message 1 has the caller's number
  assert.ok(rows.some((r) => r.dataset.key.includes("01.01.26 10:02|000")));
  // message 1 matches no call, so it gets its own row instead of vanishing
  assert.equal(rows.length, 2);
  assert.ok(rows.some((r) => r.dataset.key.includes("01.01.26 10:01|999")));
  assert.match(text(card), /2 new/);
});

test("call back dials through the integration, targeted at the box", async () => {
  const window = load();
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call("1")] }) });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  const notices = [];
  card.addEventListener("hass-notification", (e) => notices.push(e.detail.message));

  root(card).querySelector(".fb-link-btn").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  // (round-tripped: the card's objects come from the jsdom realm)
  assert.deepEqual(JSON.parse(JSON.stringify(hass.calls[0])), {
    domain: "fritzbox_phone",
    service: "dial",
    data: { number: "030123456" },
    target: { device_id: "dev1" },
  });
  assert.equal(notices.length, 1);
});

test("the button says call back for callers and call again for outgoing calls", () => {
  const window = load();
  const calls = [call("1"), call("2", { type: "outgoing", called_number: "0301111", caller_number: "075271" })];
  const card = mount(
    window,
    { entity: "sensor.calls" },
    makeHass({ "sensor.calls": state("sensor.calls", "2", { calls }) }),
  );
  const label = (type) =>
    root(card).querySelector(`.fb-row[data-type="${type}"] .fb-link-btn`).textContent.trim();
  assert.equal(label("fb-in"), "Call back");
  assert.equal(label("fb-out"), "Call again");
});

test("no call back button for a caller without a dialable number", () => {
  const window = load();
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", {
      calls: [call("1", { caller_number: null, caller: "Anonymous" })],
    }),
  });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  assert.equal(root(card).querySelector(".fb-link-btn"), null);
});

const manageButtons = (card) =>
  [...root(card).querySelectorAll(".fb-link-btn")].map((b) => b.textContent.trim());

test("block and save-contact buttons are off unless asked for", () => {
  const window = load();
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call("1")] }) });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  assert.deepEqual(manageButtons(card), ["Call back"]);
});

const linkButton = (card, label) =>
  [...root(card).querySelectorAll(".fb-link-btn")].find((b) => b.textContent.includes(label));

test("block asks inside the row first, then blocks through the integration", async () => {
  const window = load();
  window.confirm = () => assert.fail("no browser dialog");
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call("1")] }) });
  const card = mount(window, { entity: "sensor.calls", show_manage: true }, hass);
  assert.deepEqual(manageButtons(card), ["Call back", "Add to phonebook", "Block"]);

  linkButton(card, "Block").click();
  let panel = root(card).querySelector(".fb-inline");
  assert.ok(panel.textContent.includes("Block 030123456 on the FRITZ!Box?"));
  // The risky answer is not where the focus starts.
  assert.equal(root(card).activeElement.textContent, "Cancel");
  root(card).activeElement.click();
  assert.equal(root(card).querySelector(".fb-inline"), null);
  assert.equal(hass.calls.length, 0);

  linkButton(card, "Block").click();
  panel = root(card).querySelector(".fb-inline");
  panel.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  assert.equal(root(card).querySelector(".fb-inline"), null);
  assert.equal(root(card).activeElement.textContent.trim(), "Block");

  linkButton(card, "Block").click();
  root(card).querySelector(".fb-inline-ok").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(JSON.parse(JSON.stringify(hass.calls[0])), {
    domain: "fritzbox_phone",
    service: "block_number",
    data: { number: "030123456" },
    target: { device_id: "dev1" },
  });
  assert.equal(root(card).querySelector(".fb-inline"), null);
});

test("add to phonebook sends the name typed into the row", async () => {
  const window = load();
  window.prompt = () => assert.fail("no browser dialog");
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls: [call("1", { reverse_name: "Praxis" })] }),
  });
  const card = mount(window, { entity: "sensor.calls", show_manage: true }, hass);

  linkButton(card, "phonebook").click();
  const input = root(card).querySelector(".fb-inline input");
  assert.equal(input.value, "Praxis", "the reverse lookup name is offered");
  assert.equal(root(card).activeElement, input);

  input.value = "   ";
  input.dispatchEvent(new window.Event("input"));
  root(card).querySelector(".fb-inline-ok").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(hass.calls.length, 0, "an empty name is not sent");

  input.value = " Anna ";
  input.dispatchEvent(new window.Event("input"));
  input.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(JSON.parse(JSON.stringify(hass.calls[0])), {
    domain: "fritzbox_phone",
    service: "add_contact",
    data: { number: "030123456", name: "Anna" },
    target: { device_id: "dev1" },
  });
});

test("a name being typed survives a redraw, focus and caret included", () => {
  const window = load();
  const calls = [call("1")];
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls }) });
  const card = mount(window, { entity: "sensor.calls", show_manage: true }, hass);
  root(card).querySelector(".fb-main").click();
  linkButton(card, "phonebook").click();
  const input = root(card).querySelector(".fb-inline input");
  input.value = "Ann";
  input.dispatchEvent(new window.Event("input"));
  input.setSelectionRange(2, 2);

  card.hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [...calls] }) });

  const again = root(card).querySelector(".fb-inline input");
  assert.notEqual(again, input);
  assert.equal(again.value, "Ann");
  assert.equal(root(card).activeElement, again);
  assert.equal(again.selectionStart, 2);
});

test("the focused row keeps the focus when the list is redrawn", () => {
  const window = load();
  const calls = [call("1"), call("2", { caller_number: "0309" })];
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "2", { calls }) });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  const second = root(card).querySelectorAll(".fb-main")[1];
  second.focus();
  const key = second.closest(".fb-row").dataset.key;

  card.hass = makeHass({ "sensor.calls": state("sensor.calls", "2", { calls: [...calls] }) });

  const active = root(card).activeElement;
  assert.ok(active && active.classList.contains("fb-main"));
  assert.equal(active.closest(".fb-row").dataset.key, key);
});

test("the call duration from the box is shown as minutes and hours", () => {
  const window = load();
  const calls = [
    call("1", { duration: "0:12" }),
    call("2", { duration: "1:05", caller_number: "0302" }),
    call("3", { duration: "2:00", caller_number: "0303" }),
    call("4", { duration: "0:00", caller_number: "0304" }),
    call("5", { type: "missed", duration: "0:00", caller_number: "0305" }),
  ];
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "5", { calls }) });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  const metas = [...root(card).querySelectorAll(".fb-meta")].map((m) => m.textContent);
  assert.equal(metas[0], "01.01.26 10:00·12 min·Phone");
  assert.equal(metas[1], "01.01.26 10:00·1 h 5 min·Phone");
  assert.equal(metas[2], "01.01.26 10:00·2 h·Phone");
  assert.equal(metas[3], "01.01.26 10:00·Phone", "a call of zero minutes shows no duration");
  assert.ok(!metas[4].includes("min"), metas[4]);

  root(card).querySelector(".fb-main").click();
  assert.ok(root(card).querySelector(".fb-details").textContent.includes("Duration: 12 min"));
});

test("the call duration is spelled out in German", () => {
  const window = load();
  const hass = makeHass(
    { "sensor.calls": state("sensor.calls", "1", { calls: [call("1", { duration: "1:05" })] }) },
    { language: "de", locale: { language: "de" } }
  );
  const card = mount(window, { entity: "sensor.calls" }, hass);
  assert.ok(root(card).querySelector(".fb-meta").textContent.includes("1 Std. 5 Min."));
});

test("the duration of an answering machine message is spelled out too", () => {
  const window = load();
  const message = { index: 0, date: "01.01.26 10:00", number: "0309", duration: "0:01", new: true };
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "1", { calls: [call("1", { duration: "0:12" })] }),
    "sensor.tam": state("sensor.tam", "1", { tam_index: 0, messages: [message] }),
  });
  for (const entity of ["sensor.tam", "sensor.calls"]) {
    const card = mount(window, { entity, tam_entity: "sensor.tam" }, hass);
    const meta = [...root(card).querySelectorAll(".fb-meta")].map((m) => m.textContent).join("|");
    assert.ok(meta.includes("·< 1 min"), `${entity}: ${meta}`);
    assert.ok(!meta.includes("0:01"), `${entity}: ${meta}`);
  }
});

test("an empty call list still shows the linked answering machine's messages", () => {
  const window = load();
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "0", { calls: [] }),
    "sensor.tam": state("sensor.tam", "1", { tam_index: 0, messages: [message(1)] }),
  });
  const card = mount(window, { entity: "sensor.calls", tam_entity: "sensor.tam" }, hass);
  assert.equal(root(card).querySelectorAll(".fb-row").length, 1);
  const notices = [...root(card).querySelectorAll(".fb-list > *")].map((el) => el.textContent);
  assert.ok(!notices.includes("No calls"), "no empty notice next to the message");
});

test("the new pill filters the list to the new messages", () => {
  const window = load();
  const messages = [message(1, { new: false }), message(2, { new: false }), message(3, { number: "0309" })];
  const calls = [call("1"), call("2", { caller_number: "0302" })];
  const states = (list) => ({
    "sensor.calls": state("sensor.calls", "2", { calls }),
    "sensor.tam": state("sensor.tam", "1", { tam_index: 0, messages: list }),
  });
  for (const entity of ["sensor.tam", "sensor.calls"]) {
    const card = mount(window, { entity, tam_entity: "sensor.tam", rows: 1 }, makeHass(states(messages)));
    const pill = () => root(card).querySelector(".fb-pill");
    const visible = () => [...root(card).querySelectorAll(".fb-row:not(.fb-limit-hidden)")];

    assert.match(pill().getAttribute("aria-label"), /Show new messages only/, entity);
    pill().click();
    assert.equal(pill().getAttribute("aria-pressed"), "true", entity);
    assert.match(pill().getAttribute("aria-label"), /Show everything again/, entity);
    assert.equal(root(card).querySelector(".fb-stats-box"), null, "statistics describe the unfiltered list");
    assert.equal(visible().length, 1, entity);
    assert.ok(visible()[0].dataset.key.includes("0309"), "the new one, although past the row limit");
    assert.equal(root(card).querySelector(".fb-more-btn"), null);
    assert.equal(root(card).querySelector(".fb-legend"), null);

    // Heard meanwhile: the row stays until the filter is switched off.
    card.hass = makeHass(states(messages.map((m) => ({ ...m, new: false }))));
    assert.equal(visible().length, 1, entity);
    assert.ok(pill().textContent.includes("All read"));

    pill().click();
    assert.equal(pill(), null, "nothing new: no pill");
    assert.ok(root(card).querySelector(".fb-more-btn"), "the row limit applies again");
  }
});

test("the new filter ends when its messages are gone", () => {
  const window = load();
  const states = (messages) => ({ "sensor.tam": state("sensor.tam", "1", { messages }) });
  const old = message(1, { new: false });
  const card = mount(window, { entity: "sensor.tam" }, makeHass(states([old, message(2)])));
  root(card).querySelector(".fb-pill").click();
  card.hass = makeHass(states([old]));
  assert.equal(root(card).querySelectorAll(".fb-row:not(.fb-limit-hidden)").length, 1);
  assert.equal(root(card).querySelector("button.fb-pill"), null);
});

test("the new filter ends when the answering machine entity disappears", () => {
  const window = load();
  const calls = state("sensor.calls", "1", { calls: [call("1")] });
  const tam = state("sensor.tam", "1", { tam_index: 0, messages: [message(2, { number: "0309" })] });
  const card = mount(window, { entity: "sensor.calls", tam_entity: "sensor.tam" },
    makeHass({ "sensor.calls": calls, "sensor.tam": tam }));
  root(card).querySelector("button.fb-pill").click();

  card.hass = makeHass({ "sensor.calls": calls });
  assert.equal(root(card).querySelectorAll(".fb-row:not(.fb-limit-hidden)").length, 1);
  assert.ok(root(card).querySelector(".fb-legend"));
});

test("the focus stays on the new pill across clicks and updates", () => {
  const window = load();
  const states = (isNew) => ({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1, { new: isNew })] }) });
  const card = mount(window, { entity: "sensor.tam" }, makeHass(states(true)));
  const pill = () => root(card).querySelector(".fb-pill");

  pill().focus();
  pill().click();
  assert.equal(root(card).activeElement, pill());
  card.hass = makeHass(states(false));
  assert.equal(root(card).activeElement, pill());
  pill().click(); // switched off with nothing new: the pill goes away
  assert.equal(pill(), null);
  assert.equal(root(card).activeElement, root(card).querySelector(".fb-main"));
});

test("deleting in the filtered list hands the focus to a visible row", async () => {
  const window = load();
  const messages = [message(1), message(2, { new: false }), message(3)];
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "2", { messages }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  root(card).querySelector("button.fb-pill").click();

  const remove = async () => {
    const row = root(card).querySelector(".fb-row:not(.fb-limit-hidden)");
    row.querySelector(".fb-del").click();
    const yes = row.querySelector(".fb-confirm-yes");
    yes.focus();
    yes.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  };
  await remove();
  const visible = root(card).querySelector(".fb-row:not(.fb-limit-hidden)");
  assert.equal(root(card).activeElement, visible.querySelector(".fb-main"));
  await remove();
  assert.equal(root(card).activeElement, root(card).querySelector("button.fb-pill"));
});

test("a message that is playing stays listed when the new filter is switched on", async () => {
  const window = load();
  const messages = [message(1, { new: false }), message(2)];
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));

  root(card).querySelector("button.fb-pill").click();
  assert.equal(root(card).querySelectorAll(".fb-row:not(.fb-limit-hidden)").length, 2);
});

test("older calls and messages beyond the row limit can be shown", () => {
  const window = load();
  const calls = [1, 2, 3, 4].map((i) => call(String(i), { caller_number: `030${i}` }));
  const card = mount(
    window,
    { entity: "sensor.calls", rows: 2 },
    makeHass({ "sensor.calls": state("sensor.calls", "4", { calls }) })
  );
  const visible = () => root(card).querySelectorAll(".fb-row:not(.fb-limit-hidden)").length;
  const more = () => root(card).querySelector(".fb-more-btn");
  assert.equal(visible(), 2);
  assert.equal(more().textContent, "Show 2 more");
  assert.equal(more().getAttribute("aria-expanded"), "false");

  more().click();
  assert.equal(visible(), 4);
  assert.equal(more().textContent, "Show less");
  assert.equal(root(card).activeElement, more());

  // stays open across a redraw
  card.hass = makeHass({ "sensor.calls": state("sensor.calls", "4", { calls: [...calls] }) });
  assert.equal(visible(), 4);
  more().click();
  assert.equal(visible(), 2);

  const messages = [1, 2, 3].map((i) => message(i, { number: `030${i}` }));
  const tam = mount(
    window,
    { entity: "sensor.tam", rows: 2 },
    makeHass({ "sensor.tam": state("sensor.tam", "3", { messages }) })
  );
  assert.equal(root(tam).querySelectorAll(".fb-row:not(.fb-limit-hidden)").length, 2);
  root(tam).querySelector(".fb-more-btn").click();
  assert.equal(root(tam).querySelectorAll(".fb-row:not(.fb-limit-hidden)").length, 3);
});

test("no show-more button when everything fits", () => {
  const window = load();
  const card = mount(
    window,
    { entity: "sensor.calls", rows: 5 },
    makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call("1")] }) })
  );
  assert.equal(root(card).querySelector(".fb-more-btn"), null);
});

test("a recording that cannot be loaded stops the player and says so", async () => {
  const window = load();
  const toasts = [];
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  card.addEventListener("hass-notification", (event) => toasts.push(event.detail.message));

  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  const player = FakeAudio.instances[0];
  assert.ok(root(card).querySelector(".fb-row.is-playing"));

  // the stream breaks off: the element reports an error but stays "not paused"
  player.error = { code: 2, message: "network" };
  player.dispatchEvent(new Event("error"));

  assert.equal(player.paused, true);
  assert.equal(root(card).querySelector(".fb-row.is-playing"), null);
  assert.equal(root(card).querySelector(".fb-play").getAttribute("aria-label"), "Play");
  assert.equal(toasts.length, 1);
  assert.match(toasts[0], /Could not load the message: network/);

  // the next try signs the URL again
  player.error = null;
  const signs = () => hass.calls.filter((c) => c.ws && c.ws.type === "auth/sign_path").length;
  const before = signs();
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(signs(), before + 1);
  assert.equal(player.paused, false);
});

test("a failing play() resets the row and reports once", async () => {
  const window = load();
  // The card's player fails like a browser that cannot decode the file.
  window.Audio = class extends FakeAudio {
    async play() {
      this.paused = false;
      this.dispatchEvent(new Event("play"));
      this.error = { code: 4 };
      this.dispatchEvent(new Event("error"));
      throw new Error("not supported");
    }
  };
  const toasts = [];
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  card.addEventListener("hass-notification", (event) => toasts.push(event.detail.message));
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(root(card).querySelector(".fb-row.is-playing"), null);
  assert.deepEqual(toasts, ["Could not load the message: not supported"]);
});

test("known callers cannot be added again and outgoing calls cannot be blocked", () => {
  const window = load();
  const calls = [
    call("1", { name: "Anna" }),
    call("2", { type: "outgoing", called_number: "0301111", caller_number: "075271" }),
  ];
  const card = mount(
    window,
    { entity: "sensor.calls", show_manage: true },
    makeHass({ "sensor.calls": state("sensor.calls", "2", { calls }) }),
  );
  const labels = (type) =>
    [...root(card).querySelectorAll(`.fb-row[data-type="${type}"] .fb-link-btn`)].map((b) =>
      b.textContent.trim(),
    );
  assert.deepEqual(labels("fb-in"), ["Call back", "Block"]);
  assert.deepEqual(labels("fb-out"), ["Call again", "Add to phonebook"]);
});

test("the phonebook offers to call a contact, not to call back", () => {
  const window = load();
  const contacts = [{ name: "Anna", vip: false, numbers: [{ number: "030 123456", type: "home" }] }];
  const hass = makeHass({ "sensor.book": state("sensor.book", "1", { contacts }) });
  const card = mount(window, { entity: "sensor.book" }, hass);
  assert.equal(root(card).querySelector(".fb-contact .fb-link-btn").textContent.trim(), "Call");
});

test("phonebook view searches by name and number", () => {
  const window = load();
  const contacts = [
    { name: "Anna", vip: false, numbers: [{ number: "030 123456", type: "home" }] },
    { name: "Bernd", vip: true, numbers: [{ number: "0171 999", type: "mobile" }] },
  ];
  const hass = makeHass({ "sensor.book": state("sensor.book", "2", { contacts }) });
  const card = mount(window, { entity: "sensor.book" }, hass);
  assert.equal(root(card).querySelectorAll(".fb-contact").length, 2);

  const input = root(card).querySelector(".fb-search");
  input.value = "bern";
  input.dispatchEvent(new window.Event("input"));
  assert.equal(root(card).querySelectorAll(".fb-contact").length, 1);
  assert.match(text(card), /Bernd/);

  input.value = "123456";
  input.dispatchEvent(new window.Event("input"));
  assert.match(text(card), /Anna/);

  input.value = "zzz";
  input.dispatchEvent(new window.Event("input"));
  assert.match(text(card), /No matches/);
});

test("texts follow the Home Assistant language", () => {
  const window = load();
  const states = { "sensor.calls": state("sensor.calls", "0", { calls: [] }) };
  const card = mount(window, { entity: "sensor.calls" }, makeHass(states));
  assert.match(text(card), /No calls/);
  card.hass = makeHass(states, { language: "de", locale: { language: "de" } });
  assert.match(text(card), /Keine Anrufe/);
});

test("an unavailable entity is reported, not drawn", () => {
  const window = load();
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "unavailable") });
  const card = mount(window, { entity: "sensor.calls" }, hass);
  assert.match(text(card), /unavailable/);
});

test("the call monitor timer is rebuilt after the card was re-attached", () => {
  const window = load();
  const hass = makeHass({
    "sensor.cm": state("sensor.cm", "talking", { with: "030", accepted: new Date().toISOString() }),
  });
  const card = mount(window, { entity: "sensor.cm" }, hass);
  assert.ok(card._cmInterval);
  card.remove();
  assert.equal(card._cmInterval, null);
  window.document.body.appendChild(card);
  assert.ok(card._cmInterval, "timer must run again after re-attaching");
  card.remove();
});

test("the elements are only defined once", () => {
  const window = load();
  assert.doesNotThrow(() => window.eval(SOURCE));
  assert.equal(window.customCards.filter((c) => c.type === "fritzbox-phone-card").length, 1);
});

test("a player is signed again when the message behind it changed", async () => {
  const window = load();
  const first = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, first);
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  const player = FakeAudio.instances[FakeAudio.instances.length - 1];
  player.pause();

  // The box renumbered its messages: same date and number, other index.
  const moved = makeHass({
    "sensor.tam": state("sensor.tam", "1", {
      messages: [message(1, { recording_path: "/api/fritzbox_phone/recording/e1/0/5" })],
    }),
  });
  card.hass = moved;
  root(card).querySelector(".fb-play").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  const paths = moved.calls.filter((c) => c.ws).map((c) => c.ws.path);
  assert.deepEqual(paths, ["/api/fritzbox_phone/recording/e1/0/5"]);
});

test("players and opened rows of vanished messages are dropped", async () => {
  const window = load();
  const both = [message(1), message(2, { number: "030999" })];
  const card = mount(
    window,
    { entity: "sensor.tam" },
    makeHass({ "sensor.tam": state("sensor.tam", "2", { messages: both }) }),
  );
  root(card).querySelector(".fb-row .fb-main").click();
  assert.equal(card._players.size, 2);
  assert.equal(card._ui.expanded.size, 1);

  card.hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [both[1]] }) });
  assert.equal(card._players.size, 1);
  assert.equal(card._ui.expanded.size, 0);
});

test("the daily summary is redrawn when the day rolls over", () => {
  const window = load();
  const timers = [];
  window.setTimeout = (fn, ms) => {
    timers.push({ fn, ms });
    return timers.length;
  };
  window.clearTimeout = () => {};
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call(1)] }) });
  const card = mount(window, { entity: "sensor.calls" }, hass);

  const midnight = timers.at(-1);
  assert.ok(midnight.ms > 0 && midnight.ms <= 25 * 3600 * 1000);
  const before = root(card).querySelector("style");
  midnight.fn();
  assert.notEqual(root(card).querySelector("style"), before);
});

// A call list date such as "01.01.26 10:00", shifted back by whole days.
function avmDate(daysAgo = 0) {
  const d = new Date();
  d.setDate(d.getDate() - daysAgo);
  const p = (n) => String(n).padStart(2, "0");
  return `${p(d.getDate())}.${p(d.getMonth() + 1)}.${String(d.getFullYear()).slice(-2)} 10:00`;
}

function statsCard(calls, config = {}) {
  const window = load();
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls }) });
  return mount(window, { entity: "sensor.calls", ...config }, hass);
}

test("the daily summary counts today's calls and the missed ones", () => {
  const card = statsCard([
    call(1, { date: avmDate(0) }),
    call(2, { date: avmDate(0), type: "missed" }),
    call(3, { date: avmDate(1) }),
  ]);
  period(card, "Today").click();
  assert.equal(root(card).querySelector(".fb-stats").textContent, "Today: 2 calls, 1 missed");
});

test("the daily summary uses the singular for a single call", () => {
  const card = statsCard([call(1, { date: avmDate(0) })]);
  period(card, "Today").click();
  assert.equal(root(card).querySelector(".fb-stats").textContent, "Today: 1 call, 0 missed");
});

test("the summary can be switched to 7 days and shows a bar per day", () => {
  const card = statsCard([
    call(1, { date: avmDate(0) }),
    call(2, { date: avmDate(2), type: "missed" }),
    call(3, { date: avmDate(10) }),
  ]);
  assert.equal(root(card).querySelector(".fb-bars"), null);

  const week = [...root(card).querySelectorAll(".fb-period")].find((b) => b.textContent === "7 days");
  week.click();
  assert.equal(root(card).querySelector(".fb-stats").textContent, "Last 7 days: 2 calls, 1 missed");
  assert.equal(root(card).querySelectorAll(".fb-bar").length, 7);
  assert.equal(root(card).querySelectorAll(".fb-bar-missed").length, 1);
  assert.equal(root(card).querySelector('.fb-period[aria-pressed="true"]').textContent, "7 days");

  const month = [...root(card).querySelectorAll(".fb-period")].find((b) => b.textContent === "30 days");
  month.click();
  assert.equal(root(card).querySelector(".fb-stats").textContent, "Last 30 days: 3 calls, 1 missed");
  assert.equal(root(card).querySelectorAll(".fb-bar").length, 30);
});

test("the chosen period survives a redraw", () => {
  const window = load();
  const list = [call(1, { date: avmDate(0) })];
  const card = mount(
    window,
    { entity: "sensor.calls" },
    makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: list }) })
  );
  [...root(card).querySelectorAll(".fb-period")].find((b) => b.textContent === "7 days").click();
  card.hass = makeHass({ "sensor.calls": state("sensor.calls", "2", { calls: list }) });
  assert.match(root(card).querySelector(".fb-stats").textContent, /^Last 7 days/);
});

const period = (card, label) =>
  [...root(card).querySelectorAll(".fb-period")].find((b) => b.textContent === label);
const visibleRows = (card) => [...root(card).querySelectorAll(".fb-row:not(.fb-limit-hidden)")];

test("all calls are listed until a period is chosen", () => {
  const card = statsCard([call(1, { date: avmDate(3) }), call(2, { date: avmDate(10) })]);
  assert.equal(root(card).querySelector(".fb-stats").textContent, "All: 2 calls, 0 missed");
  assert.equal(root(card).querySelectorAll(".fb-period").length, 4);
  assert.equal(visibleRows(card).length, 2);
});

test("the period switch filters the list, too", () => {
  const card = statsCard([
    call(1, { date: avmDate(0) }),
    call(2, { date: avmDate(3) }),
    call(3, { date: avmDate(10) }),
  ]);
  period(card, "Today").click();
  assert.equal(visibleRows(card).length, 1);
  period(card, "7 days").click();
  assert.equal(visibleRows(card).length, 2);
  period(card, "All").click();
  assert.equal(visibleRows(card).length, 3);
});

test("a quiet day says so and leads back to all calls", () => {
  const card = statsCard([call(1, { date: avmDate(3) })]);
  period(card, "Today").click();
  assert.equal(visibleRows(card).length, 0);
  const notice = root(card).querySelector(".fb-filter-empty");
  assert.notEqual(notice.style.display, "none");
  assert.ok(notice.textContent.includes("No calls in this period"));
  notice.querySelector("button").click();
  assert.equal(visibleRows(card).length, 1);
  assert.equal(root(card).querySelector('.fb-period[aria-pressed="true"]').textContent, "All");
});

// The call monitor
function monitorCard(value, attributes, config = {}, extra = {}) {
  const window = load();
  const hass = makeHass({ "sensor.cm": state("sensor.cm", value, attributes), ...extra });
  const card = mount(window, { entity: "sensor.cm", ...config }, hass);
  return { window, card, hass };
}
const tap = (card) => root(card).querySelector(".fb-main").click();
const buttons = (card) => [...root(card).querySelectorAll(".fb-link-btn")].map((b) => b.textContent);

test("tapping the last call of the monitor opens details and call back", () => {
  const { card } = monitorCard("idle", { type: "incoming", from: "030123456", to: "0301111" });
  const main = root(card).querySelector(".fb-main");
  assert.equal(main.getAttribute("role"), "button");
  assert.equal(main.getAttribute("aria-expanded"), "false");
  tap(card);
  assert.equal(main.getAttribute("aria-expanded"), "true");
  assert.ok(root(card).querySelector(".fb-details").textContent.includes("030123456"));
  assert.deepEqual(buttons(card), ["Call back"]);
});

test("a ringing call can be saved or blocked, not dialled", () => {
  const { card } = monitorCard("ringing", { type: "incoming", from: "030123456" }, { show_manage: true });
  tap(card);
  assert.deepEqual(buttons(card), ["Add to phonebook", "Block"]);
});

test("a monitor without a call opens the entity", () => {
  const { window, card } = monitorCard("idle", {});
  let opened = null;
  window.document.body.addEventListener("hass-more-info", (e) => (opened = e.detail.entityId));
  assert.equal(root(card).querySelector(".fb-main").hasAttribute("aria-expanded"), false);
  tap(card);
  assert.equal(opened, "sensor.cm");
});

test("an idle monitor shows the newest call of the linked call list", () => {
  const { card } = monitorCard("idle", {}, { calls_entity: "sensor.calls" }, {
    "sensor.calls": state("sensor.calls", "1", { calls: [call("1", { name: "Anna" })] }),
  });
  assert.ok(text(card).includes("Last call: Anna"));
  tap(card);
  assert.deepEqual(buttons(card), ["Call back"]);
});

test("a withheld caller never turns the own number into the other party", () => {
  const { card } = monitorCard("idle", { type: "incoming", from: "", to: "0301111", closed: "2026-01-01T10:00:00" },
    { show_manage: true, calls_entity: "sensor.calls" },
    { "sensor.calls": state("sensor.calls", "1", { calls: [call("1", { name: "Anna" })] }) });
  assert.ok(text(card).includes("Last call: Unknown"));
  assert.doesNotMatch(text(card), /Anna|Unknown \(0301111\)/);
  tap(card);
  assert.deepEqual(buttons(card), []);
});

test("a withheld caller cannot be saved or blocked while ringing", () => {
  const { card } = monitorCard("ringing", { type: "incoming", from: "", to: "0301111" }, { show_manage: true });
  tap(card);
  assert.deepEqual(buttons(card), []);
});

test("the headline of a missed call names the caller, not the own number", () => {
  const { card } = monitorCard("idle", { type: "incoming", from: "030123456", to: "0301111" });
  assert.equal(root(card).querySelector(".fb-cm-name").textContent, "Last call: Unknown (030123456)");
});

test("privacy mode hides the call the monitor takes from the call list", () => {
  const { card } = monitorCard("idle", {}, { calls_entity: "sensor.calls" }, {
    "sensor.calls": state("sensor.calls", "1", { calls: privateCalls(), privacy_mode: true }),
  });
  assert.doesNotMatch(text(card), /Anna|03055512345/);
  assert.equal(root(card).querySelector(".fb-link-btn"), null);
  tap(card);
  assert.match(text(card), /Anna Schmidt/);
  assert.ok(root(card).querySelector(".fb-link-btn"));
});

test("a busy monitor does not report the unused call list as lost", () => {
  const window = load();
  const list = state("sensor.calls", "1", { calls: [call("1")] });
  const card = mount(window, { entity: "sensor.cm", calls_entity: "sensor.calls" },
    makeHass({ "sensor.cm": state("sensor.cm", "idle"), "sensor.calls": list }));
  card.hass = makeHass({
    "sensor.cm": state("sensor.cm", "ringing", { type: "incoming", from: "030123456" }),
    "sensor.calls": state("sensor.calls", "unavailable"),
  });
  assert.doesNotMatch(text(card), /Connection to the FRITZ!Box lost/);
});

test("the empty text does not deny calls the legend has filtered out", () => {
  const card = statsCard([call(1, { date: avmDate(0) }), call(2, { date: avmDate(3), type: "missed" })]);
  period(card, "Today").click();
  root(card).querySelector(".fb-legend-item.fb-in").click();
  const notice = root(card).querySelector(".fb-filter-empty");
  assert.ok(notice.textContent.includes("No calls match this selection"));
  assert.ok(notice.querySelector("button"));
});

test("the focus stays on the monitor when a new call arrives", () => {
  const { card } = monitorCard("idle", { type: "incoming", from: "030123456", to: "0301111" });
  root(card).querySelector(".fb-main").focus();
  card.hass = makeHass({ "sensor.cm": state("sensor.cm", "ringing", { type: "incoming", from: "040999" }) });
  assert.ok(root(card).activeElement?.classList.contains("fb-main"));
});

test("the editor offers the monitor its options", () => {
  const window = load();
  const editor = window.document.createElement("fritzbox-phone-card-editor");
  window.document.body.appendChild(editor);
  editor.setConfig({ entity: "sensor.call_monitor" });
  editor.hass = pickerHass();
  const fields = Object.fromEntries(editor._schema().map((item) => [item.name, item.selector]));
  for (const name of ["calls_entity", "show_dial", "show_manage", "tap_action"]) assert.ok(name in fields, name);
  assert.deepEqual([...fields.calls_entity.entity.include_entities], ["sensor.call_list"]);
});

test("no summary without recent calls or when switched off", () => {
  assert.equal(statsCard([call(1, { date: "01.01.20 10:00" })]).shadowRoot.querySelector(".fb-stats"), null);
  const off = statsCard([call(1, { date: avmDate(0) })], { show_stats: false });
  assert.equal(root(off).querySelector(".fb-stats"), null);
});

// A Home Assistant with the integration's sensors next to unrelated ones.
function pickerHass() {
  const own = { platform: "fritzbox_phone" };
  return makeHass(
    {
      "sensor.backup_manager_state": state("sensor.backup_manager_state", "idle"),
      "sensor.calls_today": state("sensor.calls_today", "4", { incoming: 2 }),
      "sensor.talk_time_today": state("sensor.talk_time_today", "12"),
      "sensor.call_list": state("sensor.call_list", "1", { calls: [call(1)] }),
      "sensor.answering_machine": state("sensor.answering_machine", "1", { messages: [message(0)] }),
      "sensor.phonebook": state("sensor.phonebook", "1", { contacts: [] }),
      "sensor.call_monitor": state("sensor.call_monitor", "idle"),
    },
    {
      entities: {
        "sensor.backup_manager_state": { platform: "backup" },
        "sensor.calls_today": own,
        "sensor.talk_time_today": own,
        "sensor.call_list": own,
        "sensor.answering_machine": own,
        "sensor.phonebook": own,
        "sensor.call_monitor": own,
      },
    }
  );
}

test("a new card does not preselect an unrelated sensor that happens to be idle", () => {
  const window = load();
  const hass = pickerHass();
  delete hass.states["sensor.call_list"];
  delete hass.states["sensor.answering_machine"];
  delete hass.states["sensor.phonebook"];
  delete hass.states["sensor.call_monitor"];
  assert.equal(window.customElements.get("fritzbox-phone-card").getStubConfig(hass).entity, "");
});

test("a new card preselects an entity of the integration", () => {
  const window = load();
  const { entity } = window.customElements.get("fritzbox-phone-card").getStubConfig(pickerHass());
  assert.notEqual(entity, "sensor.backup_manager_state");
  assert.notEqual(entity, "sensor.calls_today");
  assert.ok(entity.startsWith("sensor."));
});

function editorSchema(window, config = { entity: "sensor.call_list" }) {
  const editor = window.document.createElement("fritzbox-phone-card-editor");
  window.document.body.appendChild(editor);
  editor.setConfig(config);
  editor.hass = pickerHass();
  return Object.fromEntries(editor._schema().map((field) => [field.name, field.selector]));
}

test("the editor offers only entities the card can show", () => {
  const { entity } = editorSchema(load());
  assert.deepEqual([...entity.entity.include_entities].sort(), [
    "sensor.answering_machine",
    "sensor.call_list",
    "sensor.call_monitor",
    "sensor.phonebook",
  ]);
});

test("the answering machine picker lists only entities with messages", () => {
  const schema = editorSchema(load());
  assert.deepEqual([...schema.tam_entity.entity.include_entities], ["sensor.answering_machine"]);
});

test("call back rings the phone chosen in the card, only that one", async () => {
  const window = load();
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call("1")] }) });
  const card = mount(window, { entity: "sensor.calls", dial_phone: "DECT Kueche" }, hass);
  root(card).querySelector(".fb-link-btn").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(JSON.parse(JSON.stringify(hass.calls[0].data)), {
    number: "030123456",
    phone: "DECT Kueche",
  });
});

test("the editor offers the phones of the box for call backs", () => {
  const window = load();
  const editor = window.document.createElement("fritzbox-phone-card-editor");
  window.document.body.appendChild(editor);
  editor.setConfig({ entity: "sensor.call_list" });
  const hass = pickerHass();
  hass.states["sensor.phones"] = state("sensor.phones", "2", { dial_phones: ["Fon 1", "DECT Kueche"] });
  editor.hass = hass;
  const field = editor._schema().find((item) => item.name === "dial_phone");
  assert.deepEqual(
    [...field.selector.select.options].map((option) => option.value),
    ["", "Fon 1", "DECT Kueche"],
  );
});

test("the call monitor names the phone of a call", () => {
  const window = load();
  const hass = makeHass({
    "sensor.call_monitor": state("sensor.call_monitor", "talking", {
      with: "030123456",
      phone: "Mobilteil 2",
    }),
  });
  const card = mount(window, { entity: "sensor.call_monitor" }, hass);
  assert.ok(text(card).includes("Mobilteil 2"));

  card.hass = makeHass({
    "sensor.call_monitor": state("sensor.call_monitor", "idle", {
      with: "030123456",
      phone: "FON1: Telefon",
      started: "2026-01-01T10:00:00",
      closed: "2026-01-01T10:01:00",
    }),
  });
  assert.ok(text(card).includes("FON1: Telefon"));
});

test("the phonebook says 1 contact, not 1 contacts", () => {
  const window = load();
  const contacts = [{ name: "Anna", vip: false, numbers: [{ number: "030 123456" }] }];
  const book = mount(window, { entity: "sensor.book" }, makeHass({ "sensor.book": state("sensor.book", "1", { contacts }) }));
  assert.equal(root(book).querySelector(".fb-pill").textContent, "1 contact");
});

test("there is no pill while nothing is new", () => {
  const window = load();
  const card = mount(
    window,
    { entity: "sensor.tam" },
    makeHass({ "sensor.tam": state("sensor.tam", "0", { messages: [message(1, { new: false })] }) })
  );
  assert.equal(root(card).querySelector(".fb-pill"), null);
  card.hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  assert.equal(root(card).querySelector("button.fb-pill").textContent, "1 new");
});

test("the play button has one way to say its state", async () => {
  const window = load();
  const hass = makeHass({ "sensor.tam": state("sensor.tam", "1", { messages: [message(1)] }) });
  const card = mount(window, { entity: "sensor.tam" }, hass);
  const play = () => root(card).querySelector(".fb-play");
  assert.equal(play().hasAttribute("aria-pressed"), false);
  play().click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(play().getAttribute("aria-label"), "Pause");
  assert.equal(play().hasAttribute("aria-pressed"), false);
});

test("an invalid row count falls back to the default", () => {
  const window = load();
  const calls = Array.from({ length: 10 }, (_, i) => call(String(i), { caller_number: `030${i}` }));
  const visible = (config) => {
    const card = mount(window, config, makeHass({ "sensor.calls": state("sensor.calls", "10", { calls }) }));
    return root(card).querySelectorAll(".fb-row:not(.fb-limit-hidden)").length;
  };
  assert.equal(visible({ entity: "sensor.calls", rows: "abc" }), 8);
  assert.equal(visible({ entity: "sensor.calls", rows: 0 }), 8);
  assert.equal(visible({ entity: "sensor.calls", rows: "3" }), 3);
  assert.equal(visible({ entity: "sensor.calls", rows: 500 }), 10);
});

test("hidden_types presets the legend filters when the list opens", () => {
  const window = load();
  const calls = [call("1"), call("2", { type: "outgoing" })];
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "2", { calls }) });
  const card = mount(window, { entity: "sensor.calls", hidden_types: ["outgoing"] }, hass);
  const outgoing = root(card).querySelector('.fb-row[data-type="fb-out"]');
  assert.ok(outgoing.classList.contains("fb-limit-hidden"));
  const chip = root(card).querySelector(".fb-legend-item.fb-out");
  assert.equal(chip.getAttribute("aria-pressed"), "false");
  chip.click();
  assert.ok(!root(card).querySelector('.fb-row[data-type="fb-out"]').classList.contains("fb-limit-hidden"));
});

test("hidden_types is ignored without the legend", () => {
  const window = load();
  const calls = [call("2", { type: "outgoing" })];
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls }) });
  const card = mount(
    window,
    { entity: "sensor.calls", hidden_types: ["outgoing"], show_legend: false },
    hass
  );
  assert.ok(!root(card).querySelector(".fb-row").classList.contains("fb-limit-hidden"));
});

test("mark_seen_entity presses the button once the list has been shown", () => {
  const window = load();
  const timers = [];
  window.setTimeout = (fn, ms) => (ms === 3000 ? timers.push(fn) - 1 : 0);
  const hass = makeHass({ "sensor.calls": state("sensor.calls", "1", { calls: [call("1")] }) });
  const card = mount(window, { entity: "sensor.calls", mark_seen_entity: "button.seen" }, hass);
  card.hass = hass;
  assert.equal(timers.length, 1, "one timer however often the card redraws");
  assert.equal(hass.calls.filter((c) => c.service === "press").length, 0);
  timers[0]();
  assert.deepEqual(
    hass.calls.filter((c) => c.service === "press").map((c) => [c.domain, c.data.entity_id]),
    [["button", "button.seen"]]
  );
});

test("new_calls_entity highlights the new calls for as long as the card shows the list", () => {
  const window = load();
  const calls = [call("2"), call("1")];
  const hass = makeHass({
    "sensor.calls": state("sensor.calls", "2", { calls }),
    "sensor.new": state("sensor.new", "1", { calls: [call("2")] }),
  });
  const card = mount(window, { entity: "sensor.calls", new_calls_entity: "sensor.new" }, hass);
  const fresh = () =>
    [...root(card).querySelectorAll(".fb-row.is-new")].map((row) => row.dataset.key);
  assert.equal(fresh().length, 1);
  // Marked as seen: the sensor is empty, the highlight stays.
  card.hass = makeHass({
    "sensor.calls": state("sensor.calls", "2", { calls }),
    "sensor.new": state("sensor.new", "0", { calls: [] }),
  });
  assert.equal(fresh().length, 1);
});
