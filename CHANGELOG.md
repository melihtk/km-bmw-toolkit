# Änderungen

## 2.3.0-rc7 · Developer Preview aus dem Quellcode

- Windows-Dateizeiten über vergleichbare Felder prüfen. Separate Kontrolle des Handle-Zeitstempels.
- Lokale Hex- und ASCII-Ansicht, Suche, Änderungsbereiche und eigener Referenzkatalog.
- Motor- und TCU-Akte mit Messpaaren und lokalem Diagnoseimport. Anbieterlink entfernt.
- Windows 11 Pro mit 130 von 134 bestandenen Tests und vier ausgelassenen Dateisystemfällen. Linux mit 133 bestandenen Tests und einer ausgelassenen Windows-Dateisperre. Keine Hardwarefreigabe.

## 2.3.0-rc6 · Private Quellvorschau

- Lokale ECU-Dateiablage, SHA-256, Größenvergleich und JSON-Bericht. Keine Cloud-Verarbeitung.
- Neun neue Tests für Qt, Integrität, Quelldateischutz und Fehlerfälle.

## 2.3.0-rc5 · Private Quellvorschau

- Lokale Portliste aktualisieren und ELM327-Kennung separat prüfen.
- Einzelmessung im Hintergrund mit getrennten Meldungen für Port, Adapter, OBD-II und Messwerte.
- JSON-Export nur für erfolgreich geprüfte Einzelmessungen. Frühere Ergebnisse bei erneuter Abfrage verwerfen.
- Sechs neue Tests. Reale Adapter- und Windows-Abnahme offen.

## 2.3.0-rc4 · Developer Preview

- Der Kundenmodus startet offline. Labor und Testliste bleiben den Entwicklungstests vorbehalten.
- XML- und SWE-Prüfungen laufen mit Abbruchmöglichkeit und festen Grenzen. Dateinamen, Fehlertexte und Tooltips werden als Text behandelt.
- Experimentelle ELM327-Einzelabfrage und lokale Inventur mit synthetischen Antworten getestet. Keine Fahrzeugfreigabe.
- Signaturprüfung, Manifestbindung und Versionsgrenze vorbereitet. Automatische Installation bleibt gesperrt.
- Interner Windows-11-Pro-Test mit grafischem Setup, Startmenü, eingebetteter Python-Laufzeit und Rückkehr zu RC3 erfolgreich. Kein öffentlicher Binärdownload.

## 2.3.0-rc2 · Developer Preview

- E46 als eigenes Layoutprofil mit getrenntem JSON-Schema und CSV-Dateiansicht.
- E92 mit editierbaren Karten, lokaler Rücknahme und Simulationswiedergabe.
- Desktop mit sieben Ansichten und lesendem SVT-, TAL-, Log- und SWE-Abgleich inklusive IBAD.
- Manueller Versionscheck gegen GitHub Releases. Kein freigegebener Windows-Installer.
- Öffentliche Beispiele verwenden generierte Kennungen und virtuelle Werte. Die historischen CLI- und ID4-Prüfungen bleiben erhalten.

[Vorheriger öffentlicher Quellstand](https://github.com/melihtk/km-bmw-toolkit/tree/6a424dbe514715f612ea74d9bac966484798607f)
