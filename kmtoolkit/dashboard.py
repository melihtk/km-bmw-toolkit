"""Portable, offline desktop preview; never connects to or installs on a vehicle."""
from dataclasses import asdict
from pathlib import Path
import json
import math

from . import headunits as hu, instruments, vehicle_profiles

PERFORMANCE = ("rpm", "speed", "torque_demo", "power_demo", "boost", "oil")
CHANNELS = {
    **instruments.CHANNELS,
    "torque_demo": instruments.Channel("Drehmoment (Demo)", "Nm", 0, 700),
    "power_demo": instruments.Channel("Leistung (Demo)", "PS", 0, 450),
}


def readiness(profile: hu.System) -> dict:
    """Evidence from existing profile descriptions; not an installation approval."""
    if profile.key == "evo4":
        adapter = "QNX-Labor / separat geladene KM-Bibliothek"
        next_step = "App-Zuordnung, Originalmenü, echter Bildschirm und Controller im Labor nachweisen"
    elif profile.key in ("nbt", "evo6"):
        adapter = "C++ SDK-Prototyp / " + profile.build
        next_step = "SDK-Version, Hardware und Laufzeit prüfen; originale Bedienung im Labor nachweisen"
    elif profile.key in ("mgu7", "mgu8"):
        adapter = "JavaScript-Listenprototyp"
        next_step = "Laufzeit, Bildschirmdefinition und App-Registrierung prüfen"
    elif profile.kind == hu.STUDY:
        adapter = "Nur externe technische Referenz"
        next_step = "Eigenen KM-Adapter und zulässige Schnittstelle entwickeln"
    else:
        adapter = "Kein KM-Adapter bestätigt"
        next_step = "Zielhardware und dokumentierte Schnittstelle identifizieren"
    return {
        "key": profile.key, "name": profile.name, "family": profile.family,
        "stage": profile.kind, "note": profile.note, "adapter": adapter,
        "next": next_step, "vehicle_installable": False,
        "live_telemetry": False, "preview_available": True,
    }


def payload(profile: str) -> dict:
    if profile not in hu.BY_ID:
        raise ValueError("Unbekanntes Headunit-Profil")
    demo = hu.demo()
    frames = []
    for pos, frame in enumerate(demo.frames):
        values = dict(frame.values)
        # Entirely invented torque curve for visual design. Neither power nor
        # torque is estimated from the selected car, an ECU, or stock PS.
        torque = 300 + 110 * math.sin(pos / 8)
        values["torque_demo"] = torque
        values["power_demo"] = torque * values["rpm"] / 9549 * 1.3596216173
        frames.append({"seconds": frame.seconds, "values": values})
    return {
        "schema": "km.dashboard/1", "initial": profile, "source": "synthetic",
        "vehicle_connected": False, "vehicle_installable": False,
        "vehicles": vehicle_profiles.vehicles(),
        "profiles": [readiness(p) for p in hu.SYSTEMS],
        "channels": {key: asdict(value) for key, value in CHANNELS.items()},
        "pages": {"Performance": PERFORMANCE, **demo.pages()},
        "frames": frames,
    }


def export(profile: str, destination: Path) -> None:
    """Write a new self-contained HTML preview, never overwrite a file."""
    destination = Path(destination)
    if destination.suffix.lower() != ".html":
        raise ValueError("Bitte einen neuen Dateinamen mit .html wählen.")
    data = json.dumps(payload(profile), ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    template = (Path(__file__).parent / "assets" / "dashboard.html").read_text(encoding="utf-8")
    page = template.replace("%%KM_DATA%%", data)
    with destination.open("x", encoding="utf-8", newline="\n") as target:
        target.write(page)
