## 2.3.0-rc19.1 · Anschluss, Abfrage und Ergebnis

- Feste Verbindungsleiste und Direktzugriff auf F22, Steuergeräte und OBD-II. Zeitgestempelte Ansicht im Arbeitsspeicher ohne FIN.
- ENET-Abbruch während der Abfrage, Rücksetzen bei Kabelverlust und getrennte Anzeige für Adapter, Gateway und bestätigte FIN.
- Abgelehnte Abfragen, eingeschränkte Statusmasken und fehlende Werte führen zu Teilergebnissen. Der Vergleich berücksichtigt Statusänderungen. Ältere RC19-Exporte bleiben lesbar.
- Keine automatische Fahrzeugabfrage und keine Schreibdienste. Windows-Testpaket und interne macOS-Prüfung, keine Fahrzeugfreigabe.

## 2.3.0-rc19 · Steuergeräte und Fehlerspeicher

- [Steuergeräteliste, Softwarestände und Fehlerspeicher](docs/RC19.md) der BMW F-Reihen über ENET. Nur lesend, Adressen kommen vom Gateway. Kein Fahrzeugtest.
- Stand als JSON ohne FIN sichern und mit einem früheren Stand vergleichen. Fehlende Antworten bleiben offen.
- Kennungen und Strukturhinweise in ECU-Dateien.
- „&“ in den Schaltflächen des Verbindungsassistenten wird wieder richtig angezeigt.

## 2.3.0-rc18 · F22 und ENET

- [Direkte Einzelprüfung](docs/RC18.md) mit lokaler Bestätigung, zeitlich begrenztem FIN-Abgleich und drei VCM-Einträgen.
- Optionale WLAN-Auswertung für bestätigtes NBT Evo. Codierung, Aktivierung und Betrieb bleiben getrennt. Keine Antennen- oder Fahrzeugfreigabe.
- Getrennte Windows-Prüffassung und interner macOS-Buildtest für Apple Silicon.

## 2.3.0-rc17 · KM Drive

- Native Qt-Instrumente für abgeschlossene Messungen und Aktenvergleiche.
- Überprüfte Einheit, Unterstützungsmaske, Quelle und Zeitabstand für gespeicherte Messgruppen. Keine zusätzliche Fahrzeugabfrage.
- Separates C++-Hostmodell und optionale Zeichenschnittstelle. Keine Installation im Fahrzeug.
- [Anleitung, Testgrenzen und Upstream-Lizenzen](docs/RC17.md)

## 2.3.0-rc16 · Werkstatt und Referenzvergleich

- Serielle Einzelabfrage erst nach bestätigter Adapterantwort, erneuter Prüfung und separater Bestätigung. Bei Wechsel und Zeitüberschreitung erneute Prüfung nötig.
- Lokale Fahrzeugakte, A/B-Vergleich mit Kanal- und Einheitenprüfung, Berichte, Messverläufe und exportierbare Ergebnisse.
- Sicherung des KM-Datenbestands, Rückweg und Wiederherstellungsprüfung. Temporäre CMS-Prüfung ohne Produktivschlüssel.
- Keine neue Hardwarefreigabe. [Anleitung und offene Prüfungen](docs/RC16.md)

## 2.3.0-rc15 · Professional Workshop Edition

- Native Qt-Werkstatt, geschützter Berichtimport, Messvergleich und PDF-/JSON-Auszüge.
- Verbindungsassistent mit lokalen Gerätehinweisen, Abbruch und maskengeprüften Einzelmessungen. Keine Hardwarefreigabe.
- Getrenntes Benutzer-Setup mit Paketprüfung und Deinstallation. Temporäre Windows-Testpakete nach erfolgreicher Prüfung.
- Windows-Regression für das ECU-Dateifenster und den Update-Testpfad stabilisiert. RC14 bleibt separat erhalten.

# Änderungen

## 2.3.0-rc14 · Diagnose und CarPlay-Prüfung

- Eigenständig nutzbare HTML-Datei sowie Einbindung in den bisherigen Qt-Desktop. Die Modellauswahl wird als öffentlicher Index übergeben.
- Lokale Berichte, OBD-Fehlerhinweise, einzelne serielle Leseabfragen mit festen Kommandos, Adapterauswahl und Messkurvenvergleich.
- Getrennte Headunit-Prüfung, aktuelle Evo-ID4-Referenzen und erste Swift-Quelldateien für ein Widget mit datierten Importwerten. Kein Apple-Build.
- [Testbericht, Grenzen und Quellen](docs/RC14.md). Keine signierte Windows-Auslieferung oder Fahrzeugprogrammierung.

## 2.3.0-rc13 · KM Fahrzeug-Toolkit

**Developer Beta · Quellcode.** Das bestehende Projekt öffnet jetzt das herstellerübergreifende Modellverzeichnis. Repository, Windows-Paketkennung und persönliche Bestände bleiben erhalten.

- 142 Marken, 2.377 unterschiedliche Marken-/Modellpaare, 4.642 Generationseinträge und freie Eingabe. [Datenstand, Lizenz und Testdaten](docs/RC13.md).
- Neun Verweise auf die bisherigen 16 ECU-Katalogeinträge. Modellangaben bleiben im Dateibericht ungeprüft. Keine automatische ECU- oder Fahrzeugzuordnung.
- Lokale Auswertung von acht OBD-II-Messgrößen aus einzelnen Antworten. Keine neuen Fahrzeugabfragen.
- Linux mit Qt, Desktop-Start und 41 gezielten Tests bestanden. Komplette Regression, Windows-Installation, Hardware und Signatur bleiben offen. Keine Binärveröffentlichung.

The desktop opens on a multi-make index. Existing BMW tools are retained. The new offline Mode 01 decoder does not make additional vehicle requests.

## 2.3.0-rc12 · Community Developer Beta

**Source only.** The Windows installer and portable build remain private. The stable update channel excludes this preview.

- RC8–RC10 introduced the guided ECU catalogue, personal CSV/JSON imports, connection selection and manual GitHub release checks.
- RC11 added an experimental single-target BMW ENET VIN comparison and EdiabasTest text import. Vehicle validation remains open.
- RC12 adds local head unit package review and offline report views for injection, boost and DPF. No vehicle write, CarPlay activation, flash or native payload.
- Public preparation adjusts table contrast, documentation, test identifiers and the Windows CMS test executable path. It retains the existing file-specific licensing terms.

**Prüfstand der Software** · Linux-Quelltest mit Qt 6.8.3 und Python 3.12. 179 Tests bestanden, drei Windows-Prüfungen übersprungen. Die private Windows-Basis bestand 177 von 182 Tests, fünf wurden übersprungen. Zwei zusätzliche Läufe mit gepackten Modulen hingen im älteren ECU-Dateidialog. Zwei Wiederholungen bestanden jeweils 70 von 72 Prüfungen, zwei wurden übersprungen. Ursache offen. Die öffentliche Fassung ist nicht auf einem unabhängigen Windows-System abgenommen.

Please report reproducible issues using synthetic data via [GitHub Issues](https://github.com/melihtk/km-bmw-toolkit/issues/new/choose). Keep the vehicle disconnected. No real logs, VINs, firmware or customer data.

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
