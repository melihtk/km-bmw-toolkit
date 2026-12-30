# RC19.1 · Bedienung und Grenzen

**Startseite** · Wähle direkt **F22 · I-Stufe & WLAN**, **BMW · Steuergeräte & Fehler** oder **OBD-II lesen**. „Ethernet bereit“ zeigt nur den Anschluss. Die Anzeige „Verbunden“ setzt eine erfolgreiche FIN-Prüfung während der ENET-Messung voraus. Danach wird die Verbindung geschlossen. Über **Ergebnis öffnen** siehst du das letzte Ergebnis mit Uhrzeit. **Zurücksetzen** verwirft es.

**Verbindung wählen → BMW ENET → Steuergeräte & Fehler** · [Anleitung](https://github.com/melihtk/km-bmw-toolkit/blob/rc19/docs/RC19.md). Nur lesend und noch ohne Fahrzeugabnahme.

**Verbindung wählen → BMW ENET → F22 · I-Stufe & WLAN** · [Anleitung](https://github.com/melihtk/km-bmw-toolkit/blob/rc18/docs/RC18.md). Nur eine ausdrücklich bestätigte Einzelmessung. Kein Antennentest und keine Freigabe für ID6 oder CarPlay.

[KM Drive, Messungen und Grenzen](RC17.md) · [Online-Handbuch](https://github.com/melihtk/km-bmw-toolkit/blob/rc17/docs/RC17.md)

[Start und Tests](README.md#windows) · [ECU-Dateien](docs/ECU-Dateien.md) · [Kompatibilität](docs/RC10.md)

Der Start ist offline. Unter **Werkzeuge** findest du Dateivergleich, Diagnoseberichte und die erweiterte SVT-/TAL-Prüfung. Ein Katalogeintrag identifiziert kein angeschlossenes Gerät. **iDrive-Apps** prüft lokale Angaben und Berichte. [Formate und Grenzen](docs/RC12.md)

Die Community-Beta ist für lokale Tests mit synthetischen Eingaben vorgesehen. Die serielle Schnittstelle unterstützt nach Bestätigung einzelne ELM327-Anfragen zu unterstützten Messwerten, gespeicherten Fehlern und Identifikation. Die lokale Portliste beweist keine Verbindung. Der [ENET-Abgleich](docs/RC11.md) ist experimentell. Keine Fahrzeugfreigabe oder automatische Inventur. Die GitHub-Prüfung startet manuell und installiert ohne vertrauenswürdige Signatur nichts.

**Werkstatt → Fahrzeugakte** speichert auf Wunsch bereinigte Berichtsauszüge und vergleicht zwei Messungen. Vor einem Versionswechsel unter **Werkzeuge → Lokale Daten sichern und wiederherstellen** die Profildaten sichern. Berichte und Originaldateien außerhalb des Profils separat aufbewahren.

**Werkstatt → KM Drive** zeigt ausschließlich vorliegende Messungen. Kein Live-Dashboard auf einer Headunit. [Bisherige Setup-Anleitung](RC16.md)

## Inventur

Das Format `km.inventory/1` nimmt eigene UTF-8-JSON-Berichte bis 1 MiB mit series, units und options entgegen. Jede Einheit benötigt series, address, ecu, hardware, software und source. Für dokumentierte Komfortoptionen müssen Domäne und Hardware-/Softwarestand zusammenpassen. Der Vergleich ändert keine Fahrzeugdaten.

## Daten und Rückweg

Eigene Berichte und Referenzen können personenbezogene Informationen enthalten. Lokal sichern und niemals öffentlich anhängen. Zum Versionswechsel die App schließen und die bisherige Umgebung separat starten. Profil- und Datenordner erhalten.
