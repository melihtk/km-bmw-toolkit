"""Synthetic KM readouts. No vehicle or file input."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Channel:
    title: str
    unit: str
    low: int
    high: int
    precision: int = 0


# Dial limits are presentation scales, never service limits.
CHANNELS = {
    "rpm": Channel("Drehzahl", "U/min", 0, 6000),
    "map": Channel("Saugrohr absolut", "kPa", 0, 350, 1),
    "pressure": Channel("Ladedruck Ist", "hPa", 0, 3500),
    "target": Channel("Ladedruck Soll", "hPa", 0, 3500),
    "boost": Channel("Ladedruck · CSV", "bar", -1, 3, 2),
    "coolant": Channel("Kühlmittel", "°C", -40, 140),
    "oil": Channel("Motoröl", "°C", -40, 160),
    "gearbox": Channel("Getriebeöl", "°C", -40, 160),
    "intake": Channel("Ansaugluft", "°C", -40, 120),
    "exhaust": Channel("Abgas am DPF", "°C", 0, 900),
    "dpf": Channel("DPF-Differenz", "hPa", -50, 500, 1),
    "fuel": Channel("Raildruck Ist", "bar", 0, 2500, 1),
    "fuel_target": Channel("Raildruck Soll", "bar", 0, 2500, 1),
    "air_mass": Channel("Luftmasse Ist", "mg/Hub", 0, 1600),
    "air_target": Channel("Luftmasse Soll", "mg/Hub", 0, 1600),
    "speed": Channel("Geschwindigkeit", "km/h", 0, 260),
    "voltage": Channel("Versorgung", "V", 0, 20, 1),
    "air": Channel("Luftmasse", "g/s", 0, 300, 1),
}

@dataclass(frozen=True)
class Frame:
    seconds: float
    values: dict[str, float]


@dataclass(frozen=True)
class Recording:
    origin: str
    frames: tuple[Frame, ...]
    hmi: str = ""

    def pages(self):
        keys = set().union(*(f.values for f in self.frames))
        manifold = next((k for k in ("pressure", "map", "boost") if k in keys), "boost")
        return {
            "Motor": ("rpm", manifold, "coolant", "target" if manifold == "pressure" else "speed",
                      "fuel" if "fuel" in keys else "oil", "air_mass" if "air_mass" in keys else "voltage"),
            "Temperaturen": ("coolant", "oil", "gearbox", "intake", "exhaust", "rpm"),
            "Kraftstoff & Luft": ("fuel", "fuel_target", "air_mass" if "air_mass" in keys else "air",
                                   "air_target", "dpf", manifold),
        }


def demo():
    return Recording("Simulation", tuple(Frame(i/2, {
        "rpm": 1700+780*math.sin(i/8), "boost": .84+.67*math.sin(i/8),
        "coolant": 68+i/6, "oil": 63+i/5, "intake": 24+i/28,
        "speed": 56+15*math.sin(i/8), "gearbox": 58+i/6, "voltage": 14.1,
        "fuel": 640+180*math.sin(i/8), "fuel_target": 645+180*math.sin(i/8),
    }) for i in range(121)))


def formatted(key, value):
    return "—" if value is None else f"{value:.{CHANNELS[key].precision}f}".replace(".", ",")


def text_rows(recording, page, index, pages=None):
    """Six text pairs shared by the Windows view and a possible RHMI host."""
    frame = recording.frames[index]
    return [(CHANNELS[k].title, formatted(k, frame.values.get(k)) +
             (" " + CHANNELS[k].unit if k in frame.values else "")) for k in (pages or recording.pages())[page]]
