# KM-Diag · Roadmap

Ziel: ein großes, professionelles KM-Diagnose- und Community-Ökosystem — **nur lesend/erklärend**, auf dem bestehenden Fundament des KM BMW Toolkits (keine Fahrzeug-Writes, keine Fremdinstaller, keine Flash-Funktion).

Diese Roadmap ist bewusst in zwei Teile geteilt: was gebaut wird, und was **nicht** gebaut wird und warum. Der zweite Teil ist kein technisches Limit, sondern Rechts- und Sicherheitsgrenze — er schützt KM MOTOREN.

---

## In Scope — das bauen wir

### Phase 1 · Auslesen (Grundlage)
- **Car Info (live, lesend):** Drehzahl, Tempo, Kühlmittel-, Öl-, Ansauglufttemperatur, Motorlast, Drosselklappe, Luftmasse, Saugrohrdruck, Steuergerätespannung. Über ELM327, Einzel-Snapshot wie `diagnosis.py` („nur im Stand"). → `kmtoolkit/car_info.py` (fertig, getestet)
- **ECO / Verbrauch:** Kraftstoffrate (OBD-II 01 5E, sofern das Fahrzeug sie bereitstellt) und momentaner Verbrauch in L/100 km aus Rate + Tempo. → `car_info.py` (fertig, getestet)
- **DPF-Monitor (lesend):** Rußmasse, Differenzdruck, Regenerationsstatus/-historie. Standard-OBD liefert das nur begrenzt; die vollständigen Werte sind BMW-spezifische UDS-DIDs (Mode 22) und müssen mit **echten Captures vom Fahrzeug** validiert werden — keine geratenen DIDs. → **Fundament fertig:** `kmtoolkit/uds.py` (Service 0x22 bauen/parsen, ISO-14229-NRC-Tabelle, Standard-DIDs, DID-Register, getestet) + Mitschnitt-Anleitung `docs/KM-DPF-Capture.md`. `DPF_SIGNALS` ist leer, bis Captures validiert sind.

### Phase 2 · Fehler verstehen
- **Fehler auslesen:** gespeicherte OBD-Codes (Mode 03), vorhanden über `obd_info.py`. Später: pending (07), permanent (0A).
- **KM-Fehlerdatenbank:** zu jedem Code Bedeutung, mögliche Ursachen und konkrete Prüfschritte. → `kmtoolkit/dtc_reference.py` (Start gesetzt, getestet)
- **Fehler löschen (optional, Mode 04):** technisch möglich, aber ein Schreibzugriff. Mit klarer Warnung: löscht nur den Speicher, repariert nichts, nicht zum Verstecken vor der AU. Standardmäßig aus.

### Phase 3 · Community & Server
- **KM-Community (Discord/Forum):** Nutzer besprechen Codes, suchen Hilfe. KM-Bot beantwortet Codes aus der Fehlerdatenbank.
- **Server/Backend:** Fehlerdatenbank, Community-Beiträge, gespeicherte Messungen. DSGVO-konform, keine personenbezogenen Fahrzeugdaten ohne Einwilligung.

### Architektur
Getrennte Apps wie beim Vorbild-Projekt (eine für CarPlay, eine für Apps) sind sauber:
- **KM Diag** — Auslesen + Fehlerdatenbank (Desktop, dieses Repo)
- **KM Community** — Discord/Forum + Bot
- **KM Backend** — Server/API für Datenbank und Beiträge

---

## Out of Scope — das bauen wir nicht (und warum)

- **DPF löschen/deaktivieren, AGR/EGR deaktivieren:** Abschalteinrichtungen. In DE/EU illegal (strafbar nach EG-FGV), Fahrzeug verliert die Betriebserlaubnis, Versicherungsschutz entfällt, Strafverfahren für den Betrieb. Wird nicht gebaut — unabhängig davon, welche Daten kursieren.
- **Stage-Flashen / ECU-Remap aus eigenem Tool:** Schreibt in die Motorsteuerung. Legal nur mit Teilegutachten/TÜV-Abnahme und validierten Prüfstandsdaten, nicht aus einem selbstgebauten Flasher (Brick-Gefahr). Wird nicht gebaut.
- **Getriebesoftware flashen (xHP/8HP):** Umgeht ein fremdes Bezahlprodukt, TCU-Brick-Gefahr. Wird nicht gebaut; dafür gibt es xHPs eigenes, lizenziertes Tool.

Diagnose-Codes rund um DPF/AGR **erklären** (zum Reparieren) ist erlaubt und Teil der Fehlerdatenbank — das **Deaktivieren** ist es nicht.
