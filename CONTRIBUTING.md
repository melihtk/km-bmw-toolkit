# Gemeinsam testen / Contributing

[Fehler](https://github.com/melihtk/km-bmw-toolkit/issues/new?template=fehler.md) · [Funktion](https://github.com/melihtk/km-bmw-toolkit/issues/new?template=feature.md) · [Kompatibilität](https://github.com/melihtk/km-bmw-toolkit/issues/new?template=profil.md)

## Eine Baureihe ergänzen / Add a vehicle

1. Im **Modellverzeichnis** nach Marke, Modell und Generation suchen. Fehlende Einträge mit öffentlichen Quellen, Markt und Zeitraum [melden](https://github.com/melihtk/km-bmw-toolkit/issues/new?template=modell.md).
2. Modell, Teilezuordnung und Protokoll getrennt belegen. Ein Modellname reicht für eine ECU-Verknüpfung nicht aus. Eigene Daten lokal über **Katalog +** testen.
3. Den gepinnten Datensatz nur als geprüfte Version samt Lizenz, Prüfsumme, [Herkunft](docs/RC13.md) und aktualisierten Tests ändern. Für eine neue Verknüpfung auch ein Gegenbeispiel mit abweichender Generation testen.
4. Die [Testanleitung](README.md#tests) enthält den gezielten RC13-Lauf und die Gesamtsuite.

For each contribution, distinguish the model record, the part match and the protocol. Provide public sources, licensing and a synthetic negative test for a nearby variant.

## Gute erste Aufgaben

- Den ECU-Dateidialog mit zwei kleinen Testdateien auf verschiedenen Windows-Systemen wiederholt prüfen. Zeit bis zum Abschluss und letzten erfolgreichen Schritt nennen.
- Einen Parser-Test für fehlende Einheiten, doppelte IDs oder veraltete Werte ergänzen.
- Eine Katalogzuordnung mit öffentlich belegbarer Teilenummer und Quelle prüfen. Keine kompletten fremden Datenbanken kopieren.

## Pull requests

1. Erst die [Rechte](LICENSE.md) prüfen. Nur eigene oder eindeutig lizenzierte Beiträge einreichen. Herkunft und Lizenz dokumentieren.
2. Einen separaten Branch für genau eine Änderung verwenden. Mit synthetischen Daten einen Regressionstest schreiben.
3. Die [Tests](README.md#tests) ausführen. Plattform, Python-Version, Ergebnis und übersprungene Tests nennen. Bei Oberflächenänderungen einen anonymen Screenshot beilegen.
4. Den Diff prüfen. Keine FIN, Kennzeichen, Kontodaten, Pfade, Rohprotokolle, Herstellerdateien, Binärprogramme, Schlüssel oder echten Fahrzeugdaten einstellen. Keine Schreibdienste oder Schutzumgehungen.

Start with the ECU dialog timing issue, a parser regression or a documented catalogue correction. Submit a focused branch with synthetic fixtures, provenance, licensing and test results. Separate catalogue evidence, protocol tests and actual hardware observations. Keep vehicles disconnected during community tests. Never attach personal data, binaries or raw logs. See [security reporting](SECURITY.md).
