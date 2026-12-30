![KM MOTOREN · Fahrzeug-Toolkit · RC14](docs/images/km.svg)

# KM Fahrzeug-Toolkit · 2.3.0-rc14

**Entwicklerzweig** · Lokales Dashboard ohne Installation · Desktop-Quellcode · Windows x64

[Deutsch](#deutsch) · [English](#english) · [Installation](#windows) · [Bilder](#screenshots) · [Datenquellen](docs/RC13.md) · [Mitmachen](CONTRIBUTING.md) · [Fehler melden](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose)

| Marken / Makes | Modelle / Models | Generationen / Generations | ECU-Katalog / ECU entries |
|---:|---:|---:|---:|
| 142 | 2.377 | 4.642 | 16 Einträge für 4 Marken |

![RC14 mit der neuen KM-Diagnose und der Auswahl VW Scirocco im Modellverzeichnis](docs/images/rc14-home.png)

## Download & Schnellstart

**[RC14 als ZIP laden](https://github.com/melihtk/km-bmw-toolkit/archive/refs/heads/rc14.zip)** · [Datei auf GitHub](KM-Diagnose.html) · [Anleitung und Prüfbericht](docs/RC14.md)

1. ZIP entpacken und **KM-Diagnose.html** im Projektordner doppelklicken. Das lokale Dashboard läuft ohne Python, ChatGPT, Konto oder Abo. GitHub zeigt beim Anklicken der HTML-Datei nur den Quelltext.
2. Unter **Bericht** eine Textdatei auswählen oder einzelne standardisierte Fehlercodes einfügen. Für einen Offline-Test reicht die synthetische Eingabe `P0401`. Weitere [Testdaten und Formate](docs/RC14.md#datenformate).
3. Unter **Adapter** den passenden Zugangsweg prüfen. Für **CarPlay** Marke, Modell und gegebenenfalls Headunit auswählen. **Prüfstand** vergleicht eigene Drehmomentreihen.

| Werkzeug | Funktion in RC14 | Grenze |
|---|---|---|
| Bericht | VCDS- und OP-COM-Textauszüge, Codezeilen, KM-Inventur, Messwerte, PDF über Drucken, erneuter JSON-Import | Nur erkannte Formate und belegte Felder |
| Serieller ELM327 / vLinker | Einzelabfrage für bis zu 14 unterstützte Messgrößen, Mode 03 oder Mode 09 | Web Serial und kompatibler Anschluss erforderlich. Hardwareabnahme offen |
| Carly, OP-COM, VCDS | Hilfe zur Auswahl und Offline-Auswertung | Kein direkter Spezialtreiber |
| CarPlay | 18 Modellhinweise, getrennte BMW-Headunits, Softwareabgleich | Kein ID6-Flash, keine Aktivierung oder Installation |
| [WidgetKit](native/CarPlayWidget/README.md) | iPhone-Quelltext für eine einzelne datierte Berichtsangabe | Kein geprüfter Apple-Build, keine Liveanzeige |

![Dialog zur Auswahl des Verbindungswegs mit ELM327 und seriellem vLinker](docs/images/rc14-adapter.png)

**Status** · 49 gezielte Python-/Qt-Prüfungen und 22 JavaScript-Prüfungen bestanden. Serielle Antworten und Browser-Elemente wurden im Test nachgebildet. Der Windows-Installer, eine echte Adapterverbindung, vollständige Regression und iPhone-Abnahme stehen aus. Keine produktive Fahrzeugfreigabe. Der Hauptzweig bleibt unverändert.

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

**[Download the RC14 branch ZIP](https://github.com/melihtk/km-bmw-toolkit/archive/refs/heads/rc14.zip)**, extract it, and open **KM-Diagnose.html** locally in a desktop browser. The dashboard works offline without Python, an account or AI. It handles selected VCDS and OP-COM text records, standard trouble codes and KM reports. The serial reader requires a supported Web Serial browser and an explicitly selected ELM-compatible serial port. No car or adapter was tested. The separate iPhone widget source requires Xcode and signing. There is no native CarPlay installation or universal ECU support.


The existing KM BMW Toolkit now opens on a multi-make vehicle index. Search 142 makes, 2,377 distinct make/model combinations and 4,642 generation records. **Fahrzeug eingeben** adds an unlisted vehicle for the current session. Select **Vergleichen** to compare two local files. **OBD-Daten auswerten** decodes eight standard Mode 01 signals from pasted, single-source responses. The interface is in German.

Model coverage is independent of diagnostic support. Only nine generation records link to the 16 existing ECU catalogue entries across four makes. For an offline test, search for `VW Golf`, select **Mk6 (Type 5K)** and open **ECU-Hinweise**. Try the [synthetic OBD fixture](docs/RC13.md#obd-ii) or compare two text files. BMW iDrive tools remain available. No vehicle, firmware access or subscription is required for these tests.

Keep vehicles disconnected during beta testing. Hardware support and Windows distribution remain unverified for RC14. No signed binaries or stable auto-update are offered. Please [report reproducible issues](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose) or [contribute a test](CONTRIBUTING.md) with public evidence and synthetic inputs only.

## Windows

Nur für den vollständigen Qt-Desktop. Für das lokale HTML-Dashboard ist keine Python-Installation erforderlich.

Windows 10/11 x64 · CPython 3.12 x64 · PowerShell · Git. In einem frischen Ordner ausführen. Run in a fresh directory. If using GitHub’s source archive, open its extracted project directory and skip the first two commands.

```powershell
git clone --branch rc14 --single-branch https://github.com/melihtk/km-bmw-toolkit.git
cd km-bmw-toolkit
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --require-hashes -r requirements-win64.lock
& $py -m kmtoolkit doctor
& $py -m kmtoolkit desktop
```

### Tests

Die erste Testgruppe prüft gezielt die Erweiterungen in RC14. The final command runs the complete regression suite.

```powershell
& $py -m kmtoolkit desktop --smoke-test
& $py -m unittest discover -s tests -p "test_rc14.py" -v
& $py -m unittest discover -s tests -v
```

Für ergänzende Web- und C++-Tests können Node.js und ein C++-Compiler erforderlich sein. Prüfe übersprungene Tests im Protokoll. Check the test output for platform skips and optional Node.js or C++ dependencies.

### Lokaler Build / Local build

Nur für Entwickler in einer separaten Windows-Testumgebung. PyInstaller ist eine zusätzliche Build-Abhängigkeit außerhalb des Laufzeit-Locks. Review the build dependency before installing. The script runs local smoke tests and expects a fresh output directory.

```powershell
& $py -m pip install "pyinstaller>=6.11,<7"
& $py windows/build.py
```

Ausgabe unter `out/2.3.0-rc14/`. Nur lokal prüfen. Bei Sicherheitswarnungen abbrechen. Keep Windows protections enabled. Do not redistribute unsigned builds.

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
