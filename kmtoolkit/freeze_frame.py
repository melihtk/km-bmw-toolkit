"""KM Freeze Frame: read-only decoding of SAE J1979 service 02 replies.

Mode 02 returns the values the ECU froze at the moment a fault was stored — what
was happening when the fault occurred. The sensor decoding is identical to Mode
01, so the formulas come straight from car_info.SENSORS; only the response
header (42 PID FRAME) and the extra frame byte differ. PID 0x02 is special: it
names the DTC that triggered the freeze frame. Read-only; no port is opened here
and nothing is written — the serial side stays in the GUI layer.
"""
from .obd_info import payload
from .car_info import SENSORS

FRAME = 0  # freeze frame 0 = the frame stored with the first confirmed DTC

# PIDs read from a freeze frame, in display order: the triggering DTC first,
# then the sensor PIDs car_info already decodes that live in a freeze frame.
FREEZE_PIDS = [0x02, 0x04, 0x05, 0x0B, 0x0C, 0x0D, 0x0F, 0x10, 0x11]


def _valid_frame(frame):
    return isinstance(frame, int) and not isinstance(frame, bool) and 0 <= frame <= 0xFF


def request(pid, frame=FRAME):
    """The exact ELM request for a freeze-frame PID, e.g. 0x0C -> '020C00'."""
    if not _valid_frame(frame):
        raise ValueError("Frame")
    if pid == 0x02:
        return "0202%02X" % frame
    if pid not in SENSORS:
        raise ValueError("PID")
    return "02%02X%02X" % (pid, frame)


def _dtc(a, b):
    return "PCBU"[a >> 6] + "%02X%02X" % (a & 0x3F, b)


def decode(pid, reply, frame=FRAME):
    """Read-only decode of one Mode 02 reply. Raises ValueError on anything that
    is not exactly the expected positive answer for this PID and frame."""
    if not _valid_frame(frame):
        raise ValueError("Frame")
    data = payload(reply, request(pid, frame))
    if pid == 0x02:
        if len(data) != 5 or data[0] != 0x42 or data[1] != 0x02 or data[2] != frame:
            raise ValueError("Answer")
        a, b = data[3], data[4]
        return dict(schema="km.freeze.read/1", key="frozen_dtc",
                    label="Auslösender Fehlercode", unit="",
                    value=(_dtc(a, b) if (a or b) else None),
                    frame=frame, vehicle_identified=False)
    if pid not in SENSORS:
        raise ValueError("PID")
    sensor = SENSORS[pid]
    if len(data) != 3 + sensor.width or data[0] != 0x42 or data[1] != pid or data[2] != frame:
        raise ValueError("Answer")
    return dict(schema="km.freeze.read/1", key=sensor.key, label=sensor.title,
                unit=sensor.unit, value=sensor.value(data[3:]),
                frame=frame, vehicle_identified=False)


def requests(frame=FRAME):
    """The fixed set of ELM freeze-frame requests KM reads, in display order."""
    return [request(pid, frame) for pid in FREEZE_PIDS]


def _identity(pid):
    if pid == 0x02:
        return "frozen_dtc", "Auslösender Fehlercode", ""
    sensor = SENSORS[pid]
    return sensor.key, sensor.title, sensor.unit


def snapshot(replies, frame=FRAME, measured_utc=None):
    """A read-only freeze-frame snapshot from {request_str: reply}. A present but
    malformed reply becomes value=None (not readable), keeping the row's identity
    so one bad PID never voids the rest. No rows is a legitimate state (no stored
    fault = no freeze frame); it is reported honestly, not as an error."""
    if not isinstance(replies, dict):
        raise ValueError("Replies")
    rows = []
    for pid in FREEZE_PIDS:
        cmd = request(pid, frame)
        if cmd not in replies:
            continue
        try:
            value = decode(pid, replies[cmd], frame)["value"]
        except ValueError:
            value = None
        key, label, unit = _identity(pid)
        rows.append(dict(pid=cmd, key=key, label=label, unit=unit, value=value))
    return dict(schema="km.freeze.snapshot/1", measured_utc=measured_utc,
                source="OBD-II Mode 02", frame=frame, vehicle_identified=False, rows=rows)


def frozen_dtc(report):
    """The DTC string that triggered the freeze frame, or None if absent/empty."""
    for row in report.get("rows", []):
        if row.get("key") == "frozen_dtc":
            return row.get("value")
    return None


def report_lines(report):
    """Plain lines for KM's read-only view; honest when no freeze frame exists."""
    if not report.get("rows"):
        return ["Kein Freeze-Frame gespeichert (kein bestätigter Fehler) oder nicht lesbar."]
    out = []
    for row in report["rows"]:
        if row["value"] is None:
            reading = "nicht lesbar"
        elif row["unit"]:
            reading = "%g %s" % (row["value"], row["unit"])
        else:
            reading = str(row["value"])
        out.append("%s · %s · OBD-II 02 %s" % (row["label"], reading, row["pid"][2:4]))
    return out
