# RC15 · Bedienung und Grenzen

[Windows, Adapter, Messwerte, Berichte und Deinstallation](RC15.md) · [Online-Handbuch](https://github.com/melihtk/km-bmw-toolkit/blob/rc15/docs/RC15.md)

[Start und Tests](README.md#windows) · [ECU-Dateien](docs/ECU-Dateien.md) · [Kompatibilität](docs/RC10.md)

Der Start ist offline. Unter **Werkzeuge** findest du Dateivergleich, Diagnoseberichte und die erweiterte SVT-/TAL-Prüfung. Ein Katalogeintrag identifiziert kein angeschlossenes Gerät. **iDrive-Apps** prüft lokale Angaben und Berichte. [Formate und Grenzen](docs/RC12.md)

Die Community-Beta ist für lokale Tests mit synthetischen Eingaben vorgesehen. Die serielle Schnittstelle unterstützt nach Bestätigung einzelne ELM327-Anfragen zu unterstützten Messwerten, gespeicherten Fehlern und Identifikation. Die lokale Portliste beweist keine Verbindung. Der [ENET-Abgleich](docs/RC11.md) ist experimentell. Keine Fahrzeugfreigabe oder automatische Inventur. Die GitHub-Prüfung startet manuell und installiert ohne vertrauenswürdige Signatur nichts.

## Inventur

Das Format `km.inventory/1` nimmt eigene UTF-8-JSON-Berichte bis 1 MiB mit series, units und options entgegen. Jede Einheit benötigt series, address, ecu, hardware, software und source. Für dokumentierte Komfortoptionen müssen Domäne und Hardware-/Softwarestand zusammenpassen. Der Vergleich ändert keine Fahrzeugdaten.

## Daten und Rückweg

Eigene Berichte und Referenzen können personenbezogene Informationen enthalten. Lokal sichern und niemals öffentlich anhängen. Zum Versionswechsel die App schließen und die bisherige Umgebung separat starten. Profil- und Datenordner erhalten.
