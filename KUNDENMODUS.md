# KM BMW Toolkit 2.3.0-rc7 · Kundenmodus

Quellvorschau. Angaben zu Setup und Entfernung gelten nur für interne Windows-Tests.
## ECU-Dateien

[Lokale Prüfung und Sicherung](docs/ECU-Dateien.md) · keine API verbunden.

## Diagnose

1. „Diagnose lesen“ öffnen. „Ports aktualisieren“ liest die Windows-Portliste lokal. Das Vorhandensein eines Ports identifiziert kein Gerät.
2. Bestätigten COM-Port und dokumentierte Baudrate auswählen. Die Bestätigung gilt für genau einen Vorgang.
3. „Nur Adapter prüfen“ fragt ausschließlich ATI ab und schließt die Schnittstelle. Das Ergebnis bestätigt keine Fahrzeugverbindung.
4. „Einmal lesen“ prüft die Kennung erneut, fragt 0100 ab und liest nur unterstützte PIDs 0105, 010C und 010D. Die Werte stammen aus aufeinanderfolgenden Einzelabfragen. Mehrdeutige oder unvollständige Antworten führen zum Abbruch.
5. Nach erfolgreicher Messung eine neue JSON-Datei wählen. Der Bericht km.obd.snapshot/1 enthält UTC-Zeit, Adapterantwort, 0100-Maske, Einheiten und Werte. Nicht unterstützte Werte bleiben null. Der Bericht ist kein Steuergeräteinventar. Die Schnittstelle bleibt nach dem Vorgang geschlossen.

Die serielle Strecke von RC5 ist noch nicht an Hardware abgenommen. Die Tests verwenden ausschließlich kontrollierte Antworten.

Kein automatischer Zugriff beim Start. Ausschließlich ausdrücklich bestätigte ELM327-COM-Schnittstelle, korrekt vorkonfiguriert, nur stationär und mit fachkundiger Aufsicht. Keine beliebigen COM-Ports probieren. Windows PowerShell und .NET müssen verfügbar sein. Keine Adapterfreigabe bisher. Das System schließt den Port nach der Einzelabfrage. Ein ATI-Text ist kein Echtheitsnachweis. Unterstützt nur eindeutige Einzelantworten ohne Header. Es fragt den Mode-01-Support ab und berücksichtigt Drehzahl, Kühlmittel und Tempo nur bei gesetztem Unterstützungsbit. Keine Codierung oder Stellgliedtests. Keine automatische BMW-Steuergeräteerkennung. K+DCAN, ENET und EDIABAS sind keine ELM327-Schnittstellen.
## Inventur
Nur eigene autorisierte UTF-8-JSON-Berichte bis 1 MiB. Felder schema (km.inventory/1), series, units (Liste), options (Liste). Je Eintrag sind series, address, ecu, hardware, software und source als exakte Texte erforderlich. Keine Seriennummern oder Kundendaten nötig. Eine Komfortoption erfordert in beiden Einträgen domain comfort_alarm, am Gerät lock_ack (on oder off) und in der Option feature lock_ack sowie comparison (on oder off). Quellen und Zuordnungen unabhängig prüfen. Das Werkzeug zeigt nur einen dokumentierten Vergleich. Es erzeugt keine Codes, verändert keine Daten und bestätigt keine Hardware.
## Entfernung
Portable Ausgabe schließen und eigenen entpackten Ordner nach Sicherung persönlicher Exporte entfernen. RC4 bleibt separat. Bei installierter RC7 ausschließlich die eigene RC7-Verknüpfung und den separaten Versionsordner 2.3.0-rc7 entfernen. Keine Elternordner löschen.
