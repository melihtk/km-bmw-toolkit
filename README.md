![KM MOTOREN Fahrzeug-Toolkit RC19.1](docs/images/km.svg)

# KM Fahrzeug-Toolkit · Professional Workshop Edition

**2.3.0-rc19.1 · Windows x64 · interner Mac-Test auf Apple Silicon · Entwicklerfassung**
[Steuergeräte und Fehlerspeicher](docs/RC19.md) · [Prüfbericht RC19.1](docs/RC19-Pruefbericht.md) · [F22 · ENET-Anleitung](docs/RC18.md) · [KM Drive · Anleitung und Grenzen](docs/RC17.md) · [Windows-Testläufe und temporäre Pakete](https://github.com/melihtk/km-bmw-toolkit/actions?query=branch%3Arc19) · [Handbuch DE/EN](docs/RC16.md) · [Quellcode](https://github.com/melihtk/km-bmw-toolkit/archive/refs/heads/rc19.zip) · [Mitmachen](CONTRIBUTING.md) · [Feedback](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose)

![Windows-Startseite mit Verbindungsleiste, Direktaktionen und Modellkatalog im Offlinezustand](docs/images/rc19-home.png)

[Ansicht bei 855 Pixeln](docs/images/rc19-compact.png) · [F22 über ENET](docs/images/rc19-f22.png) · [Steuergeräte lesen](docs/images/rc19-inventory.png) · [KM Drive mit gekennzeichneten Testdaten](docs/images/rc17-drive.png)

## Deutsch

**Direkt starten** · Die Verbindungsleiste zeigt den aktuellen Schritt, die Antwort des Gateways und das Ende der Einzelmessung. Mit **Ergebnis öffnen** siehst du die letzte Ansicht samt Uhrzeit. **Zurücksetzen** verwirft sie. [Was die Anzeigen bedeuten](docs/RC19.md#so-erkennst-du-die-verbindung).

**Steuergeräte und Fehlerspeicher** · Unter **Verbindung wählen → BMW ENET → Steuergeräte & Fehler** liest die App bei BMW F-Reihen die Steuergeräteliste, Softwarestände und Fehlercodes. Stände lassen sich sichern und vergleichen. [Anleitung und Grenzen](docs/RC19.md). Der Fahrzeugtest steht aus.

**F22 über ENET** · Unter **Verbindung wählen → BMW ENET → F22 · I-Stufe & WLAN** den Direktanschluss bestätigen. Nach lokalem FIN-Abgleich liest die App die I-Stufen und bei bestätigtem NBT Evo die verfügbaren WLAN-Angaben. [Einordnung und technische Grenzen](docs/RC18.md). Der Hardwarevergleich steht aus.

**KM Drive** · Unter **Werkstatt → KM Drive** eine abgeschlossene Messung oder eine lokale Datei öffnen. Messwerte sind nach Antrieb, Luft und Druck sowie Partikelfilter geordnet. Die Host-Vorschau ist vom [C++-Entwicklungspaket](native/km_drive/) getrennt. Keine Headunit-Installation oder Fahrzeugfreigabe.

**Windows-Testpaket** · Setup, Portable-ZIP und Prüfsummen liegen im [geprüften Paketlauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52816295977). Das Paket läuft laut GitHub am 31.12.2026 um 18:48 UTC ab. [Prüfsummen und Testumfang](docs/RC19-Pruefbericht.md#Windows-Testpaket). Für den Download ist eine GitHub-Anmeldung nötig. Testpakete sind unsigniert. Windows-Sicherheitswarnungen beachten und bei Sperre abbrechen. Kein stabiler Release und kein automatisches Update.

ZIP vollständig entpacken und Prüfsummen vergleichen. Für die Installation die Setup-EXE wählen. Die portable Ausgabe nach vollständigem Entpacken mit **KM-BMW-Toolkit.exe** starten. Kein Browser, Python, Terminal oder Abo im Betrieb. Zur Deinstallation dasselbe Setup erneut öffnen. [Setup, Rückweg und Prüfgrenzen](docs/RC16.md)

| Ausgangspunkt | Verfügbar | Grenze |
| --- | --- | --- |
| Fahrzeug auswählen | 142 Marken, 2.377 Modelle, 4.642 Generationen, eigene Einträge | 16 ECU-Hinweise für 4 Marken. Auswahl und reale Identifikation sind getrennt |
| Adapter auswählen | USB- und COM-Hinweise, ELM327 im bestätigten seriellen Modus, experimenteller BMW-ENET-Abgleich | Kein physischer Adapter oder Wagen abgenommen |
| Werkstatt · Diagnose | Bis 15 maskengeprüfte Messgrößen, CAN-Fehler und Identifikation, lokale Prüfhinweise, Vergleich, PDF und JSON | Ohne Schreibzugriff. Steuergeräteliste nur BMW F-Reihe über ENET, experimentell |
| Fahrzeugakte | Lokaler A/B-Vergleich, Zeitdiagramm, PDF und JSON, Profildaten sichern und zurückspielen | Zuordnung und Referenzquelle selbst prüfen. Externe Berichte und Dateien separat sichern |
| Bericht öffnen | VCDS, OP-COM, Carly-Codezeilen, EdiabasTest und KM-Formate | Importumfang und Treiberstatus in der [Adapter-Matrix](docs/RC16.md#adapter-und-testgrenzen) |
| Dateien und iDrive | Lokale Sicherungen, Integritätsvergleich, Messberichte und Kompatibilitätsprüfung | Keine Freischaltung, Firmwareprogrammierung oder ID4-Umrüstung |

![Relative und absolute Druckangaben in der isolierten Testansicht](docs/images/rc17-pressure.png)

## English

RC19.1 shows the connection stage, the last result and its time. Local Ethernet detection alone does not establish a vehicle session. RC19 adds an experimental read-only controller and fault-memory inventory for BMW F-series over ENET. [Details](docs/RC19.md#english). RC18 added an experimental BMW F22 ENET check and an internal Apple Silicon build check. No signed distribution. RC17 introduced KM Drive, a desktop instrument preview for timestamped measurements. A separate C++ host model contains no ECU or head-unit transport. [Technical scope](docs/RC17.md#english). The workshop requires an adapter-only probe before a vehicle read. Compare measurements and reference reports in a local case, export A/B results and back up your profile from Tools.

Native Qt workshop for local reports, vehicle selection and limited read-only diagnostics. The Windows test artifact includes a per-user installer, portable ZIP and SHA-256 checksums. Download requires GitHub sign-in within the one-day retention period. Only passing package checks produce an artifact. Unsigned test builds only. Respect Windows security warnings. Running the packaged application does not require Python or a browser.

Selecting a make never establishes compatibility. Confirm the adapter, transport and vehicle before reading. No road or hardware validation, remote file upload, ECU writes or stable automatic updates. [Instructions and limitations](docs/RC16.md#workshop) · [Vehicle data](docs/RC13.md) · [Licenses](LICENSE.md) · [Security](SECURITY.md)

![Setup der vorigen RC15-Quellfassung](docs/images/rc15-setup.png)

Die älteren Bilder in dieser Galerie zeigen Qt-Fenster unter Linux mit isolierten Testeingaben. RC14 bleibt [separat erhalten](https://github.com/melihtk/km-bmw-toolkit/tree/rc14). Die dortige HTML-Datei bleibt für die historische Regression im Repository und gehört nicht zur Windows-App.

## Windows

Nur für Entwickler, die aus den Quellen bauen möchten. Developer setup only.

Windows 10/11 x64 · CPython 3.12 x64 · PowerShell · Git. In einem frischen Ordner ausführen. Run in a fresh directory. If using GitHub’s source archive, open its extracted project directory and skip the first two commands.

```powershell
git clone --branch rc19 --single-branch https://github.com/melihtk/km-bmw-toolkit.git
cd km-bmw-toolkit
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --require-hashes -r requirements-win64.lock
& $py -m kmtoolkit doctor
& $py -m kmtoolkit desktop
```

### Tests

Die erste Testgruppe prüft gezielt die Erweiterungen in RC19. The final command runs the complete regression suite.

```powershell
& $py -m kmtoolkit desktop --smoke-test
& $py -m unittest discover -s tests -p "test_rc19*.py" -v
& $py -m unittest discover -s tests -v
```

Für ergänzende Web- und C++-Tests können Node.js und ein C++-Compiler erforderlich sein. Prüfe übersprungene Tests im Protokoll. Check the test output for platform skips and optional Node.js or C++ dependencies.

### Lokaler Build / Local build

Nur für Entwickler in einer separaten Windows-Testumgebung. PyInstaller ist eine zusätzliche Build-Abhängigkeit außerhalb des Laufzeit-Locks. Review the build dependency before installing. The script runs local smoke tests and expects a fresh output directory.

```powershell
& $py -m pip install "pyinstaller==6.14.2"
& $py windows/build.py
& $py windows/verify_native.py
```

Ausgabe unter `out/2.3.0-rc19.1/`. Die Paketprüfung nutzt ein isoliertes Testverzeichnis.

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
