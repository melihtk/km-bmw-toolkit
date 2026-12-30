"""KM Car Info: read-only decoding of live SAE J1979 service 01 replies.

This module only turns an ELM327 single-frame answer into a physical value. It
never opens a port, writes to the vehicle or sends anything but the fixed,
standard current-data requests listed in SENSORS. The serial side stays in the
GUI layer, exactly as obd_info.py and diagnosis.py are split.
"""
from dataclasses import dataclass

from .obd_info import payload


@dataclass(frozen=True)
class Sensor:
    key: str
    title: str
    unit: str
    width: int                       # data bytes after the "41 PID" header
    precision: int = 0

    def value(self, data):
        a = data[0]
        b = data[1] if self.width > 1 else 0
        return round(_FORMULA[self.key](a, b), self.precision)


# Standard current-data PIDs only. "A" is the first data byte, "B" the second.
_FORMULA = {
    "load": lambda a, b: a * 100 / 255,
    "coolant": lambda a, b: a - 40,
    "map": lambda a, b: a,
    "rpm": lambda a, b: (256 * a + b) / 4,
    "speed": lambda a, b: a,
    "intake": lambda a, b: a - 40,
    "air": lambda a, b: (256 * a + b) / 100,
    "throttle": lambda a, b: a * 100 / 255,
    "voltage": lambda a, b: (256 * a + b) / 1000,
    "oil": lambda a, b: a - 40,
    "fuel_rate": lambda a, b: (256 * a + b) / 20,
}

SENSORS = {
    0x04: Sensor("load", "Motorlast", "%", 1),
    0x05: Sensor("coolant", "Kühlmittel", "°C", 1),
    0x0B: Sensor("map", "Saugrohrdruck", "kPa", 1),
    0x0C: Sensor("rpm", "Drehzahl", "U/min", 2),
    0x0D: Sensor("speed", "Geschwindigkeit", "km/h", 1),
    0x0F: Sensor("intake", "Ansaugluft", "°C", 1),
    0x10: Sensor("air", "Luftmasse", "g/s", 2, 1),
    0x11: Sensor("throttle", "Drosselklappe", "%", 1),
    0x42: Sensor("voltage", "Steuergerätspannung", "V", 2, 1),
    0x5C: Sensor("oil", "Motoröl", "°C", 1),
    0x5E: Sensor("fuel_rate", "Kraftstoffrate", "L/h", 2, 1),
}


def consumption(fuel_rate, speed):
    """Momentaner Verbrauch in L/100 km aus Kraftstoffrate (L/h) und Tempo (km/h).
    None, wenn das Auto steht oder ein Wert fehlt — rein rechnerisch, nichts wird gelesen."""
    if fuel_rate is None or speed is None or speed <= 0:
        return None
    return round(fuel_rate / speed * 100, 1)


def request(pid):
    """The exact ELM request string for a PID, e.g. 0x0C -> '010C'."""
    if pid not in SENSORS:
        raise ValueError("PID")
    return "01%02X" % pid


def decode(pid, reply):
    """A read-only measurement from one ELM reply. Raises ValueError on anything
    that is not exactly the expected positive answer for this PID."""
    if pid not in SENSORS:
        raise ValueError("PID")
    sensor = SENSORS[pid]
    data = payload(reply, request(pid))
    if len(data) != 2 + sensor.width or data[0] != 0x41 or data[1] != pid:
        raise ValueError("Answer")
    return dict(schema="km.carinfo.read/1", key=sensor.key, label=sensor.title,
                unit=sensor.unit, value=sensor.value(data[2:]), vehicle_identified=False)


def requests():
    """The fixed set of ELM current-data requests KM Car Info reads, in display order."""
    return [request(pid) for pid in SENSORS]


def snapshot(replies, measured_utc=None):
    """A read-only KM Car Info snapshot from a map of ELM replies, e.g.
    {"010C": "41 0C 1A F8", "0105": "41 05 5A"}. A present but malformed reply
    becomes value=None (not readable) so one bad sensor never voids the rest;
    an empty or non-dict input is rejected. Never opens a port or writes."""
    if not isinstance(replies, dict):
        raise ValueError("Replies")
    sensors = []
    for pid, sensor in SENSORS.items():
        cmd = request(pid)
        if cmd not in replies:
            continue
        try:
            value = decode(pid, replies[cmd])["value"]
        except ValueError:
            value = None
        sensors.append(dict(pid=cmd, key=sensor.key, label=sensor.title,
                            unit=sensor.unit, value=value))
    if not sensors:
        raise ValueError("Empty")
    return dict(schema="km.carinfo.snapshot/1", measured_utc=measured_utc,
                source="OBD-II Mode 01", vehicle_identified=False, sensors=sensors)


def report_lines(report):
    """One plain line per sensor for KM's read-only text view."""
    out = []
    for s in report["sensors"]:
        reading = "nicht lesbar" if s["value"] is None else f'{s["value"]:g} {s["unit"]}'
        out.append(f'{s["label"]} · {reading} · OBD-II 01 {s["pid"][2:]}')
    return out
