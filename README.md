![KM MOTOREN · KM BMW Toolkit · RC12 Community Beta](docs/images/km.svg)

# KM BMW Toolkit · 2.3.0-rc12

**Community Developer Beta · Source only · Windows x64 · Python 3.12 · Qt 6.8.3**

[Deutsch](#deutsch) · [English](#english) · [Windows](#windows) · [Screenshots](#screenshots) · [Release notes](CHANGELOG.md) · [Feedback](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose)

![RC12 mit Steuergerätekatalog und dem Status Nicht verbunden](docs/images/rc12-home.png)

## Deutsch

Suche eine ECU nach Fahrzeug oder Teilenummer, vergleiche zwei lokale Dateien und prüfe, welche Nachweise für eine iDrive-App fehlen. Zum Einstieg brauchst du weder Fahrzeug noch Adapter. Die Oberfläche ist deutsch.

**Erster Test in zwei Minuten** nach der Installation der Abhängigkeiten

1. Suche im Startfenster nach `EDC17C50`. Vergleiche die beiden möglichen Teilenummern für den F22. Die Auswahl ist ein Katalogeintrag.
2. Öffne **iDrive-Apps** und wähle **Evo ID4**. Trage als öffentlich dokumentiertes Beispiel `NBTevo_E16382A` ein. Wechsle zwischen CarPlay und Partikelfilter. Ohne Messbericht muss „Nicht verfügbar“ erscheinen.
3. Melde Abweichungen mit [dieser Vorlage](https://github.com/melihtk/km-bmw-toolkit/issues/new?template=fehler.md). Nenne bitte Version, Betriebssystem und reproduzierbare Schritte. Behalte FIN, Logs, Originaldateien und private Pfade bei dir.

### Was du prüfen kannst

| Bereich | In RC12 verfügbar | Grenze |
|---|---|---|
| [Katalog](docs/RC10.md) | 16 Einträge, vier Marken, Filter und persönlicher CSV-/JSON-Bestand | Mögliche Varianten, keine automatische Gerätezuordnung |
| [ECU-Dateien](docs/ECU-Dateien.md) | Hash, Bytevergleich, Hexsuche, lokale Sicherung, Akte, JSON | Keine Kennfeldänderung oder interne Prüfsummenfreigabe |
| HU-Prüfung | SVT, TAL, SWE und Loglisten inklusive IBAD | Kein Flashplan und keine Freischaltung |
| [iDrive-Apps](docs/RC12.md) | Ziel, Rechteangaben, Hashes, optionales CMS und Backup im KM-Prüfformat | Keine native App enthalten. Installation gesperrt |
| [ELM327](KUNDENMODUS.md) | Einzelne lesende OBD-II-Abfragen bei Unterstützung | Fahrzeugtest ausstehend. Kein vollständiges ECU-Abbild |
| [BMW ENET](docs/RC11.md) | Gezielter FIN-Abgleich an bekannter Gateway-IP nach Bestätigung | Experimentell, kein Scan oder Modellnachweis |
| K+DCAN, ICOM, J2534 | Lokale Schnittstellenhinweise, separater EdiabasTest-Textimport | Keine direkte BMW-Diagnose über diese Adapter |

**Community-Testumfang** · Nutze eine eigene isolierte Umgebung und synthetische Dateien. Lass echte Fahrzeuge getrennt. Es gibt keine Freigabe für Fahrzeugbetrieb, Codierung, Flashen, CarPlay-Aktivierung oder Änderungen an Abgassystemen. Die Updateprüfung ist manuell. Freigegebene Signierer fehlen und die Installation bleibt gesperrt.

## English

Search the ECU catalogue by vehicle or part number, compare local files, and inspect an iDrive package without connecting a car. The interface is in German. Start with `EDC17C50` and compare the two F22 candidates. Under **iDrive-Apps**, try **Evo ID4** and the example firmware above. Switching to the particulate filter should show unavailable values until a report is imported.

| Area | Available for testing | Limits |
|---|---|---|
| Offline | Catalogue filters and imports, ECU comparison, backups, JSON reports, SVT/TAL/SWE inspection | Catalogue matches do not establish compatibility |
| Head units | Separate Classic, Evo ID4, Evo ID5/6, CIC and EntryNav2 profiles, local package checks | No native payload or installation approval |
| Read-only interfaces | ELM327 requests and targeted ENET identification code, EdiabasTest text import | Hardware validation pending. Keep community tests offline |
| Distribution | Source and build instructions | No signed Windows download, automatic installation or stable update |

Please [report an issue](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose) or [contribute a regression test](CONTRIBUTING.md). Use synthetic data only. Keep VINs, customer data, firmware and raw logs private.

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

```powershell
& $py -m kmtoolkit desktop --smoke-test
& $py -m unittest discover -s tests -v
```

Für ergänzende Web- und C++-Tests können Node.js und ein C++-Compiler erforderlich sein. Prüfe übersprungene Tests im Protokoll. Check the test output for platform skips and optional Node.js or C++ dependencies.

### Lokaler Build / Local build

Nur für Entwickler in einer separaten Windows-Testumgebung. PyInstaller ist eine zusätzliche Build-Abhängigkeit außerhalb des Laufzeit-Locks. Review the build dependency before installing. The script runs local smoke tests and expects a fresh output directory.

```powershell
& $py -m pip install "pyinstaller>=6.11,<7"
& $py windows/build.py
```

Ausgabe unter `out/2.3.0-rc12/`. Nur lokal prüfen. Bei Sicherheitswarnungen abbrechen. Keep Windows protections enabled. Do not redistribute unsigned builds.

### Linux x64

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-linux-x64.lock
.venv/bin/python -m kmtoolkit desktop
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
```

## Screenshots

Echte RC12-Ansichten aus dem Linux-Quellstart mit Qt. Kein Fahrzeug verbunden. The file comparison uses two synthetic byte sequences.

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
