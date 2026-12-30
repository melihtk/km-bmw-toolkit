# KM DPF-Monitor — DID-Mitschnitt und Validierung

Ziel: echte Dieselpartikelfilter-Werte über **UDS Service 0x22** (ReadDataByIdentifier)
lesen und anzeigen — **mit validierten Kennungen, ohne geratene DIDs**. Jede DID und
jede Formel wird am Fahrzeug gegen einen bekannten Ist-Wert geprüft, bevor sie in
`kmtoolkit/uds.py` (`DPF_SIGNALS`) eingetragen wird.

Fahrzeug: BMW F22 220d xDrive, Motor B47, DDE EDC17C50.

## Sicherheit (nicht verhandelbar)
- **Nur lesen.** Ausschließlich Service `0x22`. Optional `10 03` (erweiterte Sitzung) —
  das ist reversibel und schreibt nichts.
- **Niemals** Security-Access oder Schreiben: keine `27`, `2E`, `31` (Routine), `14`
  (Fehler löschen), keine Regeneration auslösen, nichts zurücksetzen.
- Bei negativer Antwort `7F 22 33` (Zugriff verweigert) oder `7F 22 22` (Bedingungen
  nicht erfüllt): **stoppen**, nicht mit Security-Access weitermachen.
- Nur im **Stand**. DPF-Werte sind erst bei **warmem Motor** plausibel.

## Schritt 0 — Pfad mit der VIN bestätigen
Bevor wir unbekannte DIDs anfassen, prüfen wir, dass der UDS-Weg zum DDE überhaupt
funktioniert, mit einer **standardisierten** Kennung:

- Request: `22 F1 90`  (VIN, ISO-14229-Standard-DID)
- Erwartete Antwort: `62 F1 90` + 17 ASCII-Bytes = deine VIN.

Klappt das und ergibt die richtige VIN deines F22, ist der Weg bestätigt.
(Weitere sichere Standard-DIDs zum Üben: `22 F1 8C` Steuergeräte-Seriennummer,
`22 F1 95` Lieferanten-Software-Version.)

## Schritt 1 — DPF-Kandidaten mitschneiden
Wir wollen u. a.: berechnete Rußmasse, gemessene Rußmasse, Aschemasse,
Differenzdruck, Abgastemperatur vor/nach DPF, Strecke seit letzter Regeneration,
Anzahl Regenerationen, Ölverdünnung.

**Die DID rate ich nicht.** Du beschaffst sie aus einer vertrauenswürdigen Quelle —
deinem vorhandenen BMW-Diagnosetool, das diese Werte bereits anzeigt (dort ist oft die
Request-Kennung sichtbar), oder einem DDE-spezifischen Label-/ODX-Bestand. Für jeden
Wert schneidest du mit:

1. die **exakten Request-Bytes** (z. B. `22 1A B3`),
2. die **vollständige Rohantwort** in Hex (Mehrframe komplett kopieren),
3. den **echten Ist-Wert**, den dein vertrauenswürdiges Tool im selben Moment anzeigt,
   mit Einheit (die „Ground Truth").

Aus (2) + (3) leiten wir Offset, Länge, Faktor und Offsetwert ab — nie geraten.

## Schritt 2 — an mich schicken
Schick mir die Tabelle. Ich trage die validierten Signale in `uds.DPF_SIGNALS` ein,
und wir prüfen die Dekodierung gegen deine Ist-Werte, bevor etwas als „fertig" gilt.

| Größe                  | Request (Hex) | Rohantwort (Hex)            | Ist-Wert + Einheit |
|------------------------|---------------|-----------------------------|--------------------|
| VIN (Pfadtest)         | `22 F1 90`    | `62 F1 90 …`                | (deine VIN)        |
| Rußmasse berechnet     | `22 __ __`    | `62 __ __ …`                | z. B. 18 g         |
| Aschemasse             | `22 __ __`    | `62 __ __ …`                | z. B. 42 g         |
| Differenzdruck         | `22 __ __`    | `62 __ __ …`                | z. B. 12 hPa       |
| Abgastemp. vor DPF     | `22 __ __`    | `62 __ __ …`                | z. B. 230 °C       |
| km seit Regeneration   | `22 __ __`    | `62 __ __ …`                | z. B. 120 km       |
| Anzahl Regenerationen  | `22 __ __`    | `62 __ __ …`                | z. B. 340          |

## Was KM nicht tut
KM löst keine Regeneration aus, schreibt nichts ins DDE und setzt nichts zurück. Der
DPF-Monitor ist eine reine Leseanzeige. Fehlt eine validierte DID, zeigt KM ehrlich
„noch keine validierten DPF-Kennungen hinterlegt" — niemals einen erfundenen Wert.
