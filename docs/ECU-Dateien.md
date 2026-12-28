# RC7 · Lokale ECU-Dateien und Kalibrierungsakte

Im Desktop unter **Werkzeuge → ECU-Dateien** arbeiten. Nur eigene oder autorisierte Dateien aus lokalen, nicht synchronisierten Ordnern wählen. Keine privaten Daten in Git oder an Anbieter übertragen. Die ECU-Werkzeuge verwenden keine Netzwerkdienste. Die separate manuelle Versionsprüfung im Hauptfenster bleibt verfügbar.

## Dateien untersuchen

1. Original und optional Vergleich wählen, 1 Byte bis 256 MiB je Datei. Die Rollen weist der Anwender zu. Der Dateityp wird nicht als echte OEM-Software bestätigt.
2. **Dateien prüfen** berechnet SHA-256 und Größe. Der Vergleich zählt alle Positionen, an denen die Bytes voneinander abweichen, und weist überstehende Daten gesondert aus. Ein verschobener Datenblock kann viele Abweichungen erzeugen. Es gibt keine logische Ausrichtung von Kennfeldern.
3. **Hex / Suche** zeigt ab dem angegebenen Hex-Offset höchstens 256 Bytes. Nicht druckbare Zeichen erscheinen als Punkte. Die optionale ASCII- oder Hex-Suche beginnt immer bei Byte 0. Sie zeigt höchstens 64 Treffer, einschließlich überlappender Muster. Das Suchmuster darf bis zu 64 Bytes lang sein. Für einen Treffer dessen Offset eintragen, dann erneut anzeigen. Zum positionsgleichen Vergleich zwischen Original und Vergleich wechseln und denselben Offset eingeben.
4. **Ergebnis** zeigt Gesamtzahlen und maximal 128 zusammenhängende Abweichungsbereiche. In der Ansicht sind beide Grenzen inklusive. Im JSON sind start und end_exclusive dezimale Bytepositionen mit exklusivem Ende. ranges_truncated kennzeichnet die Begrenzung. Der zusätzliche Rest einer längeren Datei steht unter tail.
5. **Kopien lokal sichern** erzeugt einen neuen Unterordner mit original.bin, optional comparison.bin und report.json. Die Bytekopien werden auf SHA-256 und Größe geprüft. Kein Überschreiben des Originals. Die Berichte enthalten keine Quellpfade oder Hexauszüge. Angaben in Textfeldern werden übernommen. Dateien und Datenbank bleiben unverschlüsselt.

## Persönlicher Referenzkatalog

Eine geprüfte Original- oder Vergleichsdatei auswählen. ECU, HW, SW und Nachweisquelle eintragen und **Als Referenz speichern** anklicken. Bei neuer manueller Eingabe zuvor erneut prüfen. Vor der Registrierung sicherstellen, dass alle vier Angaben für genau diese Datei gelten. RC7 hinterlegt eine Zuordnung pro SHA-256 in SQLite, Schema 1. Ein vorhandener Hash wird nicht überschrieben. Die Datenbank enthält Metadaten und keine Binärkopien. Sie liegt unter dem lokalen Qt-Datenpfad GenericDataLocation in KM/BMW-Toolkit/ecu-references-v1.sqlite3.

Nur die Übereinstimmung von SHA-256 und Größe führt zu einem Dateitreffer. Die zusätzliche manuelle Übereinstimmung ist true nur bei identischen ECU-, HW- und SW-Angaben, false bei Widerspruch und null bei unvollständigen Angaben ohne Widerspruch. Der Katalog beginnt leer. Die Anwendung liest keine ECU-Kennung aus unbekannten Dateiformaten. Sie bestätigt weder die Referenzquelle noch die Eignung für das Fahrzeug. Leeren verwirft die Auswahl, nicht die Datenbank. Für eine lokale Sicherung die Anwendung schließen und die Datenbank separat sichern.

## Motor und Getriebe

Für **Akte anlegen** beide Dateien sowie ECU, HW und SW eingeben und prüfen. Die Angaben beziehen sich auf das dokumentierte Zielsteuergerät. Abweichende Referenzdaten bleiben je Datei sichtbar. Bei Widerspruch keine Freigabe ableiten. Dateiquellen sind Pflicht. Optional kW und Nm als Vorher/Nachher-Paar samt Messprotokoll erfassen. Die Werte stammen vom Nutzer. Der Status „Abnahme laut Beleg“ verlangt eine Referenz. Die App prüft den Beleg nicht selbst.

Nach OK direkt **JSON exportieren** oder **Kopien lokal sichern**. Die Akte liegt bis zum Export nur im Arbeitsspeicher. Erneutes Prüfen, Ändern der Eingaben, Leeren oder Schließen kann sie verwerfen. Das Schema km.ecu.files/2 bindet die Akte an beide gemessenen Hashes. Ein exportierter Bericht dient der Dokumentation. Eine Bearbeitung älterer Akten ist noch nicht enthalten.

## Diagnosebericht importieren

In der Akte einen eigenen UTF-8-JSON-Bericht bis 64 KiB laden. Das Schema km.diagnostics/1 wird ausschließlich lokal ausgewertet. source und measured_at sind manuell belegte Angaben. readings enthält nur tatsächlich dokumentierte Kanäle. Jeder Kanal hat unit und value.

| Schlüssel | unit | value |
|---|---|---|
| dpf_pressure | mbar | Differenzdruck als Zahl |
| exhaust_temperature | °C | Temperatur als Zahl |
| regeneration | status | Zustand als Text |
| dpf_faults, egr_faults, scr_faults | codes | jeweilige Liste von Fehlertexten oder Fehlercodes |

Mindestens ein Kanal ist erforderlich. Keine fehlenden Kanäle ergänzen. Fehlende Daten bedeuten keinen fehlerfreien Zustand. Quellbericht separat aufbewahren. Im Export erscheinen sein SHA-256 und die importierten Werte. Die App prüft das Format, nicht die Richtigkeit oder den Fahrzeugbezug. Keine dieser Angaben stammt aus einer aktiven Abgasdiagnose. Der bisherige OBD-Leseweg bleibt auf unterstützte Drehzahl, Geschwindigkeit und Kühlmitteltemperatur begrenzt.

## Grenzen und nächste Stufe

Für echte Motor- oder TCU-Kennfeldanalyse werden pro exakter Steuergeräte- und Softwarevariante rechtmäßig verfügbare, validierte Definitionen mit Adressraum, Achsen, Skalierungen, Einheiten und Vergleichsdaten benötigt. Eine SHA-256-Prüfung bestätigt weder die ECU-interne Prüfsumme noch eine Herstellersignatur. Für deren Prüfung wären spezifizierte Verfahren, lizenzierte Werkzeuge und bekannte korrekte Testvektoren erforderlich.

Eine reale Stage- oder Getriebeabstimmung setzt fachliche Prüfung des konkreten Antriebs, Belastungs- und Temperaturgrenzen, validierte Prüfstandsmessungen, gesicherte Wiederherstellung und gegebenenfalls Gutachten sowie Änderungsabnahme voraus. Vor Nutzung im Straßenverkehr die Auswirkungen auf Betriebserlaubnis und Zulassung klären. Orientierung bieten [§ 19 StVZO](https://www.gesetze-im-internet.de/stvzo_2012/__19.html) und [TÜV NORD zu Chiptuning](https://www.tuev-nord.de/de/wissen/ratgeber-und-tipps-mobilitaet/chip-tuning/). Keine automatische Interpretation der Dateien als Kennfeld. Keine Änderung von Daten, Fahrzeugprogrammierung, Fehlerunterdrückung oder Regenerationsanforderung.
