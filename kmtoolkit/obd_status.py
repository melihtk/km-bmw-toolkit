"""KM OBD readiness: decode SAE J1979 service 01 PID 01 (monitor status).

Before an inspection this tells you whether the MIL (engine light) is on, how
many confirmed faults are stored, and which emission monitors have run to
completion ("bereit") versus are still incomplete. Read-only: it decodes one
ELM reply; the serial side stays in the GUI layer. Diesel (compression) and
petrol (spark) monitor names are both supported — the reply says which applies.
"""
from .obd_info import payload

REQUEST = "0101"

# Continuous monitors live in byte B: (supported bit, status/incomplete bit, name).
_CONTINUOUS = [
    (0, 4, "Zündaussetzer"),
    (1, 5, "Kraftstoffsystem"),
    (2, 6, "Umfassende Komponenten"),
]

# Non-continuous monitors: byte C = supported, byte D = incomplete, same bit index.
_NONCONT_DIESEL = {
    0: "NMHC-Katalysator",
    1: "NOx/SCR-System",
    3: "Ladedruck",
    5: "Abgassensor",
    6: "Partikelfilter",
    7: "AGR/VVT-System",
}
_NONCONT_PETROL = {
    0: "Katalysator",
    1: "Katalysator-Heizung",
    2: "Verdunstungssystem",
    3: "Sekundärluft",
    5: "Abgassensor (Lambda)",
    6: "Abgassensor-Heizung",
    7: "AGR/VVT-System",
}


def request():
    """The exact ELM request for the monitor-status PID."""
    return REQUEST


def decode(reply):
    """Read-only readiness from one ELM reply. Raises ValueError on anything that
    is not exactly the expected '41 01 A B C D' positive answer."""
    data = payload(reply, REQUEST)
    if len(data) != 6 or data[0] != 0x41 or data[1] != 0x01:
        raise ValueError("Answer")
    a, b, c, d = data[2], data[3], data[4], data[5]
    diesel = bool(b & 0x08)
    names = _NONCONT_DIESEL if diesel else _NONCONT_PETROL
    monitors = []
    for supported, incomplete, name in _CONTINUOUS:
        if b & (1 << supported):
            monitors.append(dict(name=name, ready=not (b & (1 << incomplete))))
    for bit, name in sorted(names.items()):
        if c & (1 << bit):
            monitors.append(dict(name=name, ready=not (d & (1 << bit))))
    ready = sum(1 for m in monitors if m["ready"])
    return dict(schema="km.obd.readiness/1", vehicle_identified=False,
                mil=bool(a & 0x80), dtc_count=a & 0x7F,
                ignition="Diesel" if diesel else "Benzin",
                monitors=monitors, ready=ready, total=len(monitors))


def report_lines(status):
    """Plain lines for KM's read-only view."""
    lines = [
        "Motorkontrollleuchte (MIL): " + ("AN" if status["mil"] else "aus"),
        "Gespeicherte Fehler: %d" % status["dtc_count"],
        "Zündung: " + status["ignition"],
        "Bereitschaft: %d von %d Monitoren bereit" % (status["ready"], status["total"]),
        "",
    ]
    for monitor in status["monitors"]:
        lines.append("%s · %s" % (monitor["name"], "bereit" if monitor["ready"] else "nicht bereit"))
    if status["mil"] or status["dtc_count"]:
        lines.append("")
        lines.append("Hinweis: MIL an oder Fehler gespeichert — vor AU Ursache klären.")
    return lines
