# KM BMW Toolkit 2.3.0-rc4 · Kundenmodus

Quellvorschau. Angaben zu Setup und Entfernung gelten nur für interne Windows-Tests.
## Diagnose
Kein automatischer Zugriff beim Start. Ausschließlich ausdrücklich bestätigte ELM327-COM-Schnittstelle, korrekt vorkonfiguriert, nur stationär und mit fachkundiger Aufsicht. Keine beliebigen COM-Ports probieren. Windows PowerShell und .NET müssen verfügbar sein. Keine Adapterfreigabe bisher. Das System schließt den Port nach der Einzelabfrage. Ein ATI-Text ist kein Echtheitsnachweis. Unterstützt nur eindeutige Einzelantworten ohne Header. Es fragt den Mode-01-Support ab und berücksichtigt Drehzahl, Kühlmittel und Tempo nur bei gesetztem Unterstützungsbit. Keine Codierung oder Stellgliedtests. Keine automatische BMW-Steuergeräteerkennung. K+DCAN, ENET und EDIABAS sind keine ELM327-Schnittstellen.
## Inventur
Nur eigene autorisierte UTF-8-JSON-Berichte bis 1 MiB. Felder schema (km.inventory/1), series, units (Liste), options (Liste). Je Eintrag sind series, address, ecu, hardware, software und source als exakte Texte erforderlich. Keine Seriennummern oder Kundendaten nötig. Eine Komfortoption erfordert in beiden Einträgen domain comfort_alarm, am Gerät lock_ack (on oder off) und in der Option feature lock_ack sowie comparison (on oder off). Quellen und Zuordnungen unabhängig prüfen. Das Werkzeug zeigt nur einen dokumentierten Vergleich. Es erzeugt keine Codes, verändert keine Daten und bestätigt keine Hardware.
## Entfernung
Portable Ausgabe schließen und eigenen entpackten Ordner nach Sicherung persönlicher Exporte entfernen. RC2 bleibt separat. Bei installierter RC4 ausschließlich die eigene RC4-Verknüpfung und den separaten Versionsordner 2.3.0-rc4 entfernen. Keine Elternordner löschen.
