<p align="center">
  <img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_phone/main/custom_components/fritzbox_phone/brand/logo.png" alt="FRITZ!Box Telefon" width="160">
</p>

<h1 align="center">FRITZ!Box Telefon</h1>

<p align="center"><a href="https://bertel2020.github.io/projects/fritzbox-phone.html">Projektseite</a> · <a href="https://bertel2020.github.io/">Alle Home-Assistant-Projekte</a></p>

<p align="center">
  Telefonbuch, Anrufliste, Anrufbeantworter und Echtzeit-Anrufstatus deiner FRITZ!Box in Home Assistant.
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

<p align="center"><em><a href="https://github.com/bertel2020/HA-fritzbox_phone/blob/main/README.en.md">English version</a>: FRITZ!Box phone integration for Home Assistant with phonebook, call list, answering machine, real-time call monitor, spam check and reverse lookup.</em></p>

**FRITZ!Box Telefon** bringt die Telefonie deiner FRITZ!Box in Home Assistant: das Telefonbuch, die Anrufliste, die Nachrichten des Anrufbeantworters und einen Anrufmonitor, der Klingeln, Gespräche und Wählvorgänge in Echtzeit meldet. Dazu kommen eine eigene Dashboard-Karte, Services zum Wählen und Auflegen sowie fertige Blueprints.

Die Integration arbeitet lokal mit der FRITZ!Box (TR-064 und CallMonitor, Port 1012). Nur die optionalen Dienste PhoneBlock (Spam-Erkennung) und Tellows (Rückwärtssuche) bauen Internetverbindungen auf.

> **Ergänzung:** Für den Rest deiner FRITZ!Box gibt es **[FRITZ!Box Cockpit](https://github.com/bertel2020/HA-fritzbox_network)**: Heimnetz-Geräte, Internet, WLAN, VPN und Diagnose in einem Seitenpanel. Zusammen mit FRITZ!Box Telefon zeigt es dort auch das Telefon, von der Anrufliste bis zur Rufsperre ([mehr dazu](#passt-dazu-fritzbox-cockpit)).

## Screenshots

<div align="center">
<table>
  <tr>
    <th>Anrufliste</th>
    <th>Anrufbeantworter</th>
    <th>Telefonbuch</th>
  </tr>
  <tr>
    <td valign="top"><img src="screenshots/calls-light.png" alt="Anrufliste" width="250"></td>
    <td valign="top"><img src="screenshots/messages-light.png" alt="Anrufbeantworter" width="250"></td>
    <td valign="top"><img src="screenshots/phonebook-light.png" alt="Telefonbuch" width="250"></td>
  </tr>
  <tr>
    <th colspan="3">Anrufmonitor: es klingelt · im Gespräch</th>
  </tr>
  <tr>
    <td colspan="3" align="center"><img src="screenshots/ringing-light.png" alt="Es klingelt" width="370"> <img src="screenshots/talking-light.png" alt="Im Gespräch" width="370"></td>
  </tr>
</table>
</div>

<details>
<summary>Dunkles Design</summary>
<br>

<div align="center">
<table>
  <tr>
    <th>Anrufliste</th>
    <th>Anrufbeantworter</th>
    <th>Telefonbuch</th>
  </tr>
  <tr>
    <td valign="top"><img src="screenshots/calls-dark.png" alt="Anrufliste (dunkel)" width="250"></td>
    <td valign="top"><img src="screenshots/messages-dark.png" alt="Anrufbeantworter (dunkel)" width="250"></td>
    <td valign="top"><img src="screenshots/phonebook-dark.png" alt="Telefonbuch (dunkel)" width="250"></td>
  </tr>
  <tr>
    <th colspan="3">Anrufmonitor: es klingelt · im Gespräch</th>
  </tr>
  <tr>
    <td colspan="3" align="center"><img src="screenshots/ringing-dark.png" alt="Es klingelt (dunkel)" width="370"> <img src="screenshots/talking-dark.png" alt="Im Gespräch (dunkel)" width="370"></td>
  </tr>
</table>
</div>

</details>

## Highlights

- **Anrufliste und Anrufbeantworter**: Sensoren und Karte für alle Anrufe und Sprachnachrichten, bei mehreren Rufnummern auch eine Anrufliste je Nummer. Nachrichten lassen sich direkt in der Karte abspielen, als gelesen markieren und löschen; die Aufnahmen werden angemeldet von der Integration gestreamt. Der Zeitraum-Schalter der Karte filtert auch die Liste.
- **Telefonbuch**: alle Telefonbücher der FRITZ!Box, durchsuchbar, mit VIP-Markierung. Bekannte Anrufer werden mit Namen angezeigt.
- **Anrufmonitor in Echtzeit**: Klingeln, Gespräch, Wählen und Auflegen als Sensor, Ereignis-Entität und Logbuch-Eintrag. Mehrere gleichzeitige Anrufe werden einzeln verfolgt. Name, Spam-Prüfung und Rückwärtssuche folgen nach der Anzeige und blockieren sie nicht. Antippen der Karte zeigt Details zum Anruf mit Rückruf.
- **Spam-Erkennung**: Prüfung eingehender Nummern mit PhoneBlock (nur Hashes der Nummer werden gesendet).
- **Rückwärtssuche**: unbekannte Nummern werden über Tellows aufgelöst.
- **Ort und Land**: Herkunft einer Nummer wird offline bestimmt, ohne Internetzugriff.
- **Wählen und Auflegen**: Services `dial` (auf Wunsch mit gewähltem Telefon und automatischem Auflegen), `call_phone` (ein Telefon der Box intern anrufen) und `hangup`, eine Auswahl „Telefon für Rückrufe“, Rückruf-Knopf in der Karte (auf Wunsch für ein festes Telefon).
- **Rufumleitung**: jede Umleitung der Box als Schalter, z. B. für „nachts aufs Handy“, auch für eine begrenzte Zeit (`turn_on_for`) oder nach Zeitplan (Blueprint).
- **Leitungen und Telefone**: je Rufnummer ein Sensor, ob der Anbieter sie angemeldet hat, je DECT-Mobilteil ein Sensor und ein Sensor mit den Telefonen der Box (Wählhilfe, DECT, IP-Telefone), für die IP-Telefone auch, für welche Rufnummern sie klingeln. Bei Anrufen steht im Anrufmonitor, welches Telefon abgehoben hat (`phone`). Je Weckruf ein Schalter (standardmäßig deaktiviert).
- **Telefonbuch bearbeiten**: Services `add_contact`, `update_contact`, `delete_contact` und `add_number_to_contact` legen Kontakte an (mit mehreren Nummern, E-Mail und VIP), ändern, löschen sie oder ergänzen eine Nummer.
- **Rufsperre**: Services `block_number` und `unblock_number` tragen Nummern in die Rufsperre der Box ein oder entfernen sie.
- **Statistik**: Anrufe heute, verpasste Anrufe, Gesprächszeit und (mit PhoneBlock) Spam-Anrufe als Sensoren.
- **Websocket-API und Anrufverlauf**: Befehle für Panels (Anrufe, Telefonbücher, Anrufbeantworter, Rufsperre, Statistik), nur für Administratoren; optional ein Anrufverlauf über das Fenster der Box hinaus (siehe [Anleitung](docs/USER-GUIDE.de.md#websocket-api-für-panels)).
- **Blueprints**: Benachrichtigung bei verpasstem Anruf, Warnung bei Spam-Anrufen sowie Aktionen beim Klingeln, bei VIP-Anrufern und bei neuen Nachrichten auf dem Anrufbeantworter.
- **Einfache Einrichtung**: automatische Erkennung der FRITZ!Box im Netzwerk, neue Anmeldung und neue Adresse ohne Neueinrichtung, Diagnosedaten zum Weitergeben.

## Passt dazu: FRITZ!Box Cockpit

Telefon ist nur ein Teil deiner FRITZ!Box. **[FRITZ!Box Cockpit](https://github.com/bertel2020/HA-fritzbox_network)** bringt den Rest in Home Assistant: alle Geräte im Heimnetz mit stabilen Entity-IDs (über die MAC-Adresse), Anwesenheit, Internet mit Datenvolumen, WLAN und Gast-WLAN, VPN, Portfreigaben und eine Diagnose, in einem Seitenpanel und in Dashboard-Karten.

Beide Integrationen arbeiten zusammen: Ist FRITZ!Box Telefon eingerichtet, zeigt das Cockpit-Panel auch eine Telefon-Seite: Anrufliste, Anrufbeantworter und Telefonbuch zum Bearbeiten, Wählen und Sperren, laufende Anrufe und eine Statistik, dazu Rufumleitungen, Rufnummern, Telefone und die Rufsperre.

<div align="center">
<table>
  <tr>
    <th colspan="2">Übersicht</th>
  </tr>
  <tr>
    <td colspan="2" align="center"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots/overview-light.png" alt="FRITZ!Box Cockpit: Übersicht" width="790"></a></td>
  </tr>
  <tr>
    <th>Telefon</th>
    <th>Anrufstatistik</th>
  </tr>
  <tr>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="screenshots/cockpit-phone-light.png" alt="FRITZ!Box Cockpit: Telefon" width="390"></a></td>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="screenshots/cockpit-stats-light.png" alt="FRITZ!Box Cockpit: Anrufstatistik" width="390"></a></td>
  </tr>
  <tr>
    <th>Netzwerk: Ebenen</th>
    <th>Netzwerk: Orbit</th>
  </tr>
  <tr>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots/map-light.png" alt="FRITZ!Box Cockpit: Netzwerk: Ebenen" width="390"></a></td>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots/orbit-light.png" alt="FRITZ!Box Cockpit: Netzwerk: Orbit" width="390"></a></td>
  </tr>
  <tr>
    <th>Geräte</th>
    <th>Box</th>
  </tr>
  <tr>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots/net-light.png" alt="FRITZ!Box Cockpit: Geräte" width="390"></a></td>
    <td valign="top"><a href="https://github.com/bertel2020/HA-fritzbox_network"><img src="https://raw.githubusercontent.com/bertel2020/HA-fritzbox_network/main/screenshots/box-light.png" alt="FRITZ!Box Cockpit: Box" width="390"></a></td>
  </tr>
</table>
</div>

[![FRITZ!Box Cockpit in HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bertel2020&repository=HA-fritzbox_network&category=integration)

## Schnellstart

1. **FRITZ!Box vorbereiten**: TR-064 aktivieren (*Heimnetz → Netzwerk → Netzwerkeinstellungen → „Zugriff für Anwendungen zulassen“*), einen eigenen Benutzer mit der Berechtigung „FRITZ!Box-Einstellungen“ anlegen und für den Anrufmonitor einmalig `#96*5*` an einem angeschlossenen Telefon wählen.
2. **Installieren**: Die Integration über den Button in HACS öffnen, herunterladen und Home Assistant neu starten.

   [![HACS-Repository in My Home Assistant öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bertel2020&repository=HA-fritzbox_phone&category=integration)

3. **Integration hinzufügen** (nicht optional): *Einstellungen → Geräte & Dienste → Integration hinzufügen → FRITZ!Box Telefon* oder über den Button.

   [![FRITZ!Box Telefon zu My Home Assistant hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=fritzbox_phone)

4. **Karte einbinden**: Die Karte ist nach dem Neustart automatisch verfügbar. Im Dashboard *Karte hinzufügen → FRITZ!Box Telefon* wählen und eine Entität der Integration eintragen.

```yaml
type: custom:fritzbox-phone-card
entity: sensor.DEINE_ANRUFLISTE          # Entität der Anrufliste
tam_entity: sensor.DEIN_ANRUFBEANTWORTER   # optional
```

Voraussetzung ist **Home Assistant 2025.10 oder neuer**. Alles Weitere (Optionen, Entitäten, Services, Blueprints, Fehlerbehebung) steht in der **[Anleitung](docs/USER-GUIDE.de.md)**.

## Datenschutz in Kürze

- Die Kommunikation mit der FRITZ!Box bleibt im lokalen Netz.
- PhoneBlock und Tellows sind optional und abschaltbar. An PhoneBlock gehen nur SHA-1-Hashes der Nummer.
- Anrufe, Telefonbuch und Nachrichten stehen als Entitätsattribute in Home Assistant. Wer dort Zugriff hat, sieht sie (siehe [Datenschutz und Sicherheit](docs/USER-GUIDE.de.md#datenschutz-und-sicherheit)).
- Der optionale Anrufverlauf ist standardmäßig aus. Eingeschaltet legt er Anrufe mit Nummern und Namen in `.storage` (und damit in Backups) ab.
- Die Ergebnisse von PhoneBlock und Tellows (geprüfte Rufnummern mit Bewertung) bleiben bis zu 6 Stunden auch über einen Neustart hinaus in `.storage` erhalten.

## Umstieg von den Core-Integrationen

Diese Integration ersetzt die Telefonie-Funktionen von **FRITZ!Box Tools** (`fritz`) und den **AVM FRITZ!Box Anrufmonitor** (`fritzbox_callmonitor`). Alles Übrige von `fritz` (WLAN, Router-Sensoren, Geräte-Tracker, Updates) bleibt dort; schaltest du `fritz` ab, entfällt das mit. Willst du `fritz` ganz ersetzen, übernimmt [FRITZ!Box Cockpit](https://github.com/bertel2020/HA-fritzbox_network) diesen Teil. Es verfolgt Geräte über die MAC-Adresse, sodass die Entity-IDs gleich bleiben.

| Core | Hier |
|---|---|
| `fritz.dial` (Gerät, `max_ring_seconds`) | `fritzbox_phone.dial` (Ziel: Entität, Gerät, Bereich oder Label; optional `max_ring_seconds`) |
| Rufumleitungs-Schalter (`switch.…_call_deflection_N`) | Schalter je Rufumleitung, mit denselben Attributen (`type`, `number`, `to_number`, `mode`, `outgoing`, `phonebook_id`; Core nennt `to_number` `deflection_to_number`) |
| Anrufmonitor-Sensor (`idle`, `ringing`, `dialing`, `talking`) | Anruf-Sensor mit denselben Zuständen und Attributen (`from`, `to`, `device`, `phone`, `initiated`, `accepted`, `closed`, `duration`, `from_name`, `to_name`, `with_name`, `vip`) |
| Option „Präfixe“ | Option „Präfixe“, Zahlen werden zusätzlich in einheitlicher Form (E.164) verglichen |

Die Entitäten sind neu und haben neue IDs. Passe Automationen, Dashboards und Skripte an, die die alten verwenden, und entferne die Core-Integrationen erst danach.

## Änderungsverlauf

Siehe [CHANGELOG.md](CHANGELOG.md).

## Haftungsausschluss

FRITZ!Box Telefon ist ein privat entwickeltes, kostenloses Open-Source-Projekt und wird ohne Gewähr bereitgestellt. Die Nutzung erfolgt auf eigene Gefahr. Die Integration ist ein inoffizielles Projekt und steht in keiner Verbindung zu AVM, PhoneBlock oder Tellows; die genannten Marken gehören ihren Inhabern (siehe [Markenhinweis](docs/USER-GUIDE.de.md#markenhinweis)).

## Lizenz

Dieses Projekt steht unter der [MIT-Lizenz](LICENSE).
Copyright 2026 bertel2020.
