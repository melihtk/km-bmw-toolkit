"""Bounded OBD-II Mode 01 decoding. Headerless single responses only."""
import re
from datetime import datetime, timezone

# pid: label, unit, byte count, divisor, offset
PIDS = {
    12: ["Drehzahl","U/min",2,4,0],
    13: ["Geschwindigkeit","km/h",1,1,0],
    5: ["Kühlmittel","°C",1,1,-40],
    4: ["Motorlast","%",1,2.55,0],
    11: ["Saugrohr absolut","kPa",1,1,0],
    15: ["Ansaugluft","°C",1,1,-40],
    16: ["Luftmasse","g/s",2,100,0],
    17: ["Drosselklappe","%",1,2.55,0],
    44: ["AGR-Anforderung","%",1,2.55,0],
    45: ["AGR-Abweichung","%",1,1.28,-100],
    51: ["Umgebungsdruck","kPa",1,1,0],
    66: ["ECU-Versorgung","V",2,1000,0],
    70: ["Umgebung","°C",1,1,-40],
    92: ["Motoröl","°C",1,1,-40],
    35: ["Raildruck relativ","kPa",2,0.1,0],
}

GUIDE = {
    "P0100": ["Luftmassenmesser · Stromkreis","Stecker, Versorgung und Messwerte nach Herstellervorgabe prüfen."],
    "P0101": ["Luftmasse · unplausibler Bereich","Ansaugweg, Luftfilter und Plausibilität des Luftmassenwerts prüfen."],
    "P0115": ["Kühlmitteltemperatur · Stromkreis","Kaltwert mit Umgebung vergleichen. Sensorleitung und Stecker prüfen."],
    "P0128": ["Kühlmittel bleibt zu kalt","Temperaturverlauf, Thermostat und Sensor plausibilisieren."],
    "P0171": ["Gemisch zu mager · Bank 1","Ansaugtrakt auf Undichtigkeiten prüfen. Gemischkorrektur dokumentieren."],
    "P0234": ["Ladedruck zu hoch","Hohe Last vermeiden. Regelung und Soll-/Istwerte fachgerecht prüfen."],
    "P0299": ["Ladedruck zu niedrig","Ladeluftstrecke, Drucksensor und Regelung kontrollieren."],
    "P0300": ["Mehrere Verbrennungsaussetzer","Bei blinkender Motorkontrollleuchte sicher anhalten. Fehlerursache fachgerecht prüfen."],
    "P0400": ["AGR · Durchflussfehler","Kanäle, Rückmeldung und Luftmassenverlauf prüfen."],
    "P0401": ["AGR · Durchfluss zu gering","Ansaugweg, AGR-Kühler, Ansteuerung und Rückmeldung prüfen."],
    "P0402": ["AGR · Durchfluss zu hoch","Ventilsitz, Rückmeldung und Luftmassenverlauf prüfen."],
    "P0403": ["AGR · elektrischer Fehler","Leitungen, Stecker und Versorgung nach Schaltplan prüfen."],
    "P0420": ["Katalysatorwirkung · Bank 1","Abgasleckagen und Sondensignale nach Herstellervorgabe prüfen."],
    "P0562": ["Systemspannung niedrig","Batteriezustand, Massepunkte und Ladespannung prüfen."],
    "P0700": ["Getriebesteuerung meldet Störung","Fehlerspeicher des Getriebesteuergeräts mit geeignetem Markentester prüfen."],
    "P2002": ["Partikelfilterwirkung · Bank 1","Abgasleck, Sensorschläuche und Differenzdruck plausibilisieren."],
    "P20EE": ["SCR-Wirkung · Bank 1","AdBlue-Qualität, NOx-Sensoren und Abgasanlage nach Herstellervorgabe prüfen."],
    "P2452": ["DPF-Drucksensor A · Stromkreis","Stecker, Versorgung und Druckleitungen prüfen."],
    "P2453": ["DPF-Drucksensor A · Wertebereich","Druckleitungen und Sensor-Nullwert nach Herstellervorgabe prüfen."],
    "P2458": ["DPF · Regenerationsdauer","Fehlerumgebung, Temperaturen und Wartungszustand dokumentieren."],
    "P2463": ["DPF · erhöhte Rußbeladung","Betriebshinweise beachten. Beladung und Druckwerte fachgerecht prüfen lassen."],
    "U0100": ["Kommunikation mit Motorsteuerung verloren","Spannungsversorgung und Netzwerkdiagnose nach Herstellerplan prüfen."],
}

def valid_value(pid, value):
    _, _, size, scale, offset = PIDS[pid]
    return (type(value) in (float, int) and
            offset <= value <= (256**size-1)/scale + offset + .00051)


def decode_frames(frames, *, require_all=False):
    """The continuation bit must be set on each previous support page."""
    masks = {}
    raw = {}
    for text in frames:
        if not isinstance(text, str) or not re.fullmatch(r"[a-fA-F0-9 \t]{6,32}", text):
            raise ValueError("Format")
        data = bytes.fromhex(text)
        if len(data) < 3 or data[0] != 65 or data[1] in raw:
            raise ValueError("Antwort oder Mehrfachantwort")
        pid = data[1]
        if pid in (0,32,64):
            if len(data) != 6:
                raise ValueError("Maske")
            masks[pid] = int.from_bytes(data[2:], "big")
        elif pid not in PIDS or len(data) != PIDS[pid][2] + 2:
            raise ValueError("PID")
        raw[pid] = int.from_bytes(data[2:], "big")
    def supported(pid):
        return bool(masks.get((pid-1) & ~31, 0) & (1 << (31-(pid-1)%32)))
    if 0 not in masks or any(p and not supported(p) for p in raw):
        raise ValueError("Maske fehlt oder passt nicht")
    if require_all and any(supported(p) and p not in raw for p in (32,64,*PIDS)):
        raise ValueError("Unvollständige Messung")
    sensors = []
    for pid, (label, unit, size, scale, offset) in PIDS.items():
        if pid in raw:
            sensors.append(dict(pid=f"01{pid:02X}",label=label,unit=unit,supported=True,
                                value=round(raw[pid]/scale+offset,3)))
    if not sensors:
        raise ValueError("Keine unterstützten Werte")
    return sensors, {f"01{k:02X}":f"{n:08X}" for k,n in masks.items()}


def expanded(data, adapter):
    frames=[]
    for cmd, reply in data.items():
        if cmd in ("identity","protocol"):
            continue
        if not re.fullmatch("01[0-9A-F]{2}",cmd) or not isinstance(reply,str) or len(reply)>300:
            raise ValueError("Unbekannte Antwort")
        cleaned=re.sub("^"+cmd+r"\s+", "", reply.strip().upper())
        if not cleaned.replace(" ","").startswith("41"+cmd[2:]):
            raise ValueError("Abweichende PID")
        frames.append(cleaned)
    sensors,masks=decode_frames(frames,require_all=True)
    return dict(schema="km.obd.snapshot/2",measured_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                adapter_response=adapter,source="OBD-II Mode 01",support=masks,vehicle_identified=False,
                sensors=sensors)
