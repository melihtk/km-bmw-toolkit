# KM Diag — was jetzt im Toolkit steckt

Alle Funktionen sind **rein lesend**. Das Toolkit schreibt nichts ins Fahrzeug,
flasht nichts und deaktiviert keine Abgasreinigung. Erreichbar über den Knopf
**„Diagnose lesen"** im Hauptfenster.

## Live auslesen
- **KM Car Info** (Auswahl „KM Car Info" im Diagnose-Fenster): liest im Stand per
  ELM327 die Standard-OBD-Werte Motorlast, Kühlmittel, Saugrohrdruck, Drehzahl,
  Tempo, Ansauglufttemperatur, Luftmasse, Drosselklappe — und, sofern das Auto
  sie bereitstellt, Steuergerätespannung, Öltemperatur und Kraftstoffrate.
- **ECO / Verbrauch**: aus Kraftstoffrate + Tempo wird L/100 km berechnet. Zeile
  erscheint nur, wenn das Fahrzeug die Kraftstoffrate (OBD 015E) liefert.
- Code: `kmtoolkit/car_info.py` (getestet).

## Fehler lesen und verstehen
- **Gespeicherte OBD-Fehler** (Auswahl „Gespeicherte OBD-Fehler lesen"): liest
  Mode 03 und erklärt jeden Code aus der KM-Fehlerdatenbank (Bedeutung, mögliche
  Ursachen, Prüfschritte).
- **Fehlercode nachschlagen** (Knopf): Erklärung zu einem eingetippten Code,
  komplett offline, ohne Fahrzeug.
- KM-Fehlerdatenbank: aktuell **52 Codes** (diesel-relevant + häufige). Unbekannte
  Codes werden ehrlich als „kein KM-Eintrag" gekennzeichnet — nie erfunden.
- Code: `kmtoolkit/dtc_reference.py` (getestet).

## DPF-Beobachtungen (ohne Zusatzgerät)
- **DPF-Beobachtungen** (Knopf): die Werte, die die Head-Unit anzeigt (Rußmasse,
  Asche, Differenzdruck, Abgastemperatur, Strecke seit Regeneration, Anzahl
  Regenerationen, Ölverdünnung), per Hand eintragen. Jede Beobachtung ist datiert
  und als „Head-Unit-Anzeige" gekennzeichnet; Rußmasse-Verlauf wird gezeigt;
  Speichern/Öffnen als KM-DPF-Log (JSON).
- Code: `kmtoolkit/dpf_log.py` + Oberfläche `kmtoolkit/dpf_panel.py` (Logik getestet).

## Vorbereitet (noch nicht am Auto validiert)
- **DPF-Live über BMW-UDS**: `kmtoolkit/uds.py` baut/parst Service 0x22 (nur lesen)
  samt ISO-14229-Fehlercodes und DID-Register. Die DPF-Kennungen sind **leer**,
  bis sie am Fahrzeug mitgeschnitten und geprüft sind — keine geratenen DIDs.
  Ablauf: `docs/KM-DPF-Capture.md`.

## Ehrliche Grenzen
- Die **Qt-Oberfläche** wird auf Windows getestet; in der Cloud-Bauumgebung läuft
  kein PySide6. Die reine Lese-/Rechen-/Erklär-Logik ist mit Tests abgedeckt.
- Live-Werte hängen davon ab, welche PIDs/Signale dein Fahrzeug tatsächlich
  bereitstellt. Fehlt etwas, zeigt KM „nicht lesbar" statt eines erfundenen Werts.
