# RC16 · Prüfbericht / Test record

**Windows-Testfassung für Entwickler und Werkstätten. Kein stabiler Release. Keine abgenommene Fahrzeugkombination.**

[Geprüfter Quellstand 1af2e783a47a05c3ad97c5ce8d326d3a52bbc245](https://github.com/melihtk/km-bmw-toolkit/commit/1af2e783a47a05c3ad97c5ce8d326d3a52bbc245) · [Windows-Prüflauf 52759663525](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52759663525) · [Anleitung DE/EN](RC16.md) · [RC15-Basis](https://github.com/melihtk/km-bmw-toolkit/tree/811921c8ddc1a302c0db64ea140c394aef087518)

## Prüfaufbau

GitHub Actions auf Windows Server 2022 x64 mit CPython 3.12.10. Die Qt-Oberfläche lief ohne sichtbaren Bildschirm. Hardwareantworten und Messwerte wurden nur in isolierten Tests eingespeist. Kein angeschlossenes Fahrzeug, keine Kundenberichte, keine echte Adapterverbindung.

| Prüfung | Beobachtung |
| --- | --- |
| Start | Desktop über das Python-Modul sowie eingefrorene App und Setup gestartet. Bei der Paketprüfung enthielt PATH ausschließlich die Windows-Systempfade. |
| Windows-Regression | 233 Tests in 40,233 s. 231 bestanden, 0 fehlgeschlagen, 2 übersprungen. Der ältere RC10-OpenSSL-Test läuft nur auf Linux. Der TAL-Test für gleichnamige Dateien mit abweichender Großschreibung erfordert ein Dateisystem mit entsprechender Unterscheidung. Der neue CMS-Test lief auf Windows. |
| Adapter | Zwei Bestätigungen, Prüfung der erwarteten ATI-Kennung, veraltete Bestätigung, Portwechsel, geänderte Identität, Abbruch, Zeitüberschreitung und Verlust des Anschlusses mit Testantworten geprüft. Unterstützungsmaske und Mehrdeutigkeit der Antworten werden geprüft. Keine Aussage zu Treiber oder Bus am Fahrzeug. |
| Fenster und Akte | Werkstatt, Fahrzeugakte und Wiederherstellung über das Hauptfenster geöffnet. Zwei lokale Auszüge gespeichert, verglichen, als PDF und JSON exportiert und als Diagramm geladen. Duplikate und abweichende Modellzuordnung abgewiesen. |
| Sicherung | Akten und eine temporäre SQLite-Referenzdatenbank gesichert. Rückkehr zum vorherigen Stand, Sperre, Manipulation, aktiver Datenbankstatus sowie Abbruch nach erstem Dateiaustausch geprüft. Unabhängige Berichte blieben erhalten. |
| Updates | Lokale CMS-Testsignaturen mit Wechsel des akzeptierten Zertifikats. Falsche Identität, falscher Kanal, andere Version, beschädigter oder verkürzter Inhalt und Rückstufung abgewiesen. Der Test für den Installer-Herausgeber verwendet einen Ersatz. Bei gescheiterter Sicherung kein Prozessstart. Bei Startfehler wurde die Versionsgrenze zurückgesetzt. |
| Setup | Isolierter Zielordner mit Leerzeichen und Umlaut. Eingebettetes Paket geprüft, installierte EXE per Smoke-Test gestartet, beide Verknüpfungsziele kontrolliert, Doppelinstallation verweigert, deinstalliert. Bericht und Platzhalter einer Vorversion blieben erhalten. Kein Klicktest auf einem frischen Windows-Kundenprofil. |

Der [erste Lauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52759223871) stoppte vor dem Paketbau. Ein älterer Test für den Anschlussverlust hatte die neue Adapterprüfung übersprungen. Der Test führt jetzt beide Bestätigungen aus und prüft nach dem Trennen zusätzlich Freigabe und Messverlauf. Die Schutzprüfung wurde beibehalten.

Ergänzend unter Linux mit Qt ohne grafische Sitzung den Desktop-Einstieg und eine Auswahl von 68 Tests geprüft. 66 bestanden und zwei Windows-spezifische Prüfungen wurden auf Linux übersprungen. Die Abbildungen zeigen den echten Qt-Dialog mit isolierten Eingaben bzw. ohne angeschlossenen seriellen Adapter.

## Paketprüfung

Die Build-Ausgabe wurde erneut heruntergeladen und gegen den von GitHub gemeldeten Archiv-Hash geprüft. Beide enthaltenen Paketprüfsummen wurden neu berechnet und mit SHA256SUMS und dem Laufprotokoll verglichen. 223 Dateien im portablen Paket wurden gegen das enthaltene Dateiverzeichnis in SBOM.json geprüft. Diese Kontrollen ersetzen keine Herausgebersignatur.

```text
d6468665348593076ab125348fb13558208a1ce00da5dd3fd35ffb5845754ecb  KM-RC16-Windows-x64-TEST.zip
3aac1dedc112ef02f1152e69e6a641383ecd23e9719c76d6fe5f5c54007f10dc  KM-BMW-Toolkit-2.3.0-rc16-win-x64-Portable.zip
60e585a685704df177b170cc6f5c6f9f74b961c75f41595a051aa42da8e70ec1  KM-BMW-Toolkit-2.3.0-rc16-win-x64-Setup.exe
```

Der [temporäre GitHub-Download](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52759663525/artifacts/18245580560) setzt ein angemeldetes Konto voraus und läuft am 31. Dezember 2026 um 14:29 Uhr MEZ ab. Testpakete sind unsigniert. Sicherheitswarnungen beachten und bei Sperre abbrechen. Keine Installation aus unbekannten Kopien.

## Abnahme vor einer Werkstattfreigabe

- Für jede Kombination die genaue Adaptervariante, Treiber und Adapter-Firmware, Anschlussart, bestätigte Parameter, Modellgeneration, Motor, Diagnoseumfang, Prüfbedingungen und Referenztester dokumentieren. Keine FIN, Geräte-Seriennummern, personenbezogenen Protokolle oder Originaldateien veröffentlichen.
- [Vgate vLinker FS USB](https://vgatemall.com/products-detail/i-19/), [FS Bluetooth](https://vgatemall.com/products-detail/i-52/) und [MC+](https://www.vgatemall.com/products-detail/i-5/) sind unterschiedliche Angebote. Maximale Übertragungsrate und USB-Chipkennung reichen für eine Zuordnung nicht aus. Bis zur Prüfung des konkreten Geräts nur dokumentierte COM-Verbindungen mit bestätigtem ELM-Modus erwägen.
- Am gesicherten stehenden Fahrzeug Messung und Referenztest nacheinander durchführen. Zeitpunkt, gleiche Messgröße, Einheit, Betriebszustand und Fehlerspeicherumfang abgleichen. Abweichungen offenlassen. Bei Mehrfachantwort oder unbekanntem Steuergerät keine automatische Zuordnung.
- Persönlichen Datenbestand vor Ort sichern. Setup und Rückkehr zur vorherigen Version unter einem sauberen Windows-10/11-Standardkonto prüfen. Danach zwei echte signierte Upgrades mit Zertifikatswechsel, Windows-Vertrauenskette, Abbruch und Wiederanlauf abnehmen. In RC16 ist kein Herausgeber freigeschaltet.

**English** · Isolated Windows runner tests only. The package is unsigned. The CMS rotation test uses temporary identities and a test double for the installer signature. No physical adapter or vehicle has been verified. A clean Windows 10/11 customer install, comparison with an independent tester and end-to-end signed upgrades are still required.
