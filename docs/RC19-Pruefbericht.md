# KM Fahrzeug-Toolkit 2.3.0-rc19.1 · Prüfung

[Quellstand 25698a0](https://github.com/melihtk/km-bmw-toolkit/tree/25698a010826b222c925c424011db4e5ab03c1b8) · [Windows und macOS](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52816295977) · [Anzeigeprüfung](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52817084617) · [Anleitung](RC19.md)

**Entwicklerfassung.** Die nachstehenden Ergebnisse betreffen isolierte Tests. Für diese Version fand keine Diagnose an einem realen Fahrzeug statt. Weder ein WLAN-Antennentest noch eine CarPlay-Freischaltung gehört zum Prüfumfang.

## Was wurde ausgeführt?

| System | Ergebnis | Umfang |
| --- | --- | --- |
| [Windows Server 2022 x64](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52816295977/job/163490439721) | 292 bestanden, 2 übersprungen, 0 Fehler | Python 3.12.10, Qt, 7 Profile, C++-Host, EXE, Installer und portable Ausgabe |
| [macOS 15 arm64](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52816295977/job/163490440197) | 288 bestanden, 6 übersprungen, 0 Fehler | Zusätzlich 50 gezielte ENET-Tests. App gepackt, entpackt, Hashes geprüft und gestartet. Nur Ad-hoc-Signatur, keine Notarisierung oder Verteilung. |

Die gezielten Tests sind in der Gesamtsuite enthalten. Auf beiden Systemen übersprang die Suite den Test auf Dateinamen mit unterschiedlicher Groß- und Kleinschreibung, weil das Testdateisystem beide gleich behandelt. Unter Windows entfiel der Linux-OpenSSL-Test. Auf dem Mac entfielen fünf Windows-Prüfungen zu Inventur, CMS, PowerShell-Transport, Verknüpfungen und Dateisperren.

- [Erster Lauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52815868846) · Der Windows-Test für die schmale Katalogansicht schlug fehl. Die Leiste bricht nun um. Der alte Test läuft unverändert und der zusätzliche Test kontrolliert die wirkliche Fensterbreite bei 855 und 1240 Pixeln.
- [Verbindungsprüfungen](https://github.com/melihtk/km-bmw-toolkit/blob/25698a010826b222c925c424011db4e5ab03c1b8/tests/test_rc19_status.py) · Ohne Adapter, Gateway-Erkennung, abweichende und abgelaufene FIN-Bestätigung, Abbruch, verspätete Antwort, Zeitlimit und Kabelverlust. Die Testantworten stammen aus isolierten Testobjekten und lokalen Socket-Paaren. Im Kundenmodus werden keine Messwerte erzeugt.
- Der Scan behandelt abgelehnte Anfragen und eingeschränkte Statusmasken als unvollständig. Der Vergleich prüft Statusänderungen je Code. Fehlende Antworten gelten nicht als Fehlerlöschung. Dieselbe Fahrzeugzuordnung muss der Anwender prüfen.
- Der Installer wurde in einem temporären Verzeichnis mit Leerzeichen und Umlaut geprüft. Die Prüfung kontrolliert Verknüpfungsziele, verhindert Überschreiben und deinstalliert die Version unter Erhalt einer Testdatei und eines Vorversionsmarkers. Eine bestehende Kundeninstallation, ein physischer Windows-10/11-PC und ein signierter Versionswechsel bleiben separat zu prüfen.

## Windows-Anzeige

Die erste automatisierte Aufnahme über das Offscreen-Plugin zeigte Ersatzzeichen. Der anschließende [Test mit nativer Schriftdarstellung](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52816683798) stieß bei der großen Ansicht auf die Breitenbegrenzung des virtuellen Desktops. Im [separaten Anzeigelauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52817084617) bestanden alle 15 gezielten Tests mit dem Qt-Windows-Plugin und Segoe UI. Getestet wurden ein echtes Fenster mit 855 Pixel Breite und für die festen Aufnahmegrößen zusätzlich die unveränderte Startseite in einem Qt-Container. Zwischen dem Paket und diesem Lauf änderten sich ausschließlich die CI-Konfiguration, die Bildschirmaufnahme und der Layouttest. Die Anwendung und der Installer sind identisch im Quellcode. Der Anzeigelauf erzeugt kein zweites Installationspaket.

[Startseite](images/rc19-home.png) · [Kleines Fenster](images/rc19-compact.png) · [F22-Prüfung](images/rc19-f22.png) · [Steuergeräte](images/rc19-inventory.png)

## Windows-Testpaket

[Ein-Tages-Artefakt bei GitHub](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52816295977/artifacts/18267407892) · Anmeldung erforderlich · Ablauf laut GitHub **2026-12-31 18:48:25 UTC**. Danach ist dieser Link nur noch ein Nachweis des Builds. Keine stabile Veröffentlichung. Paket unsigniert. Bei einer Windows-Sperre abbrechen.

Das heruntergeladene Archiv hat 125040214 Byte. Sein SHA-256 stimmt mit der GitHub-Angabe überein. Beide inneren Paketprüfsummen wurden gegen `SHA256SUMS` und das Build-Protokoll abgeglichen. In der portablen Ausgabe wurden alle 226 Dateien aus `SBOM.json` einzeln nachgerechnet. Das Manifest selbst ist die 227. Datei. Eine Prüfsumme ersetzt keine Herausgebersignatur.

| Datei | SHA-256 |
| --- | --- |
| Gesamtarchiv | `d4f7d22be2193b396b52f6bc1fdbac2993349d4a5ab3e7e85e5c30b5cbcebe22` |
| KM-BMW-Toolkit-2.3.0-rc19.1-win-x64-Setup.exe | `b008482c51e96ca79dd278b0d76a86689fa3c3a877de7f79573420ad25512197` |
| KM-BMW-Toolkit-2.3.0-rc19.1-win-x64-Portable.zip | `bd218402ca09fce3f2dee71012655380131855b86fbe994722b2875256877ffc` |
| KM-BMW-Toolkit.exe im portablen Paket | `1cf84c2a140308c8d4f224499630a6c74da38f59a0e993200fd5d018bc9f0d77` |

## Noch offen

Vor einem Werkstatteinsatz mit einem Referenztester am gesicherten Fahrzeug vergleichen. Die I-Stufe mit dem aktuellen VCM-Feld abgleichen, die tatsächlichen Antworten und Statusmasken je Steuergerät prüfen und unklare WLAN-Antworten offenlassen. Keine FIN, persönlichen Protokolle oder Fahrzeugdateien in öffentliche Fehlerberichte aufnehmen.
