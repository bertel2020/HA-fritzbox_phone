# Änderungsverlauf

Alle nennenswerten Änderungen an dieser Integration werden hier festgehalten.

## Unveröffentlicht

### Geändert

- **Start und Verbindung**
  - Ohne TLS wird die Verbindung zur FRITZ!Box deutlich schneller aufgebaut. Die Box hängt rund eine Sekunde, wenn nach einer großen Antwort dieselbe Verbindung weiter genutzt wird; danach wird jetzt neu verbunden. Gemessen an einer 7590 AX: 1 s statt 4,5 s.
  - Das Debug-Log nennt für jede Anfrage an die Box die Dauer.

### Behoben

- **Telefone**
  - Antwortet die Box beim Lesen der Telefone nicht, wird nicht mehr jeder Anschluss einzeln bis zur Zeitüberschreitung durchprobiert.

## 2.10.0 – 2026-12-30

### Neu

- **Anrufmonitor-Karte**
  - Antippen klappt Details zum Anruf auf, mit Rückruf und, mit `show_manage`, „Ins Telefonbuch“ und „Sperren“. Ohne Anruf öffnet es die Entität.
  - Neue Option `calls_entity`: Kennt der Monitor keinen letzten Anruf, zeigt er den neuesten Eintrag der Anrufliste.

### Geändert

- **Karte (Anrufliste und Anrufbeantworter)**
  - Der Zeitraum-Schalter filtert jetzt auch die Liste. Neu ist „Alle“ als Vorauswahl.
  - Die Anzeige „Alles gelesen“ erscheint nicht mehr, wenn nichts neu ist.
- **Sensoren**
  - „Anrufe heute“, „Gesprächszeit heute“ und „Spam-Anrufe heute“ rechnen bei langen Anruflisten schneller. (#21)

### Behoben

- **Anrufmonitor-Karte**
  - Nach einem verpassten Anruf nennt die Zeile „Letzter Anruf“ die Nummer des Anrufers statt der eigenen Nummer.

## 2.9.1 – 2026-12-16

### Behoben

- Telefonbuch und Rufsperre: Umlaute, ß und € kamen auch seit 2.8.1 verstümmelt auf der FRITZ!Box an. Die Box liest einen Eintrag ohne XML-Deklaration als Latin-1, egal ob er als UTF-8 oder mit Zeichenverweisen kommt. Die Einträge tragen jetzt die UTF-8-Deklaration, an einer echten Box geprüft (Telefonbuch und Rufsperre). Namen, die schon verstümmelt gespeichert sind, einmal neu eintragen. Ist der Abruf des Telefonbuchs wegen eines solchen Eintrags mit „ParseError“ gescheitert, läuft er danach wieder. (#19)

## 2.9.0 – 2026-12-16

### Neu

- Neuer Sensor „Neue Anrufe“ zählt eingehende und verpasste Anrufe seit dem letzten Markieren als gesehen (ausgehende und abgewiesene zählen nie). Zurücksetzen mit dem neuen Button „Anrufe als gesehen markieren“, dem Dienst `fritzbox_phone.mark_calls_seen` oder automatisch über die Karte (Option `mark_seen_entity`, drückt den Button, sobald die Liste angezeigt wird). Der Stand übersteht Neustarts. Ideal als Chip-Zähler. (#20)
- Neuer Sensor „Neue verpasste Anrufe“: wie „Neue Anrufe“, aber nur verpasste Anrufe (für ein Chip-Badge). Beide Sensoren teilen sich das Zurücksetzen. (#20)
- Karte (Anrufliste): Option `new_calls_entity` (Sensor „Neue Anrufe“) hebt neue Anrufe in der Liste hervor, auch nachdem die Karte sie als gesehen markiert hat. (#20)
- Karte (Anrufliste): Option `hidden_types` blendet Anruftypen (`outgoing`, `incoming`, `missed`, `answering_machine`) beim Öffnen aus; sie lassen sich über die Legende wieder einschalten (ohne Legende wirkt die Option nicht). (#20)

### Behoben

- Anrufliste und Anrufbeantworter: Trug die Box bei einem unbekannten Anrufer die Nummer selbst als Namen ein (oder stand sie so im Telefonbuch), zeigte die Karte die Nummer statt „Unbekannt“ und bot „Ins Telefonbuch“ nicht an. Ein Name, der nur die Nummer des Anrufers ist, gilt jetzt als unbekannt, auch bei älteren Einträgen im Anrufverlauf. Das gilt auch für den Live-Anrufmonitor und die häufigsten Anrufer der Statistik. Das gilt auch für ausgehende Anrufe. Ein echter Name für dieselbe Nummer hat Vorrang vor einem Eintrag, der nur die Nummer als Namen trägt, und die VIP-Markierung bleibt erhalten. Ein Kontakt mit einem Namen aus Ziffern für eine andere Nummer bleibt erhalten. (#19)

## 2.8.1 – 2026-12-14

### Behoben

- Telefonbuch und Rufsperre: Umlaute, ß und andere Sonderzeichen in Namen kamen verstümmelt auf der FRITZ!Box an, beim Anlegen oder Ändern eines Kontakts und beim Sperren einer Nummer. Auch das bloße Hinzufügen einer Nummer konnte vorhandene Umlaute zerstören, selbst bei Namen, die direkt an der Box eingegeben wurden. Bereits falsch gespeicherte Namen einmal neu eintragen. (#19)
- Steuerzeichen in Namen oder E-Mail-Adressen werden entfernt, statt einen ungültigen Eintrag an die Box zu schicken.

## 2.8.0 – 2026-12-09

### Neu

- Die Dauer steht neben `duration` (so wie die Box sie liefert, „0:12“ sind 12 Minuten) auch als lesbarer Text in `duration_text` („12 Min.“, „< 1 Min.“): in den Attributen der Anrufliste und des Anrufbeantworters sowie in den Ereignissen `fritzbox_phone_call_list_changed`, `fritzbox_phone_missed_call` und `fritzbox_phone_tam_message`. Der Text ist deutsch. `duration` bleibt unverändert. Der Blueprint für neue Nachrichten nutzt ihn.
- Karte: Der Chip „N neu“ (Anrufliste mit Anrufbeantworter und AB-Karte) ist jetzt ein Filter. Ein Klick zeigt nur die neuen Nachrichten, auch über die eingestellte Zeilenzahl hinaus, ein zweiter wieder alles. Der Chip trägt dafür einen Namen für Screenreader („2 neu – Nur neue Nachrichten anzeigen“), und die Statistik der Anrufliste ist solange ausgeblendet, weil sie alle Anrufe betrifft.

### Behoben

- Anrufbeantworter: „Neu“ und „gelesen“ waren vertauscht. Neue Nachrichten zählten nicht als ungelesen, abgehörte dagegen schon, und „Neue Nachricht“ (Ereignis, Logbuch, Blueprint) wurde bei neuen Nachrichten nicht ausgelöst. Die AVM-Dokumentation beschreibt das Feld falsch herum. (#17)
  Beim Update: Nachrichten, die du schon über die Karte abgehört hast, können einmalig wieder als neu erscheinen, weil sie auf der Box nie als gelesen markiert wurden. Einmal abspielen (oder `fritzbox_phone.mark_message_read`) erledigt das.
- Die Dauer einer AB-Nachricht steht in Karte, Logbuch und Blueprint wie bei Anrufen als „12 Min.“ statt „0:12“. Die Box rundet auf die Minute auf, „0:01“ steht deshalb als „< 1 Min.“ da (auch bei Anrufen). Für den Blueprint dazu die Vorlage neu importieren. (#18)
- Karte: War die Anrufliste leer, fehlten auch die Nachrichten des verknüpften Anrufbeantworters.

## 2.7.2 – 2026-12-05

### Behoben

- Karte: Die Gesprächsdauer der Anrufliste stand roh im Format der Box da. „0:12“ sah nach 12 Sekunden aus, waren aber 12 Minuten. Sie steht jetzt als „12 Min.“ bzw. „1 Std. 5 Min.“ da.
- Karte: Ließ sich eine Aufnahme nicht laden, blieb die Zeile auf „spielt“ stehen. Die Wiedergabe stoppt jetzt, die Karte meldet den Fehler, und der nächste Versuch holt eine neue Adresse.
- Karte: Anrufe und Nachrichten über die eingestellte Zeilenzahl hinaus waren nicht erreichbar (die Pille konnte „10 neu“ zeigen, während nur 8 Nachrichten zu sehen waren). Ein Knopf „N weitere anzeigen“ unter der Liste zeigt sie.
- Karte: „Sperren“ und „Ins Telefonbuch“ fragen jetzt direkt in der Zeile statt über Browser-Dialoge, die sich nicht dem Design anpassen und in den Companion-Apps womöglich fehlen. Die Rückfrage zum Sperren beginnt auf „Abbrechen“.
- Karte: In schmalen Karten brach die Infozeile mitten in den Angaben um und Telefonnummern wurden getrennt. Die Zeile bleibt jetzt einzeilig (ein langer Gerätename wird gekürzt), Abspielen und Löschen rücken unter den Anrufer, und im Telefonbuch zeigt „Anrufen“ nur das Symbol.
- Karte: Kam beim Bedienen per Tastatur oder beim Tippen eines Namens ein Update von Home Assistant, ging der Fokus verloren. Er bleibt jetzt auf demselben Element, im Eingabefeld samt Cursor.
- Karte: Die Rückfrage zum Löschen einer Nachricht beginnt auf „Abbrechen“, ein versehentliches zweites Enter löscht nicht mehr.
- Karte: „Klingelt“ und „Gespräch“ im Anrufmonitor sind im hellen Design besser lesbar (dieselben abgedunkelten Farben wie in der Liste).
- Karte: „1 Kontakt“ statt „1 Kontakte“, auch im Tooltip der Tagesbalken die Einzahl. „Alles gelesen“ steht nicht mehr in Warnfarbe.
- Karte: Der Abspielen-Knopf meldet Screenreadern seinen Zustand nur noch über die Beschriftung („Pause, gedrückt“ entfällt).
- Karte: Eine ungültige Zeilenzahl (`rows`, z. B. 0 oder Text) ergibt die Standard-Zeilenzahl statt einer leeren Liste. Die Editor-Option zur Zusammenfassung nennt 7 und 30 Tage.

## 2.7.1 – 2026-12-01

### Behoben

- Ein Timer von `turn_on_for` ging verloren, wenn die Box zum Ablauf nicht antwortete (z. B. beim Neustart): Die Rufumleitung oder der Anrufbeantworter blieb dauerhaft an. Der Timer bleibt jetzt gespeichert und das Ausschalten wird jede Minute neu versucht (höchstens eine Stunde lang, und nicht, wenn die Box den Eintrag nicht mehr kennt).
- Bei mehreren Boxen überschrieben sich die gespeicherten Timer gegenseitig, sodass nach einem Neustart von Home Assistant ein Timer fehlen konnte. Die Timer eines entfernten Eintrags werden jetzt gelöscht.
- Ein Anruf, der kurz nach dem Start oder einem Neuladen klingelte, konnte Home Assistant bis zu 15 Sekunden blockieren und das Klingel-Ereignis verlieren. Die eigene Vorwahl wird jetzt beim Abruf der Box geladen, nicht mehr im Anruf-Ereignis.
- Kontakte ändern oder eine Nummer zu einem Kontakt hinzufügen meldete einen Fehler, obwohl die Box die Änderung übernommen hatte (neue Eintrags-ID, alte weg), und das Telefonbuch blieb bis zu 15 Minuten veraltet. Fehlte ein Index bei den Telefonleitungen, entstanden keine Leitungs-Sensoren.
- Der Blueprint „Aktion bei klingelndem Telefon“: „Spam ignorieren“ hatte nie eine Wirkung, weil das erste Klingel-Ereignis noch kein Spam-Urteil trägt. Die Aktion wartet jetzt bis zu 5 Sekunden darauf (nur solange eine Prüfung läuft) und nutzt auch den Namen aus der Rückwärtssuche. Der Blueprint läuft dafür parallel (bis zu 10 Anrufe). Das Ereignis `fritzbox_phone_call` hat dafür die neuen Felder `call_ref` und `lookup_pending`.
- Eine Aufnahme, die die Box nach Ablauf der Sitzung als HTML ausliefert, ergab einen Serverfehler (500) statt 502. Ungültige Daten der Box in einer Aktion ergeben jetzt eine Fehlermeldung statt eines Tracebacks.
- Eine lange Aufnahme blockierte Abfragen und Aktionen für diese Box, bis sie vollständig geladen war.

### Sicherheit und Datenschutz

- Die Aufnahme-Adresse enthält nicht mehr Datum und Nummer des Anrufers, sondern nur noch einen Hash davon.
- Das Formular „Neu konfigurieren“ schickt das gespeicherte Kennwort der Box nicht mehr an den Browser. Bleibt das Feld leer, bleibt das Kennwort unverändert.
- `probe_phones` ist jetzt Administratoren vorbehalten und blendet Zugangsdaten auch in der XML-Clientliste aus (SIP-Benutzername, Client-ID).
- Die Sitzungs-ID der Box kann nicht mehr in Debug-Meldungen fehlgeschlagener Abfragen landen.
- Die Diagnose enthält die ausgeblendeten Telefone und die Vorwahlen nicht mehr.

## 2.7.0 – 2026-11-27

### Neu

- Die Schalter der Anrufbeantworter, Rufumleitungen und Weckrufe nennen jetzt, wann der Timer von `turn_on_for` sie wieder ausschaltet (Attribut `turn_off_at`, UTC), solange er läuft.

### Behoben

- Auf dem Anrufbeantworter und in der Anrufliste blieb ein Anrufer als unbekannt stehen, obwohl seine Nummer im Telefonbuch steht (die Box erkennt sie nur bei exakt gleicher Schreibweise). Fehlende Namen werden jetzt aus den Telefonbüchern ergänzt (#15).
- Die Hinweise zum Anrufmonitor zeigten `#965` statt `#96*5*`, weil die Sternchen als Markdown-Kursivschrift gerendert wurden. Die Tastencodes stehen jetzt als Code.

## 2.6.0 – 2026-11-24

### Neu

- Neue Option „Sensoren je Nummer“ (standardmäßig aus): Bei mehr als einer eigenen Nummer
  werden auch die übrigen Sensoren pro Nummer aufgeteilt, wie die Anrufliste: **Anrufmonitor**, **Klingelt**, **Anrufe heute**,
  **Verpasste Anrufe**, **Gesprächszeit heute**, **Ungelesene Nachrichten** und, mit
  PhoneBlock, **Spam-Anrufe heute** und **Erkannte Spam-Anrufe**. Jeder bekommt je Nummer
  einen zusätzlichen Sensor, benannt wie das Original plus Nummer (z. B. „Verpasste
  Anrufe 030 1111"); die bestehenden Sensoren bleiben unverändert und zeigen weiter
  alles. Die Nummern werden wie bei der Anrufliste aus der Anrufliste ermittelt.
  Ungelesene Nachrichten werden über die Nummer zugeordnet, auf der sie hinterlassen
  wurden. Nicht an einer Box mit mehreren Nummern ausprobiert.
- Neue Option „Telefone ausblenden“: ausgeblendete Telefone (z. B. FON-Anschlüsse ohne
  Telefon) fehlen in den Auswahlen für Rückrufe, bei `call_phone` und in `dial_phones`.
- Die Karte zeigt beim Anrufmonitor, an welchem Telefon ein Anruf läuft oder zuletzt
  lief (Attribut `phone`).
- Neue Aktion `probe_phones` („Telefondaten roh auslesen“): liefert die rohen Antworten
  der Box auf die Telefon-Abfragen, ohne Passwörter und SIP-Zugangsdaten. Zur
  Diagnose, wenn ein Telefon falsch angezeigt wird (Entwicklerwerkzeuge → Aktionen).
- Neue Aktion `call_phone` („Telefon anrufen“): ruft über die Wählhilfe ein Telefon der
  Box intern an (`target_phone`, z. B. „Mobilteil 1“). Zuerst klingelt das Telefon der
  Wählhilfe (oder `phone`), nach dem Abheben das Zieltelefon. Einzelne Telefone lassen
  sich über die Box nicht ohne Gegenstelle klingeln. Nicht an einer echten FRITZ!Box
  ausprobiert.
- Der Anrufmonitor nennt jetzt das Telefon eines Anrufs (Attribut `phone`): wer
  abgehoben hat oder von wo aus angerufen wird. Erkannt werden FON-Anschlüsse,
  DECT-Mobilteile und IP-Telefone; nicht an einer echten FRITZ!Box mit allen
  Telefonarten ausprobiert.
- Je DECT-Mobilteil ein Sensor „… Funkverbindung“ („Aktiv“, solange das Mobilteil eine
  Funkverbindung zur Box hat, sonst „Ruhezustand“; Attribute `name`, `model`). Die Box
  meldet nur, ob gerade eine Funkverbindung besteht: Ein ruhendes Mobilteil, vor allem
  mit DECT Eco, steht auf „Ruhezustand“, ohne unerreichbar zu sein. Der Zustand wird bei
  jeder Abfrage neu gelesen.
- Neue Auswahl „Telefon für Rückrufe“ (Konfiguration): stellt das Telefon der Wählhilfe ein,
  das als Erstes klingelt, wie unter Telefonie → Telefoniegeräte an der Box.

### Behoben

- Der Sensor „Telefone“ liest jetzt, was die Box wirklich liefert: Die Telefone der
  Wählhilfe (die Nummerierung beginnt bei 1), die IP-Telefone samt Rufnummern
  (Name, ausgehende und interne Nummer) und nur echte Mobilteile bei DECT (keine
  FRITZ!DECT-Steckdosen).
- Der Sensor „Telefone“ blieb „nicht verfügbar“, wenn die Box auch nur eine der
  Telefon-Abfragen ablehnte. Jetzt wird jede Gruppe (Wählhilfe, DECT, IP-Telefone)
  einzeln gelesen; was sich nicht lesen lässt, bleibt leer.
- Die Telefonleitungen standen auf „Getrennt“, obwohl der Anbieter sie registriert
  hatte: Manche Boxen melden den Status als Zahl (`2` = registriert) statt als Wort. Während eines Gesprächs meldet die Box
  `connected` bzw. `3`; auch das gilt als registriert, das neue Attribut `in_use`
  zeigt dann das laufende Gespräch an. Unbekannte Status stehen auf „Unbekannt“
  und werden einmal im Log gemeldet.
- Leitungen heißen jetzt „Registriert“ / „Nicht registriert“ statt „Verbunden“ / „Getrennt“; eine abgeschaltete Nummer zeigt „Unbekannt“.
- Nach einem Neustart von Home Assistant war der Sensor „Anrufmonitor“ so lange
  „nicht verfügbar“, wie die erste Abfrage der Box dauerte. Die Verbindung zum
  Anrufmonitor wird jetzt schon währenddessen aufgebaut.

### Geändert

- Schlägt das Lesen der Telefone, Rufumleitungen, Weckrufe, Telefonleitungen oder
  der Rufsperre fehl, steht dazu einmal eine Warnung mit dem Fehlertyp im Protokoll
  (bisher nur auf Debug-Ebene).
- Die Diagnosesensoren „Online-Rückwärtssuche“ und „PhoneBlock“ zeigen vor der
  ersten Abfrage „Noch keine Abfrage“ statt „Unbekannt“.

## 2.5.0 – 2026-11-24

### Neu

- Neuer Sensor „Gesperrte Nummern“: Anzahl und Liste der Rufsperre der Box
  (Attribute `numbers`, `entries`). Er erscheint nur, wenn die Box die Rufsperre
  anbietet, und wird alle 15 Minuten sowie nach `block_number` und
  `unblock_number` neu gelesen.
- Die Karte hat die Option „Telefon für Rückrufe“: Der Rückruf-Knopf lässt dann
  genau dieses Telefon klingeln (`dial` mit `phone`), statt das an der Box
  eingestellte. Die Auswahl kommt aus dem Sensor „Telefone“.
- Der Anrufbeantworter-Sensor nennt jetzt auch `mode`, `ring_seconds`,
  `phone_numbers` und `stick` (Betriebsart, nach wie vielen Sekunden er rangeht,
  für welche Rufnummern er annimmt, wo er speichert). Nur lesbar: Die Box lässt
  sich dazu über TR-064 nicht umstellen. Nicht an einer echten FRITZ!Box
  ausprobiert.
- Der Sensor „Telefone“ nennt bei den IP-Telefonen jetzt auch `internal_number` und
  `incoming_numbers`: für welche eigenen Rufnummern ein Telefon klingelt (leer =
  für alle). Nicht an einer echten FRITZ!Box ausprobiert; das Format der Liste
  wird auf beide bekannten Schreibweisen geprüft.
- Je Weckruf der Box ein Schalter „Weckruf …“ (standardmäßig deaktiviert, einzuschalten unter Einstellungen → Entitäten; Attribute `time`, `weekdays`,
  `phone_name`). Nicht an einer echten FRITZ!Box zum Schalten ausprobiert; die
  Aktionen sind in der Dienstbeschreibung einer Box vorhanden. „Nicht stören“
  bietet die Box über TR-064 nicht an.
- Hat die Box mehrere Rufnummern, gibt es je Rufnummer einen Sensor „Anrufliste …“
  mit den Anrufen genau dieser Nummer (Attribute `own_number` und `calls`).

## 2.4.0 – 2026-11-20

### Neu

- Die Aktion `dial` hat ein optionales Feld `max_ring_seconds` (1–300): Hebt niemand
  in dieser Zeit ab, wird der Verbindungsaufbau automatisch abgebrochen, wie bei
  `fritz.dial`.
- Die Schalter der Rufumleitungen nennen jetzt auch `outgoing` (welche Anrufe
  umgeleitet werden) und `phonebook_id` als Attribute.
- Je Rufnummer der Box ein Sensor „Leitung …“, der anzeigt, ob der Anbieter sie
  angemeldet hat (Attribut `status`). So fällt ein Ausfall des Telefonanschlusses
  auf. Nicht an einer echten FRITZ!Box ausprobiert.
- Neuer Sensor „Telefone“ (Diagnose): Die Attribute nennen die Telefone der Box
  (`dial_phones`, `dect`, `ip`) und das aktuell für die Wählhilfe gewählte
  (`dial_phone`). Die Aktion `dial` hat dazu das optionale Feld `phone`: Es lässt
  für diesen einen Anruf das genannte Telefon klingeln; die Einstellung der Box
  wird danach zurückgesetzt. Nicht an einer echten FRITZ!Box ausprobiert.
- Neue Aktion `turn_on_for` für die Schalter der Anrufbeantworter und Rufumleitungen:
  schaltet für 1 bis 1440 Minuten ein und danach wieder aus. Der Timer wird
  gespeichert und übersteht einen Neustart von Home Assistant; von Hand
  Ausschalten bricht ihn ab.
- Neuer Blueprint `scheduled_forwarding.yaml`: schaltet eine Rufumleitung zu einer
  Uhrzeit ein und zu einer anderen aus, an wählbaren Wochentagen.
- Englische Anleitung (`docs/USER-GUIDE.en.md`), Umstiegshinweis von den
  Core-Integrationen `fritz` und `fritzbox_callmonitor` in den Readmes.

## 2.3.3 – 2026-11-17

### Neu

- Neue Aktionen `update_contact` (Name, Nummern, E-Mail-Adressen und VIP-Markierung
  eines Kontakts ändern) und `delete_contact`. `add_contact` nimmt jetzt mehrere
  Nummern (`numbers`, je mit Art, auch `fax_work`), E-Mail-Adressen (`emails`) und
  die VIP-Markierung (`vip`). Die Kontakte (Attribut und Websocket-Befehl
  `contacts`) nennen jetzt auch ihre E-Mail-Adressen. Alle vier Aktionen sind an
  einer echten FRITZ!Box ausprobiert. Die Box vergibt beim Ändern eines Kontakts
  mitunter eine neue `uniqueid`; wer eine Kennung fest hinterlegt hat, liest sie
  nach einer Änderung neu aus dem Attribut `contacts`. `update_contact` und
  `delete_contact` darf nur ein Administrator aufrufen (Automationen ohne Nutzer
  sind erlaubt).

### Behoben

- E-Mail-Adressen eines Kontakts werden dort gelesen und geschrieben, wo AVM sie ablegt (`telephony/services`); beim Ändern bleiben Kurzwahl, Vanity, Türsprechanlage und andere Nummernarten (zum Beispiel intern) erhalten.
- Antwortet die Box beim Zurückschreiben mit einer anderen Kennung, wird erst geprüft, ob der alte Eintrag noch da ist: Ist er weg, hat die Box ihn ersetzt; ist er noch da, wird er gelöscht (schlägt das fehl, wird der neue entfernt).
- `add_number_to_contact` lehnte einen Kontakt ab, den die Box zwar hat, der aber
  noch nicht im zuletzt abgerufenen Telefonbuch stand („steht nicht in diesem
  Telefonbuch“). Die Box wird jetzt selbst nach dem Eintrag gefragt.

## 2.3.2 – 2026-11-14

### Behoben

- Der Spam-Gesamtzähler zählt alte Anrufe nicht mehr erneut, wenn die
  Online-Abfrage nach einem Neustart erst später antwortet oder kurz ausfiel.
  Alle Anrufe, die beim Start auf der Liste stehen, gelten als bekannt.
- Reauth und Reconfigure scheitern nicht mehr mit „anderes Gerät“, wenn der
  Eintrag unter dem Hostnamen angelegt wurde (Seriennummer war nicht lesbar).
- Reauth und Reconfigure laden den Eintrag nicht mehr doppelt neu; das
  vermeidet einen Fehler ab Home Assistant 2026.12.
- Die Sitzungskennung (`sid`) der Box landet nicht mehr in Fehlermeldungen und
  Protokoll; der Name der Abfrage-Aufgabe enthält keine Rufnummer mehr.
- Die Aktionen akzeptieren alle Ziele der Zielauswahl, auch Etagen und Labels.
- Ein zu langsamer Aufnahme-Download bricht nach 120 s ab, statt die
  Verbindung zur Box dauerhaft zu belegen.
- Der Anrufmonitor bemerkt den stillen Neuaufbau der Verbindung durch
  FritzMonitor; ein dabei verpasstes Auflegen lässt ein Gespräch nicht mehr
  dauerhaft als „talking“ stehen.
- Ein leerer, übergebener Zwischenspeicher wurde von den Abfrage-Clients
  stillschweigend ersetzt.

### Hinzugefügt

- Reparaturhinweis, wenn der CallMonitor der Box nach drei Versuchen in Folge
  nicht erreichbar ist (mit dem Hinweis auf `#96*5*`).
- Die Ergebnisse von PhoneBlock und Tellows bleiben über einen Neustart
  erhalten (6 Stunden, in `.storage`, ohne Fehlschläge). Spam-Schwelle oder
  Landesvorwahl geändert: die gespeicherten PhoneBlock-Bewertungen entfallen.
- Eine Aktion ohne Ziel nennt bei mehreren Boxen die zur Wahl stehenden Boxen.

## 2.3.1 – 2026-11-09

### Entfernt

- Die Aktion `download_message` ist entfernt. Sie schrieb Aufnahmen nach
  `config/www/fritzbox_tam/`, und alles unter `config/www` ist unter `/local/`
  ohne Anmeldung abrufbar. Die Karte und `play_message` spielen Aufnahmen
  weiterhin angemeldet (signierte Adressen) ab. Bereits exportierte Dateien in
  `config/www/fritzbox_tam/` bleiben liegen und sollten gelöscht werden.

## 2.3.0 – 2026-11-07

### Hinzugefügt

- Websocket-API für Panels (nur für Administratoren): `fritzbox_phone/entries`,
  `phonebooks`, `contacts`, `calls`, `tams`, `blocklist` und `stats` liefern
  Einträge, Telefonbücher, Kontakte, Anrufe (mit Blättern), Anrufbeantworter,
  Rufsperre und Statistik, ohne dass das Panel Entitäts-IDs oder Attributnamen
  kennen muss. Die Seite „Box > Telefon“ der Integration `fritzbox_network`
  nutzt sie. Die Option „Namen und Rufnummern verbergen“ wird mitgegeben.
- Optionaler Anrufverlauf („Anrufverlauf auf dem Datenträger führen“, Tage,
  0 = aus, höchstens 365): führt die Anruflisten zu einem längeren Verlauf für
  die Statistik zusammen, ohne Doppelte. Standardmäßig aus; eingeschaltet
  liegen die Anrufe (Nummern, Namen, Zeiten) in `.storage` und damit in
  Backups. Mit 0 wird der gespeicherte Verlauf gelöscht.
- Neue Attribute: der Anrufmonitor-Sensor nennt `call_list_days`,
  `call_list_max` und `call_history_days`, das Telefonbuch `phonebook_id`, der
  Schalter des Anrufbeantworters `tam_index`.

- Neue Aktion `add_number_to_contact`: fügt einem Kontakt im Telefonbuch eine
  weitere Nummer hinzu (`contact_id`, `number`, optional `number_type` und
  `phonebook_id`). Der Eintrag wird gelesen, ergänzt und mit seiner Kennung
  zurückgeschrieben, damit nichts vom Kontakt verloren geht. (Seit 2.3.3 gilt: Gibt
  die Box dem Eintrag dabei eine neue Kennung, ist das in Ordnung; ein zweiter
  Eintrag wird bereinigt.)

### Geändert

- Intern: die Umwandlung von Anrufen, Kontakten und Nachrichten steht in
  `payloads.py` und wird von den Sensoren und der Websocket-API gemeinsam
  genutzt. Die Attribute der Sensoren bleiben gleich.
- Die Integration hängt nun von `websocket_api` ab.

### Dokumentation

- Anleitung: neue Abschnitte „Anrufverlauf (optional)“ und „Websocket-API für
  Panels“; die READMEs nennen beides.

## 2.2.0 – 2026-11-05

### Geändert

- Die Diagnose-Sensoren „PhoneBlock“ und „Online-Rückwärtssuche“ sind bei neuen
  Installationen standardmäßig deaktiviert. Bestehende Installationen behalten
  sie eingeschaltet; ein Ausfall erscheint weiterhin als Reparaturhinweis.

### Dokumentation

- Anleitung: neue Abschnitte „Unterstützte Geräte“, „Datenaktualisierung“ und
  „Bekannte Einschränkungen“. Die Selbsteinschätzung zur Qualitätsskala deckt
  damit alle Gold-Regeln ab.

## 2.1.1 – 2026-11-05

### Behoben

- Karte: Der Anrufmonitor wurde in der Sections-Ansicht auf eine Zeile Höhe
  gekürzt und von der Karte darunter überdeckt, sodass ein laufender Anruf
  nicht zu sehen war. Er richtet seine Höhe jetzt nach dem Inhalt.

## 2.1.0 – 2026-11-01

### Hinzugefügt

- Karte: Mit der neuen Option `show_manage` zeigt eine aufgeklappte Zeile die
  Knöpfe „Sperren“ (mit Rückfrage) und „Ins Telefonbuch“ (fragt nach dem
  Namen, nur bei Anrufern ohne Namen). Beide nutzen die Aktionen
  `block_number` und `add_contact`. Standardmäßig aus.
- Schalter für die Rufumleitungen der FRITZ!Box: Jede dort eingerichtete
  Umleitung erscheint als Schalter („Umleitung auf …“) und lässt sich ein- und
  ausschalten, etwa für „nachts aufs Handy umleiten“ per Automation. Eine Box
  ohne Umleitungen bekommt keine Schalter. Die Klingelsperre ist über die
  Schnittstelle der Box nicht erreichbar und daher nicht enthalten.
- Aktion `add_contact`: legt einen Kontakt mit Name und Nummer im Telefonbuch
  der FRITZ!Box an (Standard: Telefonbuch 0), etwa für einen Anrufer, der in
  der Anrufliste als unbekannt erscheint. Bekannte Nummern werden abgelehnt,
  auch in anderer Schreibweise. Danach lädt die Integration die Telefonbücher
  sofort neu, statt erst nach dem Aktualisierungsintervall.
- Aktion `play_message`: spielt eine Anrufbeantworter-Aufnahme auf einem
  Mediaplayer ab, z. B. um neue Nachrichten im Wohnzimmer anzusagen. Die
  Aufnahme wird über eine signierte Adresse (zehn Minuten gültig) ausgeliefert;
  dafür muss in Home Assistant eine interne Adresse eingestellt sein.
- Drei weitere Blueprints: „Aktion bei klingelndem Telefon“ (einmal je Anruf,
  mit optionalem Pausieren von Mediaplayern), „Aktion bei Anruf eines
  VIP-Kontakts“ und „Aktion bei neuer Nachricht auf dem Anrufbeantworter“.
- Sensoren „Spam-Anrufe heute“ und „Erkannte Spam-Anrufe“ (nur bei eingeschaltetem
  PhoneBlock). Der zweite ist ein fortlaufender Zähler für die Langzeitstatistik
  und bleibt über Neustarts erhalten: Er zählt, wie viele Anrufe neu als Spam
  auftauchen, auch wenn sie längst aus der Anrufliste der Box verschwunden sind.
- Aktionen `block_number` und `unblock_number`: tragen eine Rufnummer in die
  Rufsperre der FRITZ!Box ein oder entfernen sie (TR-064 `SetCallBarringEntry`
  und `DeleteCallBarringEntryUID`). Eine bereits gesperrte Nummer wird nicht
  doppelt eingetragen, auch nicht in anderer Schreibweise. Beides erscheint im
  Logbuch. Der Eintrag ist ein Telefonbuch-Kontakt mit der Nummer; das
  Benutzerkonto der Integration braucht das Recht für Telefonie-Einstellungen.
- Karte: Die Tageszusammenfassung lässt sich zwischen „Heute“, „7 Tage“ und
  „30 Tage“ umschalten. Bei den längeren Zeiträumen zeigt sie je Tag einen
  Balken, der verpasste Anrufe farbig markiert. Gezählt wird, was die
  FRITZ!Box noch in der Anrufliste hat. Die Zeile erscheint jetzt auch an einem
  ruhigen Tag („Heute: keine Anrufe“), sobald es Anrufe der letzten 30 Tage gibt.
- Statussensoren für PhoneBlock und die Online-Rückwärtssuche (Kategorie
  Diagnose, nur bei eingeschaltetem Dienst). Bisher blieb ein Ausfall oder ein
  falsches PhoneBlock-Kennwort unsichtbar und sah aus wie „kein Spam gefunden“.
  Nach drei fehlgeschlagenen Abfragen in Folge steht der Sensor auf `error`, und
  das Protokoll enthält einmal pro Ausfall eine Warnung (mit Hinweis bei
  abgelehnten Zugangsdaten). Die Diagnosedaten enthalten zusätzlich den Status
  der Dienste, den letzten Fehler der Box-Abfrage und die Fehlversuche des
  Anrufmonitors – ohne Rufnummern.
- Reparatur-Hinweis in Home Assistant, wenn PhoneBlock die Anmeldung mehrfach
  in Folge ablehnt (HTTP 401/403). Er verschwindet, sobald eine Abfrage wieder
  gelingt oder die Integration entladen wird. Ein bloßer Ausfall des Dienstes
  löst ihn nicht aus.
- Option „Namen und Rufnummern in der Dashboard-Karte verbergen“ (Standard: aus).
  Die Karte zeigt dann Punkte, bis eine Zeile angetippt wird; danach sind Name und
  Nummer 15 Sekunden lesbar. Gilt für Anrufliste, Anrufbeantworter und
  Telefonbuch, nicht für den Anrufmonitor. Pro Karte überschreibbar mit `privacy`
  (`auto`, `on`, `off`). Es ist nur eine Anzeigeoption: Sensor-Attribute,
  Logbuch und Automationen enthalten weiter die echten Daten.
- Karte: Ist die FRITZ!Box nicht erreichbar und die Sensoren werden
  „nicht verfügbar“, bleibt die zuletzt gesehene Liste sichtbar. Ein Hinweis
  „Verbindung zur FRITZ!Box unterbrochen – Stand …“ zeigt, wie alt sie ist.
  Ohne zuvor gesehene Liste erscheint wie bisher die Meldung zur Entität.
  Abspielen, Löschen und Zurückrufen sind in dieser Zeit gesperrt, mit Hinweis
  im Tooltip; eine offene Löschabfrage schließt sich.

### Behoben

- Karte: Die Tageszusammenfassung wechselt um Mitternacht auf den neuen Tag,
  auch wenn sich der Sensor nicht ändert. Bisher zeigte sie nach Mitternacht
  noch den Vortag, bis die nächste Zustandsänderung kam.
- Anrufbeantworter: Abspielen, Löschen und Gelesen-Markieren prüfen die
  Nachricht vor der Aktion anhand von Datum und Rufnummer (`message_key`) gegen
  die frisch geladene Liste. Nummeriert die FRITZ!Box nach einer Löschung neu,
  trifft die Aktion nicht mehr eine andere Nachricht, sondern wird abgebrochen
  oder folgt der Nachricht zu ihrem neuen Index. Ohne `message_key` verhalten
  sich die Dienste wie bisher.
- Karte: Auf schmalen Karten und bei 200 % Zoom überdeckten die Buttons der AB-Zeile
  den Text; die Zeilen umbrechen jetzt.
- Karte: Kontrast von „Zurückrufen“, Spam-Etikett, „1 neu“ und der Lösch-Abfrage
  auf mindestens 4,5:1 angehoben (heller und dunkler Modus).
- Karte: Mehrfaches Bestätigen von „Löschen" sendet nur noch eine Anfrage.
- Karte: Ein fehlgeschlagenes Gelesen-Markieren nach dem Abspielen wird gemeldet.

### Geändert

- Karte: Im Telefonbuch heißt der Knopf „Anrufen“ statt „Zurückrufen“, die
  Option `show_dial` „Anruf-Knöpfe anzeigen“.
- Karte: Die Fortschrittsleiste ist ein Regler und per Tastatur bedienbar.
- Karte: Esc schließt die Löschabfrage, und nach dem Löschen springt der Fokus
  auf die nächste Zeile.
- Aufnahmen werden nur noch bis 25 MB geladen (sonst HTTP 413), höchstens zwei
  gleichzeitig.
- `download_message` schreibt eine Warnung ins Protokoll, dass die Datei unter
  `/local/fritzbox_tam/` ohne Anmeldung abrufbar ist.

## 2.0.3 – 2026-10-31

### Behoben

- Karte: Anrufbeantworter-Nachrichten, die keinem Eintrag der Anrufliste
  zugeordnet werden können, erscheinen jetzt als eigene AB-Zeile und sind damit
  abspielbar, auch wenn „1 neu" angezeigt wird.

### Geändert

- Karte: Kräftigere Statusfarben und dunklerer Legendentext für bessere
  Lesbarkeit; der Anrufmonitor belegt im Leerlauf weniger Platz.

## 2.0.2 – 2026-10-25

### Geändert

- Karte: Bei ausgehenden Anrufen heißt der Knopf „Erneut anrufen" statt
  „Zurückrufen" (englisch „Call again").

## 2.0.1 – 2026-10-25

### Behoben

- Die automatische Erkennung bot auch FRITZ!-Repeater, Powerline-Adapter und
  andere Geräte ohne Telefonteil als „FRITZ!Box Telefon" an. Solche Geräte
  werden jetzt übergangen (am Namen und an den TR-064-Diensten erkannt).

## 2.0.0 – 2026-10-25

> **Update-Hinweis:** Diese Version braucht Home Assistant 2025.10 oder neuer
> und entfernt die Attribute `recording_url`, `download_url` und `image_url`.
> Details unter „Hinweise zum Update".

### Sicherheit

- Dashboard-Karte: Anrufer-Daten (Name, Rufnummer, Gerät, Ergebnisse von
  Tellows/PhoneBlock) wurden als HTML eingefügt. Da ein SIP-Anzeigename vom
  Anrufer selbst gewählt wird, konnte ein präparierter Anruf Skript im
  Dashboard ausführen. Alles wird jetzt als Text dargestellt.
- Die Sitzungskennung der FRITZ!Box (`sid=`) steht nicht mehr in
  Entitätsattributen (`recording_url`, `download_url`, `image_url` entfallen,
  stattdessen `has_recording`, `has_image`, `recording_path`) und damit auch
  nicht mehr in Datenbank und Backups.
- Aufnahmen werden nicht mehr nach `config/www` kopiert und unter `/local`
  ohne Anmeldung ausgeliefert, sondern angemeldet von der Integration
  gestreamt (`/api/fritzbox_phone/recording/...`, Karte nutzt signierte
  Adressen). `download_message` ist veraltet und akzeptiert nur noch
  Dateinamen mit Endung `.wav`, `.mp3` oder `.ogg`.
- Falsche Zugangsdaten wurden bei der Einrichtung akzeptiert; sie führen jetzt
  zu „Anmeldung fehlgeschlagen".
- Passwörter: Das Box-Kennwort ist ein Passwortfeld, das gespeicherte
  PhoneBlock-Kennwort wird nicht mehr an den Browser zurückgeschickt.
- Tellows-Antworten werden mit `defusedxml` ausgewertet und auf 64 KB begrenzt.
- GitHub-Action `Release`: Tag-Name und Tag-Nachricht gelangen nicht mehr
  direkt in Shell-Skripte; `hacs/action` ist auf `22.5.0` festgelegt.

### Behoben

- Ein fehlgeschlagener Abruf (Timeout, Box kurz weg) galt als „Anrufliste ist
  leer": danach meldete die Integration alle Anrufe als entfernt und beim
  nächsten Erfolg alle als neu. Fehler bedeuten jetzt „Aktualisierung
  fehlgeschlagen", die letzten Daten bleiben erhalten.
- Beim Anrufmonitor erschien „klingelt" bis zu 16 s verspätet, weil
  PhoneBlock und Tellows zuerst abgefragt wurden. Der Zustand erscheint
  sofort, die Anreicherung folgt.
- Gleichzeitige Gespräche (Anklopfen) setzten sich gegenseitig zurück; jedes
  Gespräch wird jetzt über seine Verbindungs-ID verfolgt.
- Der Anrufmonitor gab nach einem fehlgeschlagenen Start oder nach
  erschöpften Wiederverbindungsversuchen dauerhaft auf; er versucht es jetzt
  mit wachsendem Abstand erneut und ist bis dahin „nicht verfügbar".
- Rufnummern aus dem eigenen Ortsnetz (ohne Vorwahl) fanden weder einen
  Telefonbuchkontakt noch PhoneBlock/Tellows-Daten; alle Nummern werden jetzt
  einheitlich auf E.164 gebracht, die Vorwahl der Box wird ergänzt.
- Karte: Das Abspielen einer Nachricht brach ab, sobald das Markieren als
  gelesen den Zustand änderte; aufgeklappte Zeilen und Filter gingen bei
  jeder Aktualisierung verloren. Der Timer des Anrufmonitors blieb nach dem
  erneuten Einhängen der Karte stehen. Fehler erscheinen als Hinweis statt als
  Dialog.
- Die Anrufbeantworter-Aktionen auf einem anderen Sensor lieferten einen
  `AttributeError`; sie antworten jetzt mit einer verständlichen Meldung.
  Fehler der Box werden als `HomeAssistantError` gemeldet.
- Leere oder fehlerhafte Zahlenfelder in den XML-Antworten der Box lösen keinen
  Fehler mehr aus.

### Hinzugefügt

- Aktionen `fritzbox_phone.dial` (Wählhilfe), `fritzbox_phone.hangup` und
  `fritzbox_phone.lookup_number` (Antwort mit Kontakt, Ort, Spam- und
  Rückwärtssuche-Ergebnis).
- Entitäten: `event.*_anruf`, `binary_sensor.*_klingelt`,
  `binary_sensor.*_ungelesene_nachrichten`, `sensor.*_anrufe_heute`,
  `sensor.*_gespraechszeit_heute`.
- Entdeckung per SSDP, Neu-Anmeldung (Reauth) und Neu-Konfiguration (Host,
  Port, TLS, Zugangsdaten) in der Oberfläche; Diagnosedaten ohne
  Zugangsdaten und Rufnummern.
- Anrufe, die auf den Anrufbeantworter gingen, werden über die gemeinsame
  Aufnahmedatei der Nachricht zugeordnet (`tam_index`, `tam_message_index`),
  die Zuordnung per Nummer/Zeit bleibt Rückfall.
- Karte: Telefonbuch-Ansicht mit Suche, „Zurückrufen"-Knöpfe, Tageszusammenfassung,
  `tap_action`, Tastaturbedienung und Beschriftungen für Screenreader,
  Deutsch/Englisch, Anpassung an die Sections-Ansicht, Editor mit nur den
  passenden Optionen; sie wird von der Integration selbst bei Home Assistant
  angemeldet (keine Dashboard-Ressource mehr nötig).
- Englische Übersetzung (`translations/en.json`; `strings.json` ist jetzt die
  englische Basis), Symbole in `icons.json`, echte Geräteinfo (Modell,
  Seriennummer, Firmware).
- Blueprints `notify_missed_call` und `spam_call_alert`.
- Tests (`pytest-homeassistant-custom-component`, Karte mit jsdom) und die
  GitHub-Action `Tests`.

### Geändert

- PhoneBlock/Tellows laufen asynchron und parallel über die gemeinsame
  HTTP-Sitzung von Home Assistant, mit Zeitbudget je Abfragezyklus (20 s, beim
  Start 5 s). Zwischenspeicher haben eine Größenobergrenze, Fehlschläge werden
  nur 5 Minuten gemerkt (bisher 6 Stunden).
- Telefonbücher werden nur noch alle 15 Minuten geladen, der Kontaktabgleich
  nutzt einen Index.
- Das Land stammt aus der Home-Assistant-Konfiguration; die Option
  „Vorwahl-Präfixe" bleibt als Überschreibung.
- Neue Telefonbücher und Anrufbeantworter erscheinen ohne Neuladen.
- Der Anrufmonitor ist ein eigenes Objekt der Integration (nicht mehr Teil
  eines Sensors); seine Entitäten sind „nicht verfügbar", solange die
  Verbindung nicht steht.
- Die Listen-Attribute (`calls`, `contacts`, `messages`) werden nicht mehr im
  Recorder gespeichert.
- Mindestversion Home Assistant 2025.10; Laufzeitdaten liegen in
  `entry.runtime_data`.
- `numbers.py` heißt `phone_numbers.py` (Namensüberschneidung mit der
  Standardbibliothek).

### Hinweise zum Update

- Automationen und Templates, die `recording_url`, `download_url` oder
  `image_url` aus den Attributen lesen, müssen angepasst werden (siehe
  „Sicherheit").
- Wer `download_message` und `/local/fritzbox_tam/...` nutzt, sollte auf die
  Karte bzw. die angemeldete Adresse umsteigen; die alten Dateien bleiben
  unverändert und sind weiterhin ohne Anmeldung abrufbar.
- Die Entity-IDs der Telefonbuch-, Anrufbeantworter- und Schalter-Entitäten
  bleiben bestehen (die eindeutigen IDs ändern sich nicht).

## 1.15.1 – 2026-10-07

### Behoben

- `requests` aus den `requirements` der `manifest.json` entfernt: Home Assistant
  liefert die Bibliothek selbst mit, Hassfest lehnt den Eintrag deshalb ab und
  der nächtliche Validierungslauf schlug fehl. Am Verhalten der Integration
  ändert sich nichts.

### Hinzugefügt

- GitHub-Action `Release`: Beim Push eines `v*`-Tags entsteht das
  GitHub-Release automatisch. Die Release-Notes stammen aus dem passenden
  Abschnitt dieser Datei, der Titel aus der Beschriftung des annotierten Tags.
  Der Workflow bricht ab, wenn Tag und `version` in `manifest.json` nicht
  zusammenpassen oder der Changelog-Abschnitt fehlt; Tags mit Suffix
  (z. B. `v1.16.0-beta1`) werden als Vorabversion veröffentlicht.

### Geändert

- Installationsabschnitt im README auf die My-Home-Assistant-Badges umgestellt:
  ein Klick öffnet das Repository in HACS bzw. startet die Einrichtung direkt
  in der eigenen Home-Assistant-Instanz.

## 1.15.0 – 2026-09-08

### Hinzugefügt

- **Klartext-Begründungen im Logbuch.** Der Aktivitätsdialog einer Entität
  zeigte bisher „Für diese Aktivität wurde kein Grund festgehalten“. Alle
  Entitäten mit nennenswerter Aktivität schreiben ihren Zustand jetzt im
  Kontext eines eigenen Ereignisses, das die neue `logbook.py` in deutschen
  Klartext übersetzt – z. B. „Eingehender Anruf von Max Mustermann
  (+49301234567)“ oder „Gespräch beendet nach 2:31“. Betroffen sind
  Anrufmonitor, Anrufliste, Verpasste Anrufe und die Anrufbeantworter-Sensoren.
- Vier neue Ereignisse, auch als Automations-Auslöser nutzbar:
  `fritzbox_phone_call`, `fritzbox_phone_call_list_changed`,
  `fritzbox_phone_missed_call` und `fritzbox_phone_tam_message`. Sie enthalten
  neben den Anrufdaten `config_entry_id` und `host`, um bei mehreren
  FRITZ!Boxen filtern zu können.
- Änderungserkennung im Koordinator: neue bzw. entfallene Anrufe und
  Anrufbeantworter-Nachrichten werden von Abfrage zu Abfrage verglichen. Der
  Abgleich der Nachrichten erfolgt über Zeitstempel und Rufnummer statt über
  den Nachrichtenindex, den die FRITZ!Box beim Löschen neu vergibt.

### Geändert

- Der Anrufmonitor schreibt seinen Zustand nicht mehr direkt aus dem
  Lesethread, sondern reicht das fertig aufgelöste Ereignis an den Event-Loop
  weiter. Die blockierende Anreicherung (PhoneBlock, Tellows) bleibt im Thread.
  Das entspricht den Thread-Safety-Regeln aktueller Home-Assistant-Versionen.

## 1.14.1

- Stand bei Veröffentlichung des Repositories; ältere Änderungen sind nicht
  dokumentiert.
