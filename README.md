![KM MOTOREN · Fahrzeug-Toolkit · RC13](docs/images/km.svg)

# KM Fahrzeug-Toolkit · 2.3.0-rc13

**Community Developer Beta** · Quellcode / Source only · Windows x64 · CPython 3.12 · Qt 6.8.3

[Deutsch](#deutsch) · [English](#english) · [Installation](#windows) · [Bilder](#screenshots) · [Datenquellen](docs/RC13.md) · [Mitmachen](CONTRIBUTING.md) · [Fehler melden](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose)

| Marken / Makes | Modelle / Models | Generationen / Generations | ECU-Katalog / ECU entries |
|---:|---:|---:|---:|
| 142 | 2.377 | 4.642 | 16 Einträge für 4 Marken |

![RC13 im Modellverzeichnis mit Markenauswahl, Baujahr, Suche und getrenntem Verbindungsstatus](docs/images/rc13-home.png)

## Download & Prüfstand / Download & validation

- [RC13-Quellcode (ZIP, fester Stand)](https://github.com/melihtk/km-bmw-toolkit/archive/8f2c42afa00fade07a541aba3c1d2c9e556b980c.zip) · [Änderungen / Changes](CHANGELOG.md) · [GitHub Releases](https://github.com/melihtk/km-bmw-toolkit/releases)
- Der ZIP-Download enthält Quellcode, keinen Windows-Installer. / This archive contains source code, not a Windows installer.
- RC13: 41 gezielte Linux-Tests und Desktop-Start dokumentiert. Gesamtsuite, Windows-Installation, Hardwaretest und Signatur stehen aus. / 41 targeted Linux tests and desktop launch documented; full regression, Windows installation, hardware validation and signing remain pending.
- [Windows-Dateidialog: offener Community-Test #1 (RC12)](https://github.com/melihtk/km-bmw-toolkit/issues/1). Bitte die getestete Revision nennen. / Please report the tested revision.

## Deutsch

Wähle ein Fahrzeug, prüfe eigene Dateien oder werte vorhandene OBD-II-Antworten aus. Das bisherige KM BMW Toolkit läuft im selben Projekt weiter. Die BMW-Werkzeuge findest du über **iDrive-Apps** und **Werkzeuge**.

**Ein Modell im Verzeichnis belegt keine Diagnoseunterstützung.** Über **Mit ECU-Hinweis** erreichst du neun Generationseinträge mit Verweisen auf den bisherigen Katalog für Audi, BMW, Mercedes-Benz und Volkswagen. Die konkrete Teilenummer und der Softwarestand bleiben zu prüfen.

### Erster Test ohne Auto

1. Suche nach `VW Golf`, wähle **Mk6 (Type 5K)** und öffne **ECU-Hinweise**. Der Katalog nennt eine mögliche Variante. Über **Auswahl zurücksetzen** findest du alle 16 Einträge.
2. Wechsle oben in das **Modellverzeichnis**. Probiere `Tesla` oder **Fahrzeug eingeben** für eine fehlende Variante. Vergleiche unter **Vergleichen** zwei selbst erstellte Textdateien. Prüfe Größe, Hash und Byteunterschiede.
3. Öffne **OBD-Daten auswerten** und verwende die [synthetischen Testzeilen](docs/RC13.md#obd-ii). Ändere einen Wert und prüfe, ob die alte Auswertung verschwindet.
4. Zum Test der BMW-Werkzeuge wähle **iDrive-Apps → Evo ID4**. Prüfe, dass ohne Bericht keine Messwerte angezeigt werden.

### Welche Funktion passt zu meinem Fahrzeug?

| Bereich | Was du lokal prüfen kannst | Was offen bleibt |
|---|---|---|
| [Modellverzeichnis](docs/RC13.md) | Marke, Modell, Generation, Baujahr, freie Eingabe | Regionen, Varianten, Antrieb und Ausstattung sind nicht vollständig erfasst |
| [ECU-Katalog](docs/RC10.md) | Teilenummern, eigene CSV-/JSON-Einträge und Berichte | Zuordnung zum konkreten Fahrzeug |
| [Dateien](docs/ECU-Dateien.md) | SHA-256, Bytevergleich, Hexsuche, lokale Sicherung und JSON-Bericht | Keine Kennfeldänderung, interne Prüfsummenfreigabe oder Firmwareauslesung |
| [OBD-II offline](docs/RC13.md#obd-ii) | Acht Messgrößen aus einzelnen Mode-01-Antworten einer Quelle | Keine Identifikation, kein Livebetrieb, kein Herstellerprotokoll |
| [ELM327](KUNDENMODUS.md) | Bestehende separate Leseabfragen für unterstützte Dienste | Adapter und Fahrzeug müssen die Abfrage unterstützen. Hardwaretest ausstehend |
| [BMW ENET](docs/RC11.md) | Experimenteller FIN-Abgleich an bekannter Gateway-IP nach Bestätigung | Kein Netzwerkscan oder Modellnachweis |
| K+DCAN, ICOM, J2534 | Hinweise und separater EdiabasTest-Textimport | Keine direkte Diagnose über diese Adapter |
| [BMW iDrive](docs/RC12.md) | SVT, TAL, SWE, IBAD und lokale Paketprüfung | Kein Flash, keine Aktivierung und keine freigegebene HU-Installation |

Teste die Beta offline mit synthetischen Eingaben. Lass das Fahrzeug getrennt. Es gibt keine Freigabe zur Fahrzeugprogrammierung. Die Updateprüfung ist manuell. Ohne freigegebene Signierer bleibt die Installation gesperrt.

**Hilf uns, deine Baureihe zu ergänzen.** Nutze die [Modellvorlage](https://github.com/melihtk/km-bmw-toolkit/issues/new?template=modell.md) für Lücken. Nenne in der [Kompatibilitätsvorlage](https://github.com/melihtk/km-bmw-toolkit/issues/new?template=profil.md) Marke, Modell, Generation, Bauzeitraum und eine öffentlich prüfbare Quelle. Behalte FIN, Kennzeichen, Logs, Originaldateien und Kundendaten bei dir.

## English

The existing KM BMW Toolkit now opens on a multi-make vehicle index. Search 142 makes, 2,377 distinct make/model combinations and 4,642 generation records. **Fahrzeug eingeben** adds an unlisted vehicle for the current session. Select **Vergleichen** to compare two local files. **OBD-Daten auswerten** decodes eight standard Mode 01 signals from pasted, single-source responses. The interface is in German.

Model coverage is independent of diagnostic support. Only nine generation records link to the 16 existing ECU catalogue entries across four makes. For an offline test, search for `VW Golf`, select **Mk6 (Type 5K)** and open **ECU-Hinweise**. Try the [synthetic OBD fixture](docs/RC13.md#obd-ii) or compare two text files. BMW iDrive tools remain available. No vehicle, firmware access or subscription is required for these tests.

Keep vehicles disconnected during beta testing. Hardware support and Windows distribution remain unverified for RC13. No signed binaries or stable auto-update are offered. Please [report reproducible issues](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose) or [contribute a test](CONTRIBUTING.md) with public evidence and synthetic inputs only.

## Windows

Windows 10/11 x64 · CPython 3.12 x64 · PowerShell · Git. In einem frischen Ordner ausführen. Run in a fresh directory. If using GitHub’s source archive, open its extracted project directory and skip the first two commands.

```powershell
git clone https://github.com/melihtk/km-bmw-toolkit.git
cd km-bmw-toolkit
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --require-hashes -r requirements-win64.lock
& $py -m kmtoolkit doctor
& $py -m kmtoolkit desktop
```

### Tests

Die erste Testgruppe prüft gezielt die Erweiterungen in RC13. The final command runs the complete regression suite.

```powershell
& $py -m kmtoolkit desktop --smoke-test
& $py -m unittest discover -s tests -p "test_rc13.py" -v
& $py -m unittest discover -s tests -v
```

Für ergänzende Web- und C++-Tests können Node.js und ein C++-Compiler erforderlich sein. Prüfe übersprungene Tests im Protokoll. Check the test output for platform skips and optional Node.js or C++ dependencies.

### Lokaler Build / Local build

Nur für Entwickler in einer separaten Windows-Testumgebung. PyInstaller ist eine zusätzliche Build-Abhängigkeit außerhalb des Laufzeit-Locks. Review the build dependency before installing. The script runs local smoke tests and expects a fresh output directory.

```powershell
& $py -m pip install "pyinstaller>=6.11,<7"
& $py windows/build.py
```

Ausgabe unter `out/2.3.0-rc13/`. Nur lokal prüfen. Bei Sicherheitswarnungen abbrechen. Keep Windows protections enabled. Do not redistribute unsigned builds.

### Linux x64

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-linux-x64.lock
.venv/bin/python -m kmtoolkit desktop
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

## Screenshots

Echte Qt-Ansichten der RC13-Quellfassung unter Linux. Kein Fahrzeug angeschlossen.

![Golf VI im Modellverzeichnis mit Link zum ECU-Katalog](docs/images/rc13-golf.png)

*Die Baureihe führt zu möglichen Varianten. The vehicle selection never opens a connection.*

| Generationen mit ECU-Hinweis | Lokale OBD-II-Auswertung |
|---|---|
| ![Gefilterte Baureihen mit Verweisen auf den ECU-Katalog](docs/images/rc13-family.png) | ![Acht Messgrößen aus der synthetischen Testeingabe, keine Fahrzeugmessung](docs/images/rc13-obd.png) |

*Die OBD-Werte stammen aus dem Regressionstest. Synthetic input only.*

### Weitere Werkzeuge aus RC12

Die folgenden Bilder zeigen die vorherige Fassung. Der Dateivergleich nutzt synthetische Daten. Earlier RC12 screenshots show the existing BMW and file tools.

![Katalogsuche nach ECU-Familie mit mehreren Zuordnungen](docs/images/rc12-catalog.png)

*Eine ECU-Familie kann zu mehreren Fahrzeugen passen. Check the part number and software separately.*

![ECU-Dateivergleich von TEST-A und TEST-B mit einem veränderten Byte und zwei zusätzlichen Bytes](docs/images/rc12-compare.png)

*Original und Vergleich bleiben unverändert. SHA-256 identifies the file contents.*

### iDrive

| CarPlay · Firmwarehinweis | Einspritzung · Zylinderkorrekturen |
|---|---|
| ![Evo ID4, manuelle Angabe und ungeprüfte Ausstattung](docs/images/rc12-carplay.png) | ![Kraftstoff und sechs mögliche Korrekturkanäle ohne Bericht](docs/images/rc12-fuel.png) |
| **Ladedruck und Luft** | **Partikelfilter** |
| ![Soll- und Istkanäle ohne Messwerte](docs/images/rc12-boost.png) | ![Ruß, Asche und Differenzdruck ohne Messbericht](docs/images/rc12-dpf.png) |

### Verbindung und Prüfwerkzeuge / Connections and inspection

| Verbindung wählen | BMW ENET |
|---|---|
| ![Ausgewählter Verbindungsweg ohne Fahrzeugantwort](docs/images/rc12-connection.png) | ![Leerer FIN-Abgleich ohne Adresse oder aktive Schnittstelle](docs/images/rc12-enet.png) |
| **OBD-II** | **Updateprüfung** |
| ![Serielle Abfrage ohne erkannten Port](docs/images/rc12-obd.png) | ![RC12 vor der manuellen Suche nach stabilen Releases](docs/images/rc12-updates.png) |

![Erweiterte Dateiprüfung mit SVT, TAL, SGBMID und SWE](docs/images/rc12-technical.png)

[CLI](docs/CLI.md) · [ID4-Labor](docs/ID4.md) · [Mitmachen / Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Lizenzstatus / Licensing](LICENSE.md)

KM MOTOREN ist ein unabhängiges Projekt. No affiliation with BMW, Bosch or Apple.
