![KM MOTOREN – KM BMW Toolkit, Instrumentenlabor und Dateianalyse](docs/images/km.svg)

# KM BMW Toolkit · 2.3.0-rc4

**Developer Preview · ausschließlich Quellcode** · Python 3.10–3.13 · Qt 6.8.3 · Offline-Dateianalyse

Prüfe SVT, TAL und Suchlisten gegen deinen lokalen SWE-Bestand. Der Desktop startet offline und zeigt ohne Verbindung keine Messwerte. Weder zum Start noch für den Dateiabgleich ist ein Fahrzeug erforderlich.

**Kein öffentlicher Windows-Installer.** Die interne Installation wurde auf einem bestehenden Windows-11-Pro-System getestet. Eine Freigabe für Kunden-PCs und Fahrzeuge steht aus.

[Labor starten](#instrumentenlabor-starten) · [Desktop einrichten](#desktop-einrichten) · [Änderungen](CHANGELOG.md) · [Mitmachen](CONTRIBUTING.md) · [Fehler melden](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose)

![RC4 im Kundenmodus mit sieben Profilen, leerer Dateiprüfung und Status Offline · Nicht verbunden](docs/images/rc4.png)

*Echter Start über die Windows-Verknüpfung des internen RC4-Builds. NBT EVO ist das ausgewählte Ansichtsprofil. Es wurde keine Headunit erkannt.*

## Was RC4 im Kundenmodus zeigt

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

Empfohlen ist eine eigene Python-Umgebung mit 64 Bit. Getestet wurde unter Linux mit CPython 3.12 und PySide6 Essentials 6.8.3. Unter Windows in PowerShell im Projektordner ausführen.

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

*Die folgenden beiden Archivbilder zeigen den Abgleich in RC2. In RC4 wählst du die Datei über Log / SGBMID.*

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
| Windows-Setup | Interner RC4-Build auf Windows 11 Pro, Startmenü und lokale Laufzeit geprüft | Kein Fahrzeugzugriff |

## Version und Updates

**Für diese Vorschau gibt es keinen freigegebenen Windows-Download.** Die Versionsnummer bezeichnet den Quellstand. „Updates prüfen“ fragt erst nach Bestätigung die GitHub-Releases von melihtk/km-bmw-toolkit ab. Dafür die Dateiauswahl leeren und andere Arbeiten beenden. Ohne freigegebenen Signaturfingerabdruck bleibt die automatische Installation gesperrt. Die Prüfung lokaler SHA-256-Werte allein bestätigt keinen Herausgeber.

![Archivbild aus RC2 vor der manuellen GitHub-Abfrage](docs/images/check.jpg)

Unter Linux bestanden 109 Tests des öffentlichen Quellstands. Nur die Windows-Dateisperre wurde übersprungen. Der interne Windows-Test umfasste 107 bestandene und drei dateisystembedingt übersprungene Tests. Alle 205 installierten Dateien im Inventar stimmten mit ihren Prüfsummen überein. Beim isolierten Wechsel RC3 → RC4 → RC3 blieb der JSON-Export aus synthetischen Eingaben bytegleich. Der Test verwendete lokale Pakete. Ein signiertes Online-Update und ein frisches Standardkonto ohne Entwicklerwerkzeuge sind noch zu prüfen. Öffentlicher Quellcode und interner Build unterscheiden sich bei Testdaten und privaten Referenzen.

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

**Roadmap · Stage 1 und 2** Für eine spätere reine Offline-Analyse sind herstellerspezifische Motor- und ECU-Profile mit Quellen, lokale Sicherung und Hashvergleich eigener Dateien sowie getrennt gekennzeichnete Mess- und Simulationsdiagramme vorgesehen. Diese Funktionen sind nicht implementiert. Keine Kennfelder, Schreibfunktionen oder Leistungsversprechen. Eine reale Kalibrierung würde eine spezifische Prüfung, fachliche Prüfstandvalidierung und geeignete Zulassung erfordern.

### Geplant · Getriebe und TCU

Die separate TCU-Ansicht soll zunächst BMW und später weitere Marken über dokumentierte Adapter abbilden. Vorgesehen sind eine lesende Identifikation anhand vorhandener Berichte, eine Matrix aus Getriebetyp, Hardware und Softwarestand sowie die lokale Zuordnung autorisierter Original- und Kalibrierdateien mit Prüfsumme. Vergleich und Diagramme beschränken sich auf offen dokumentierte Werte und erlaubte Logdaten. Es gibt noch keine bestätigte TCU-Kombination. Keine proprietären Dateien hochladen. Entschlüsselung, Änderungen an Schutzfunktionen und Flashen sind ausgeschlossen.

## Rechte und Support

Unabhängiges Projekt von KM MOTOREN. Keine Verbindung zu BMW oder Apple. Für ausdrücklich mit SPDX-License-Identifier GPL-3.0-only gekennzeichnete Dateien gilt die [GPL Version 3](LICENSES/GPL-3.0-only.txt). Für andere Dateien ist keine zusätzliche Lizenz eingeräumt. Abhängigkeiten haben eigene Bedingungen. Keine fremden Installer, Fahrzeugfirmware oder Hersteller-SDKs enthalten.

Bitte nutze [GitHub Issues](https://github.com/melihtk/km-bmw-toolkit/issues) für reproduzierbare Fehler. Nutze ausschließlich synthetische Daten. Keine FIN, Fahrzeuglogs, Zugangsdaten oder personenbezogenen Informationen veröffentlichen.
