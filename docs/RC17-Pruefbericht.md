# KM Drive · RC17-Prüfbericht

**Entwicklungsfassung für Windows x64 vom 30.12.2026. Keine freigegebene Fahrzeug- oder Headunit-Kombination.**

[Quellstand und Build 75d4c077](https://github.com/melihtk/km-bmw-toolkit/commit/75d4c077bfdc1814ba26c0a2b20b8bc99546288e) · [Windows-Protokoll](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52764137331) · [Messkanäle und Lizenzen](RC17.md) · [C++-Quellpaket](../native/km_drive/)

Grundlage ist [RC16](https://github.com/melihtk/km-bmw-toolkit/commit/73d1fce722f6cdb7112a3442ee305bb8c9e1ce3c). Der RC17-Zweig hat eigene Versionsordner und Verknüpfungen. Keine Änderung des bestehenden seriellen Transportcodes, der EDIABAS-Einstellungen oder der Update-Vertrauensanker. In diesem Lauf wurden weder Kundenprofile noch Fahrzeuge verwendet.

## Automatische Prüfungen

| Umfang | Beobachtung |
| --- | --- |
| Windows Server 2022 x64 · Python 3.12.10 | 243 Tests in 36,414 s. 241 bestanden, 0 fehlgeschlagen und 2 übersprungen. Der ältere OpenSSL-Test erfordert Linux. Die Prüfung zweier nur in der Großschreibung verschiedener Dateinamen erfordert ein Dateisystem mit entsprechender Unterscheidung. Alle zehn neuen RC17-Tests bestanden. |
| Linux x64 · Qt 6.8.3 | Desktop-Smoketest und 51 ausgewählte Prüfungen. 49 bestanden, zwei Windows-spezifische übersprungen. Die UI-Bilder stammen aus diesem Qt-Lauf mit isolierten Testeingaben. |
| Hauptfenster → Werkstatt → KM Drive | Leerer Start ohne Portzugriff, tatsächliche Dateiauswahl mit isoliertem Testpfad, explizite Testkennzeichnung, Wechsel zwischen Seiten und Aufnahmen, Verwerfen einer fehlerhaften Folgedatei. |
| Prüfeingaben | Temperaturen, Drehzahl, Unterdruck, Drehmoment, absoluter und relativer Druck, DPF-Differenzdruck, Aschemasse, fehlende Werte und echte Null. Einheit, Datenlänge, ungültige Zeit, Duplikate, Unterstützungsseiten, vermischte Steuergeräte und falscher Antwortdienst geprüft. |
| Zeitverhalten | Für berechnete Paare werden 500 ms akzeptiert, 501 ms abgewiesen. Getrennte Hostprüfung verwirft Werte ab 2.000 ms, beim Zurücksetzen und bei unzulässiger Reihenfolge. Historische Auszüge sind keine Livewerte. |
| C++ | Eigenen Modelltest mit MSVC unter Windows gebaut und ausgeführt. Fünf Kanäle, Einheiten, Ersetzung, Zeit und Ungültigkeit geprüft. Separater GCC-14.2-Syntax- und Typcheck mit -std=c++11 -Wall -Wextra -pedantic -Werror -fsyntax-only gegen den verifizierten Header von nbte-sdk. Kein SDK-Linktest, keine Emulator- oder QNX-Ausführung. |
| Paket | Eingefrorene Desktop-App inklusive KM-Drive-Dialog ohne Messung sowie Installer im Offscreen-Modus gestartet. Isolierte Installation, Programmstart, Verknüpfungsziele, Verweigerung der Doppelinstallation, Deinstallation und Erhalt eines Testberichts sowie des Vorversionsmarkers geprüft. |

### Laufzeiten auf dem Windows-Runner

| Vorgang | Median | 95. Perzentil | Testgrenze für P95 |
| --- | --- | --- | --- |
| 500 kleine Messblöcke einlesen, pro Block | 0.052 ms | 0.054 ms | < 20 ms |
| 30 Seiten- und Kanalwechsel mit Qt-Fensteraufnahme, pro Wechsel | 2.607 ms | 2.829 ms | < 250 ms |

Messung nach dem Aufwärmen mit einer monotonen Präzisionsuhr und synthetischen Eingaben. Das sind lokale Softwarelaufzeiten. Buslaufzeit, Steuergeräteantwort, HMI-Bildrate und Ende-zu-Ende-Latenz am Fahrzeug sind offen.

## Paketintegrität

Nach dem [Build](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52764137331) wurden das ZIP erneut heruntergeladen, sein SHA-256 gegen GitHub und beide enthaltenen Pakete gegen Laufprotokoll und SHA256SUMS verglichen. Alle 224 Einträge der portablen Dateiliste in SBOM.json wurden neu gehasht. Kein Testdatensatz von KM Drive, SDK-Header oder installierbares HU-Paket in der portablen Ausgabe. Diese Prüfungen ersetzen keine Codesignatur.

```text
b633aca29f761a77c2eb0c1bdd29663d894a7899e69eba9562e87ee3b87c7dcc  KM-RC17-Windows-x64-TEST.zip
cc7d9763aa86b7065ee99248b00cbdf6cb99c96a97069018ad3d522f90eb14ce  KM-BMW-Toolkit-2.3.0-rc17-win-x64-Setup.exe
b5f6ec65afb7de6421136bc64852480bdd53c3fbd331c25cf647f4a749df3e8f  KM-BMW-Toolkit-2.3.0-rc17-win-x64-Portable.zip
```

[GitHub-Artefakt](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52764137331/artifacts/18246174430) · Anmeldung erforderlich, verfügbar bis 31.12.2026 um 14:56 Uhr MEZ. Das Paket ist unsigniert. Sicherheitswarnungen beachten und bei Sperre abbrechen.

## Offene Abnahme

Die Desktop-Anzeige und die C++-Vorbereitung sind kein fahrfertiges iDrive-Add-on. Es gibt keine bestätigte native Signalquelle für das konkrete DDE-/HMI-Paar. Nötig sind erlaubte Zielbibliotheken, geprüfte Datenquelle und Adapterkonfiguration, laufzeitspezifische Rechte, Referenzmessung im Stand, Integrationsprüfung im passenden HMI, Ablenkungsprüfung sowie Last-, Neustart-, Ausfall- und Wiederherstellungstests. Keine Annahme für NBT Classic, NBT Evo ID4 einschließlich B140, ID5, ID6 oder EntryNav2. Die unabhängige Installation unter einem frischen Windows-10/11-Standardkonto und eine echte signierte Update-Kette stehen aus. Es wurde kein stabiles Release veröffentlicht.

**English** · This build validates a desktop preview and an isolated C++ host model. It provides no head-unit installer, hardware support claim or vehicle programming. The measured timings exclude transport and HMI latency. The test build is unsigned.
