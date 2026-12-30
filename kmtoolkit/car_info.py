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
}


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
