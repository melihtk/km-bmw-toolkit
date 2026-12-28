![KM MOTOREN – KM BMW Toolkit, Instrumentenlabor und Dateianalyse](docs/images/km.svg)

# KM BMW Toolkit · 2.3.0-rc7

**Developer Preview · ausschließlich Quellcode** · Python 3.10–3.13 · Qt 6.8.3 · Offline-Dateianalyse

Vergleiche lokale ECU-Dateien, prüfe Softwarelisten gegen deinen SWE-Bestand und dokumentiere Messungen für Motor oder Getriebe. Der Desktop startet offline. Ohne bestätigte Fahrzeugantwort bleiben Livewerte leer.

[Desktop einrichten](#desktop-einrichten) · [ECU-Anleitung](docs/ECU-Dateien.md) · [Diagnose und Export](KUNDENMODUS.md) · [Änderungen](CHANGELOG.md) · [Mitmachen](CONTRIBUTING.md) · [Fehler melden](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose)

> **Quellvorschau** · Kein freigegebener Windows-Installer. Keine Fahrzeugfreigabe, Stage-Kalibrierung, Codierung oder Flashfunktion.

![RC7 mit NBT EVO als Ansichtsprofil, leerer Dateiprüfung und Status Offline – nicht verbunden](docs/images/rc7-desktop.png)

*RC7 unter Linux direkt aus dem Quellcode gestartet. Die Auswahl links bestimmt die Ansicht. Eine Headunit wurde nicht erkannt.*

## ECU-Dateien lokal vergleichen

Unter **Werkzeuge → ECU-Dateien** ein autorisiertes Original und eine Vergleichsdatei wählen. **Dateien prüfen** berechnet Größe und SHA-256, zählt Unterschiede an festen Positionen und zeigt bis zu 128 Bereiche. **Hex / Suche** öffnet einen Ausschnitt von maximal 256 Bytes. Der persönliche Referenzkatalog beginnt leer.

![RC7 vergleicht die synthetischen Dateien TEST-A und TEST-B und zeigt die abweichenden Offsets](docs/images/rc7-vergleich.png)

*Bei diesen Testdateien stimmen 127 Bytes überein. An Position 0x0D weicht ein Byte ab. Zwei zusätzliche Bytes stehen am Ende der zweiten Datei.*

### Motor und Getriebe dokumentieren

ECU, Hardware und Software manuell eintragen und beide Dateien prüfen. Über **Akte anlegen** lassen sich Herkunft, Messpaare in kW und Nm sowie eine Abnahme-Referenz erfassen. Anschließend **JSON exportieren**. Ohne Export geht die Akte beim Schließen verloren.

![TCU-Akte mit synthetischen Quellen, offenem Status und leeren Messfeldern](docs/images/rc7-akte.png)

*Der Anwender gibt den Status an. Der Diagnoseimport liest lokale JSON-Berichte. Die Anwendung prüft weder eine technische Freigabe noch die Echtheit der Messungen.*

## Dateiprüfung und Diagnose

- **Dateiprüfung** mit abbrechbarer Hintergrundprüfung und Grenzen für große XML-Dateien und Verzeichnisse. [Prüfbericht und Grenzen](docs/RC4-Sicherheit.md)
- **Diagnose lesen** bietet unter Windows eine experimentelle Einzelabfrage über einen ausdrücklich ausgewählten ELM327-COM-Port. Der Adapter muss bereits passend eingerichtet sein. Erst nach einer eindeutigen Antwort werden unterstützte Werte für Kühlmitteltemperatur, Drehzahl und Geschwindigkeit ausgewertet. Nur mit Testantworten geprüft. Keine Adapter- oder Fahrzeugfreigabe.
- **Steuergeräteberichte** aus autorisierten lokalen JSON-Dateien lassen sich anhand von Adresse, Hardware und Software vergleichen. Kein automatischer BMW-Komplettscan, keine Codierung, keine Schreibfunktion. [Eingabeformat](KUNDENMODUS.md)

Das separate Browserlabor ist ein Entwicklungswerkzeug mit simulierten Beispielen. Der normale Desktop zeigt keinen Simulator.

## Instrumentenlabor starten

Im geklonten Projektordner reichen Python und ein aktueller Browser. Für die HTML-Vorschau brauchst du keine zusätzlichen Python-Pakete.

```sh
python -m kmtoolkit dashboard evo4 labor.html
```

Öffne die neu erzeugte Datei **labor.html** lokal. Bereits vorhandene Dateien werden geschützt. Für einen weiteren Export einen neuen Namen verwenden.

### E46 · Messreihen prüfen

Wähle „E46 · Offline-Labor“ und „E46-Protokoll öffnen“. Lade [E46-Simulation.csv](docs/E46-Simulation.csv). In der ersten Zeile siehst du 810 U/min, 0 km/h, 41 °C und 22 °C. Die zweite Zeile zeigt bei der Ansaugluft einen Strich. So erkennst du eine fehlende Messung. Alle Beispielwerte sind erfunden.

![E46-Labor mit dem synthetischen CSV-Beispiel und vier belegten Messkarten](docs/images/e46.jpg)

Die Wiedergabe zeigt zwei Zeilen pro Sekunde. Die angezeigte Zeit stammt aus der Datei. Der Parser liest einfache UTF-8-Dateien mit „Zeit [s]“, „Uhrzeit“ und mindestens einem bekannten Kanal mit passender Einheit. Er unterstützt Semikolon mit Dezimalkomma und Komma mit Dezimalpunkt. Die Grenzen liegen bei 2 MiB und 12 000 Datenzeilen. Unbekannte Spalten werden gezählt und übersprungen. Verwende nur eigene oder autorisierte Dateien. Das Beispiel belegt keine Kompatibilität mit einem bestimmten Auto oder einer Fremdanwendung.

### E92 · Eigene Seiten

Wähle das E92-Profil und eine der drei Seiten. Ordne bis zu sechs Karten an. Die Kompaktansicht zeigt die ersten drei belegten Plätze. „JSON exportieren“ speichert das Layout ohne Messdaten. Lade die JSON-Datei zum Wiederherstellen. „Rückgängig“ gilt für die aktuelle Sitzung. E46 und E92 verwenden getrennte Dateiformate.

![E92-Seite Aufladung mit frei gewählten Kanälen und simulierten Werten](docs/images/e92.jpg)

### Headunit-Vorschau

Unter „Standard · Headunits“ stehen vier Ansichten und 17 Entwicklungsprofile bereit. Der Parameter evo4 legt die erste Headunit fest. Über den Zeitregler lässt sich die Simulation anhalten und untersuchen. Leistung und Drehmoment sind illustrative Größen.

![Simulierter Leistungsverlauf im NBT-EVO-ID4-Profil](docs/images/demo.jpg)

## Desktop einrichten

Empfohlen ist eine eigene Python-Umgebung mit 64 Bit. Getestet wurde unter Linux mit CPython 3.12 und PySide6 Essentials 6.8.3. Für einen separaten Checkout mit Git ausführen.

```sh
git clone https://github.com/melihtk/km-bmw-toolkit.git
cd km-bmw-toolkit
```

Unter Windows in PowerShell im Projektordner ausführen.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-win64.lock
.\.venv\Scripts\python.exe -m kmtoolkit doctor
.\.venv\Scripts\python.exe -m kmtoolkit desktop
```

Unter Linux x86-64 mit glibc ab 2.28 und grafischer Sitzung gelten diese Schritte.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-linux-x64.lock
.venv/bin/python -m kmtoolkit doctor
.venv/bin/python -m kmtoolkit desktop
```

### Dateiabgleich ausprobieren

1. Wähle unter **Log / SGBMID** die [synthetische Testliste](tests/fixtures/demo.txt). Ohne SWE-Verzeichnis bleiben alle 15 Einträge offen.
2. Gib **ibad** im Suchfeld ein. Vier Einträge bleiben sichtbar. Die Herkunft verweist auf die jeweilige Eingabezeile.
3. Optional einen rechtmäßig vorhandenen SWE-Ordner auswählen. Eine abweichende Version ist kein exakter Treffer. Sichere Ergebnisse über TXT oder JSON außerhalb des Prüfverzeichnisses.

*Die folgenden beiden Archivbilder zeigen den Abgleich in RC2. In RC7 wählst du die Datei über Log / SGBMID.*

![Dateiabgleich mit fünfzehn synthetischen Kennungen und offenem Status](docs/images/inventory.jpg)

![Filter für vier IBAD-Einträge mit Herkunft der Kennung](docs/images/filter.jpg)

## Was ist geprüft?

| Bereich | Im Projekt geprüft | Am Fahrzeug |
|---|---|---|
| E46 und E92 | CSV-Beispiele, Layout, JSON und Rücknahme in Chromium | Keine Messung oder OEM-Anzeige bestätigt |
| NBT, NBT EVO, CIC, Entry, EntryNav, EntryNav2 und MGU | Lokale SVT-Testfälle, getrennte Ansichten | Zuordnung am Fahrzeug offen |
| TAL, Log, SWE und IBAD | Synthetische Dateilisten, Fehlerfälle und Export | Keine Freigabe für Programmierung |
| ID4, ID6, iDrive 7 und 8 | Menü- und Layoutprototypen, simulierte Eingaben | Kein belegter Einbauweg |
| CarPlay | Einordnung externer Dokumentation | Keine Aktivierung oder ID4-Umrüstung |
| ECU-Dateien und Akte | Synthetische Dateien, Vergleich, Katalog, Sicherung und Export | Keine Kennfelder oder ECU-Prüfsummen validiert |
| ELM327 über Windows-COM | Kontrollierte Antworten, Fehlerfälle und JSON-Export | Adapter und reale Messung offen |
| Windows-Setup | RC7 intern auf einem bestehenden Windows-11-Pro-System isoliert geprüft | Keine allgemeine Kundenfreigabe |

## Version und Updates

**Für diese Vorschau gibt es keinen freigegebenen Windows-Download.** Die Versionsnummer bezeichnet den Quellstand. „Updates prüfen“ fragt erst nach Bestätigung die GitHub-Releases von melihtk/km-bmw-toolkit ab. Dafür die Dateiauswahl leeren und andere Arbeiten beenden. Ohne freigegebenen Signaturfingerabdruck bleibt die automatische Installation gesperrt. Die Prüfung lokaler SHA-256-Werte allein bestätigt keinen Herausgeber.

![Archivbild aus RC2 vor der manuellen GitHub-Abfrage](docs/images/check.jpg)

### Prüfergebnisse für RC7

| Umgebung | Bestanden | Übersprungen |
|---|---:|---|
| Windows 11 Pro x64 · Python 3.12.10 · Qt 6.8.3 | 130 von 134 | Drei Symlink-Fälle und ein Test zur Groß- und Kleinschreibung von Dateinamen |
| Linux x86-64 · Qt ohne Bildschirm | 133 von 134 | Windows-Dateisperre |

Die Windows-Ergebnisse stammen aus der internen RC7-Prüfung. Ein signiertes Online-Update und ein unabhängiger Test auf einem frischen Kunden-PC stehen aus.

Zum Wechsel zwischen Quellständen einen separaten Ordner verwenden. Layouts und Berichte vorher außerhalb des Projekts sichern. Bei Problemen die frühere Umgebung verwenden. Eine Veröffentlichung als Windows-Installer setzt Windows-Tests, geprüfte Rechte, Herstellerzertifikat und getestete Wiederherstellung voraus.

## Tests und Beiträge

In der eingerichteten Umgebung ausführen. Für die JavaScript-Tests wird Node.js benötigt. Die optionale Browserprüfung verwendet Playwright und Chromium.

```sh
python -m kmtoolkit desktop --smoke-test
python -m unittest discover -s tests
python -m kmtoolkit dashboard evo4 test-labor.html
node tests/e46_dom.js test-labor.html
python tests/e92_browser.py
```

[CLI und ID4-Entwicklung](docs/CLI.md) · [ID4-Labor](docs/ID4.md) · [Beitragsregeln](CONTRIBUTING.md)

### Grenzen der Kalibrierungsakte

RC7 dokumentiert Dateien, Quellen und Belege. Fachliche Freigaben, reale Kalibrierungen und ECU-spezifische Prüfsummen sind offen. [Voraussetzungen und Diagnoseformat](docs/ECU-Dateien.md)

## Rechte und Support

Unabhängiges Projekt von KM MOTOREN. Keine Verbindung zu BMW oder Apple. Für ausdrücklich mit SPDX-License-Identifier GPL-3.0-only gekennzeichnete Dateien gilt die [GPL Version 3](LICENSES/GPL-3.0-only.txt). Für andere Dateien ist keine zusätzliche Lizenz eingeräumt. Abhängigkeiten haben eigene Bedingungen. Keine fremden Installer, Fahrzeugfirmware oder Hersteller-SDKs enthalten.

Bitte nutze [GitHub Issues](https://github.com/melihtk/km-bmw-toolkit/issues) für reproduzierbare Fehler. Nutze ausschließlich synthetische Daten. Keine FIN, Fahrzeuglogs, Zugangsdaten oder personenbezogenen Informationen veröffentlichen.
