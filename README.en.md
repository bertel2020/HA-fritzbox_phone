<p align="center">
  <img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_phone/main/custom_components/fritzbox_phone/brand/logo.png" alt="FRITZ!Box Telefon" width="160">
</p>

<h1 align="center">FRITZ!Box Telefon</h1>

<p align="center">
  Phonebook, call list, answering machine and live call status of your FRITZ!Box in Home Assistant.
</p>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS Custom"></a>
  <a href="https://www.home-assistant.io/"><img src="https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-18BCF2.svg?logo=home-assistant&logoColor=white" alt="Home Assistant"></a>
  <a href="https://github.com/bertel2020/HA-fritzbox_phone/releases"><img src="https://img.shields.io/github/v/release/bertel2020/HA-fritzbox_phone?sort=semver&include_prereleases" alt="Release"></a>
  <a href="https://github.com/bertel2020/HA-fritzbox_phone/actions/workflows/tests.yml"><img src="https://github.com/bertel2020/HA-fritzbox_phone/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/bertel2020/HA-fritzbox_phone/actions/workflows/hassfest.yml"><img src="https://github.com/bertel2020/HA-fritzbox_phone/actions/workflows/hassfest.yml/badge.svg" alt="Hassfest"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/bertel2020/HA-fritzbox_phone" alt="License"></a>
</p>

<p align="center">
  <a href="https://buymeacoffee.com/bertel2020"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-FFDD00?logo=buy-me-a-coffee&logoColor=black" alt="Buy Me a Coffee"></a>
  <a href="https://ko-fi.com/bertel2020"><img src="https://img.shields.io/badge/Ko--fi-support-FF5E5B?logo=ko-fi&logoColor=white" alt="Ko-fi"></a>
  <a href="https://paypal.me/RobertoMartins"><img src="https://img.shields.io/badge/PayPal-donate-00457C?logo=paypal&logoColor=white" alt="PayPal"></a>
</p>

<p align="center"><em><a href="https://github.com/bertel2020/HA-fritzbox_phone/blob/main/README.md">Deutsche Version</a></em></p>

**FRITZ!Box Telefon** (FRITZ!Box Phone) brings the telephony of your FRITZ!Box into Home Assistant: the phonebook, the call list, the messages of the answering machine and a call monitor that reports ringing, calls and dialing in real time. It also ships a dashboard card, services for dialing and hanging up, and ready-made blueprints.

The integration talks to the FRITZ!Box locally (TR-064 and the CallMonitor on port 1012). Only the optional services PhoneBlock (spam check) and Tellows (reverse lookup) open internet connections.

> The detailed user guide: [docs/USER-GUIDE.en.md](docs/USER-GUIDE.en.md) (also available in [German](docs/USER-GUIDE.de.md)). The card follows the Home Assistant language and is available in English and German.

> **Companion:** For the rest of your FRITZ!Box there is **[FRITZ!Box Cockpit](https://github.com/bertel2020/HA-fritzbox_network)**: home network devices, internet, Wi-Fi, VPN and diagnosis in a side panel. Together with FRITZ!Box Telefon it also shows the phone there, from the call list to call blocking ([more](#goes-well-with-fritzbox-cockpit)).

## Screenshots

<div align="center">
<table>
  <tr>
    <th>Call list</th>
    <th>Answering machine</th>
    <th>Phonebook</th>
  </tr>
  <tr>
    <td valign="top"><img src="screenshots-en/calls-light.png" alt="Call list" width="250"></td>
    <td valign="top"><img src="screenshots-en/messages-light.png" alt="Answering machine" width="250"></td>
    <td valign="top"><img src="screenshots-en/phonebook-light.png" alt="Phonebook" width="250"></td>
  </tr>
  <tr>
    <th colspan="3">Call monitor: ringing · in a call</th>
  </tr>
  <tr>
    <td colspan="3" align="center"><img src="screenshots-en/ringing-light.png" alt="Ringing" width="370"> <img src="screenshots-en/talking-light.png" alt="In a call" width="370"></td>
  </tr>
</table>
</div>

<details>
<summary>Dark theme</summary>
<br>

<div align="center">
<table>
  <tr>
    <th>Call list</th>
    <th>Answering machine</th>
    <th>Phonebook</th>
  </tr>
  <tr>
    <td valign="top"><img src="screenshots-en/calls-dark.png" alt="Call list (dark)" width="250"></td>
    <td valign="top"><img src="screenshots-en/messages-dark.png" alt="Answering machine (dark)" width="250"></td>
    <td valign="top"><img src="screenshots-en/phonebook-dark.png" alt="Phonebook (dark)" width="250"></td>
  </tr>
  <tr>
    <th colspan="3">Call monitor: ringing · in a call</th>
  </tr>
  <tr>
    <td colspan="3" align="center"><img src="screenshots-en/ringing-dark.png" alt="Ringing (dark)" width="370"> <img src="screenshots-en/talking-dark.png" alt="In a call (dark)" width="370"></td>
  </tr>
</table>
</div>

</details>

## Highlights

- **Call list and answering machine**: sensors and a card for all calls and voice messages, with one call list per own number if the box has several. Messages can be played, marked as read and deleted right in the card; recordings are streamed by the integration behind your Home Assistant login. The period switch of the card filters the list, too.
- **Phonebook**: all phonebooks of the box, searchable, with VIP marking. Known callers are shown by name.
- **Live call monitor**: ringing, talking, dialing and hang-up as a sensor, event entity and logbook entry. Simultaneous calls are tracked separately. Name, spam check and reverse lookup follow after the call is shown and never delay it. Tapping the card shows the details of the call, with call back.
- **Spam check**: incoming numbers are checked with PhoneBlock (only hashes of the number are sent).
- **Reverse lookup**: unknown numbers are resolved through Tellows.
- **Place and country**: the origin of a number is determined offline.
- **Dial and hang up**: the services `dial` (optionally with a chosen phone and automatic hang-up), `call_phone` (call one of the box's phones internally) and `hangup`, a selection "Phone for call backs", plus a call-back button in the card.
- **Call forwarding**: every forwarding rule of the box as a switch, e.g. for "forward to my mobile at night", also for a limited time (`turn_on_for`) or on a schedule (blueprint).
- **Lines and phones**: one sensor per telephone number showing whether the provider has it registered, one sensor per DECT handset and a sensor listing the box's phones (dialing aid, DECT, IP phones), with the own numbers each IP phone rings for. The call monitor names the phone that picked up (`phone`). One switch per alarm clock (disabled by default).
- **Editing the phone book**: the services `add_contact`, `update_contact`, `delete_contact` and `add_number_to_contact` create contacts (with several numbers, e-mail and VIP), change or delete them, or add one more number.
- **Call barring**: the services `block_number` and `unblock_number` add numbers to the box's call barring or remove them.
- **Statistics**: calls today, missed calls, talk time and (with PhoneBlock) spam calls as sensors.
- **Websocket API and call history**: commands for panels (calls, phonebooks, answering machines, call barring, statistics), admin only; optionally a call history beyond the window of the box (see the [user guide](docs/USER-GUIDE.en.md#websocket-api-for-panels)).
- **Blueprints**: notification for a missed call, a warning for spam calls, and actions on ringing, VIP callers and new answering machine messages.
- **Easy setup**: the box is found automatically on the network; new credentials or a new address without setting up again; diagnostics to share when asking for help.

## Goes well with: FRITZ!Box Cockpit

The phone is only one part of your FRITZ!Box. **[FRITZ!Box Cockpit](https://github.com/bertel2020/HA-fritzbox_network)** brings the rest into Home Assistant: every device on your home network with stable entity ids (by MAC address), presence, internet with data volume, Wi-Fi and guest Wi-Fi, VPN, port forwardings and a diagnosis, in a side panel and dashboard cards.

Both integrations work together: once FRITZ!Box Telefon is set up, the Cockpit panel also shows a phone page: call list, answering machine and an editable phone book, dialling and blocking, running calls and statistics, plus call diversions, numbers, telephones and the block list.

<div align="center">
<table>
  <tr>
    <th colspan="2">Overview</th>
  </tr>
  <tr>
    <td colspan="2" align="center"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots-en/overview-light.png" alt="FRITZ!Box Cockpit: Overview" width="790"></a></td>
  </tr>
  <tr>
    <th>Phone</th>
    <th>Call statistics</th>
  </tr>
  <tr>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="screenshots-en/cockpit-phone-light.png" alt="FRITZ!Box Cockpit: Phone" width="390"></a></td>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="screenshots-en/cockpit-stats-light.png" alt="FRITZ!Box Cockpit: Call statistics" width="390"></a></td>
  </tr>
  <tr>
    <th>Network: Layers</th>
    <th>Network: Orbit</th>
  </tr>
  <tr>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots-en/map-light.png" alt="FRITZ!Box Cockpit: Network: Layers" width="390"></a></td>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots-en/orbit-light.png" alt="FRITZ!Box Cockpit: Network: Orbit" width="390"></a></td>
  </tr>
  <tr>
    <th>Devices</th>
    <th>Box</th>
  </tr>
  <tr>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots-en/net-light.png" alt="FRITZ!Box Cockpit: Devices" width="390"></a></td>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots-en/box-light.png" alt="FRITZ!Box Cockpit: Box" width="390"></a></td>
  </tr>
</table>
</div>

[![Open FRITZ!Box Cockpit in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bertel2020&repository=HA-fritzbox_network&category=integration)

## Quick start

1. **Prepare the FRITZ!Box**: enable TR-064 (*Home Network → Network → Network Settings → “Allow access for applications”*), create a dedicated user with the “FRITZ!Box settings” permission, and for the call monitor dial `#96*5*` once on a connected phone.
2. **Install**: open the integration in HACS with the button below, download it and restart Home Assistant.

   [![Open the HACS repository in My Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bertel2020&repository=HA-fritzbox_phone&category=integration)

3. **Add the integration** (not optional): *Settings → Devices & services → Add integration → FRITZ!Box Telefon*, or use the button.

   [![Add FRITZ!Box Telefon to My Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=fritzbox_phone)

4. **Add the card**: after the restart the card is available automatically. In a dashboard choose *Add card → FRITZ!Box Telefon* and select an entity of the integration.

```yaml
type: custom:fritzbox-phone-card
entity: sensor.YOUR_CALL_LIST               # the call list entity
tam_entity: sensor.YOUR_ANSWERING_MACHINE  # optional
```

**Home Assistant 2025.10 or newer** is required. Options, entities, services, blueprints and troubleshooting are covered in the [user guide](docs/USER-GUIDE.en.md).

## Privacy in short

- Communication with the FRITZ!Box stays on your local network.
- PhoneBlock and Tellows are optional and can be switched off. Only SHA-1 hashes of the number go to PhoneBlock.
- Calls, phonebook and messages appear as entity attributes in Home Assistant; whoever has access there can see them.
- The optional call history is off by default. When switched on it keeps calls with numbers and names in `.storage` (and so in backups).
- The results of PhoneBlock and Tellows (checked numbers with their rating) are kept in `.storage` for up to 6 hours, also across a restart.

## Switching from the core integrations

This integration replaces the telephony features of **FRITZ!Box Tools** (`fritz`) and the **AVM FRITZ!Box Call Monitor** (`fritzbox_callmonitor`). Everything else in `fritz` (Wi-Fi, router sensors, device trackers, updates) stays there; if you remove `fritz`, you lose that too. To replace `fritz` completely, [FRITZ!Box Cockpit](https://github.com/bertel2020/HA-fritzbox_network) takes over that part. It tracks devices by MAC address, so entity ids stay the same.

| Core | Here |
|---|---|
| `fritz.dial` (device, `max_ring_seconds`) | `fritzbox_phone.dial` (target: entity, device, area or label; optional `max_ring_seconds`) |
| Call deflection switches (`switch.…_call_deflection_N`) | One switch per call forwarding rule with the same attributes (`type`, `number`, `to_number`, `mode`, `outgoing`, `phonebook_id`; core calls `to_number` `deflection_to_number`) |
| Call monitor sensor (`idle`, `ringing`, `dialing`, `talking`) | Call sensor with the same states and attributes (`from`, `to`, `device`, `phone`, `initiated`, `accepted`, `closed`, `duration`, `from_name`, `to_name`, `with_name`, `vip`) |
| “Prefixes” option | “Prefixes” option; numbers are also compared in one canonical form (E.164) |

The entities are new and have new IDs. Update automations, dashboards and scripts that use the old ones, and remove the core integrations only afterwards.

## Changelog

See [CHANGELOG.en.md](CHANGELOG.en.md) (the German original is [CHANGELOG.md](CHANGELOG.md)).

## Disclaimer

FRITZ!Box Telefon is a privately developed, free open-source project provided without warranty. Use is at your own risk. It is an unofficial project and not affiliated with AVM, PhoneBlock or Tellows; the trademarks mentioned belong to their owners.

## License

This project is released under the [MIT License](LICENSE).
Copyright 2026 bertel2020.
