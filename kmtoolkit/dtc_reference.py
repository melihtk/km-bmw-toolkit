"""Offline KM fault-code reference: meaning, likely causes and checks per OBD DTC.

Read and explain only. Nothing here reads from, writes to, or deactivates
anything on a vehicle. Entries are diagnostic guidance for repair — explaining a
DPF or EGR fault helps fix it; this module never disables an emission control.
"""
import re

SYSTEMS = {"P": "Antrieb", "C": "Fahrwerk", "B": "Karosserie", "U": "Netzwerk"}

# code: (title, causes, checks). Focused on BMW diesel-relevant and common codes.
CODES = {
    "P0087": ("Kraftstoff-/Raildruck zu niedrig",
              ("Kraftstofffilter verstopft", "Hochdruckpumpe schwach",
               "Druckregel-/Mengenventil defekt", "Leckage / hohe Injektor-Rücklaufmenge"),
              ("Raildruck Ist gegen Soll vergleichen", "Kraftstofffilter prüfen/erneuern",
               "Injektor-Rücklaufmengen messen", "Hochdruckpumpe und Ventile prüfen")),
    "P0088": ("Kraftstoff-/Raildruck zu hoch",
              ("Druckregelventil defekt oder klemmt", "Raildrucksensor liefert falschen Wert"),
              ("Druckregelventil prüfen", "Raildrucksensor gegen Referenz prüfen")),
    "P0101": ("Luftmassenmesser Signal unplausibel",
              ("Luftmassenmesser verschmutzt/defekt", "Ansaugleck nach dem LMM",
               "Luftfilter stark verschmutzt"),
              ("Luftmasse Ist (mg/Hub) gegen Soll prüfen", "Ansaugstrecke auf Lecks prüfen",
               "Luftfilter kontrollieren")),
    "P0128": ("Kühlmittel erreicht Betriebstemperatur zu langsam",
              ("Thermostat öffnet zu früh / hängt offen", "Kühlmitteltemperatursensor defekt"),
              ("Thermostat prüfen", "Temperaturverlauf gegen Sensor plausibilisieren")),
    "P0234": ("Ladedruck zu hoch (Overboost)",
              ("VTG-Leitschaufeln/Steller klemmen", "Unterdruckdose/Ansteuerung defekt",
               "Ladedrucksensor liefert falschen Wert"),
              ("Ladedruck Ist gegen Soll prüfen", "VTG-Beweglichkeit und Unterdruck prüfen",
               "Ladedrucksensor kontrollieren")),
    "P0299": ("Ladedruck zu niedrig (Underboost)",
              ("Leck in der Ladeluftstrecke/Schläuche", "VTG-Steller festsitzend",
               "Unterdruckleitung undicht", "Turbolader verschlissen"),
              ("Ladeluftstrecke auf Lecks prüfen", "VTG-Steller und Unterdruck prüfen",
               "Ladedruck Ist/Soll beobachten")),
    "P0401": ("Abgasrückführung zu geringe Menge",
              ("AGR-Ventil/-Kühler verkokt", "AGR-Steller defekt",
               "Unterdruck-/Ansteuerleitung undicht", "AGR-Kanäle verstopft"),
              ("AGR-Ventil auf Verkokung/Beweglichkeit prüfen", "Ansteuerung des Stellers prüfen",
               "AGR-Rate Ist gegen Soll vergleichen")),
    "P0402": ("Abgasrückführung zu große Menge",
              ("AGR-Ventil klemmt offen", "AGR-Ansteuerung fehlerhaft"),
              ("AGR-Ventil auf Klemmen prüfen", "Ansteuerung und Istwert prüfen")),
    "P0403": ("Abgasrückführung Steuerstromkreis",
              ("Elektrischer Fehler am AGR-Steller", "Verkabelung/Stecker defekt"),
              ("Stecker, Kabel und Widerstand des Stellers prüfen", "Ansteuerung messen")),
    "P046C": ("AGR-Positionssensor unplausibel",
              ("Positionssensor im AGR-Steller defekt", "Verkokung behindert Position"),
              ("Positionsrückmeldung prüfen", "AGR-Steller auf Beweglichkeit prüfen")),
    "P0470": ("Abgasdrucksensor unplausibel",
              ("Abgasgegendrucksensor/-leitung defekt oder zu", "Verkabelung"),
              ("Sensor und Druckleitung prüfen", "Signal gegen Referenz plausibilisieren")),
    "P0670": ("Glühkerzen-Steuerstromkreis",
              ("Glühzeitsteuergerät defekt", "Verkabelung"),
              ("Glühsteuergerät und Verkabelung prüfen", "Ansteuerung messen")),
    "P0671": ("Glühkerze Zylinder 1 Stromkreis",
              ("Glühkerze Zyl. 1 defekt", "Zuleitung unterbrochen"),
              ("Glühkerze Zyl. 1 Widerstand messen", "Zuleitung prüfen")),
    "P2002": ("Dieselpartikelfilter Wirkungsgrad unter Grenzwert",
              ("DPF gealtert/beschädigt", "Differenzdrucksensor/-schläuche defekt",
               "Unvollständige Regeneration (viel Kurzstrecke)"),
              ("Differenzdrucksensor und Schläuche prüfen", "Rußbeladung und Regenerationshistorie prüfen",
               "DPF-Zustand bewerten")),
    "P2452": ("DPF Differenzdrucksensor Stromkreis",
              ("Differenzdrucksensor defekt", "Verkabelung/Stecker defekt"),
              ("Differenzdrucksensor und Stecker prüfen", "Signalleitung messen")),
    "P244A": ("DPF Differenzdruck zu niedrig",
              ("Druckschlauch ab/undicht", "Sensor defekt", "DPF beschädigt"),
              ("Differenzdrucksensor und beide Schläuche prüfen", "DPF auf Beschädigung prüfen")),
    "P244B": ("DPF Differenzdruck zu hoch",
              ("DPF überladen/verstopft", "Differenzdrucksensor falsch"),
              ("Rußbeladung prüfen", "Regenerationsbedingungen prüfen (Werkstatt)",
               "Sensor kontrollieren")),
    "P2458": ("DPF-Regeneration Dauer",
              ("Regeneration abgebrochen (zu kurze Fahrten)", "Regenerationsbedingungen nicht erreicht"),
              ("Längere Fahrt bei Betriebstemperatur", "Regenerationsvoraussetzungen prüfen")),
    "P2459": ("DPF-Regeneration Häufigkeit",
              ("Sehr häufige Regeneration durch hohen Rußeintrag", "Motormechanik/Einspritzung"),
              ("Rußeintrag-Ursache prüfen", "Einspritzung und AGR-Rate prüfen")),
    "P0016": ("Kurbelwellen-/Nockenwellenposition Zuordnung",
              ("Steuerkette/-trieb längt", "Nockenwellenversteller", "Sensor/Geberrad"),
              ("Steuerzeiten prüfen", "Kurbel-/Nockenwellensensor prüfen")),
    "U0100": ("Verbindung zum Motorsteuergerät verloren",
              ("CAN-Verkabelung/Stecker", "Spannungsversorgung Steuergerät", "Steuergerät"),
              ("CAN-Bus und Versorgung prüfen", "Stecker am Steuergerät kontrollieren")),
}


def explain(code):
    """Structured explanation for one DTC. Raises ValueError on a malformed code."""
    if not isinstance(code, str):
        raise ValueError("Code")
    code = code.strip().upper()
    if not re.fullmatch(r"[PCBU][0-3][0-9A-F]{3}", code):
        raise ValueError("Code")
    entry = CODES.get(code)
    title, causes, checks = entry if entry else (None, (), ())
    return dict(schema="km.dtc.explain/1", code=code, system=SYSTEMS[code[0]],
                scope="herstellerspezifisch" if code[1] in "13" else "genormt (SAE/ISO)",
                title=title, causes=list(causes), checks=list(checks), known=entry is not None)


def describe(d):
    """Plain lines for KM's read-only text view."""
    head = d["code"] + " · " + d["system"] + " · " + d["scope"]
    if not d["known"]:
        return [head, "Kein KM-Eintrag · Bedeutung herstellerspezifisch nachschlagen",
                "Keine erfundenen Ursachen. Fahrzeugdokumentation oder Community heranziehen."]
    lines = [head, d["title"]]
    lines += ["Mögliche Ursache · " + c for c in d["causes"]]
    lines += ["Prüfen · " + c for c in d["checks"]]
    return lines
