"""Text identifiers and structure hints in a local controller file. No calibration access."""
import math
import re

BLOCK = 1 << 20
OVERLAP = 64
FOUND = 12
# Hardware 0281/0261 and software 1037 are the usual ten-digit Bosch numbers.
RULES = (
    ("type", re.compile(rb"(?<![A-Z0-9])((?:EDC|MEDC|MEVD|MED|MSD|MSV|MG1|MD1|DCM|SID)[ _]?[0-9A-Z]{1,8}(?:[._][0-9A-Z]{1,6})?)(?![A-Z0-9])")),
    ("bosch_hw", re.compile(rb"(?<![0-9])(02[68]1[0-9]{6})(?![0-9])")),
    ("bosch_sw", re.compile(rb"(?<![0-9])(1037[0-9]{6})(?![0-9])")),
)
VIN = re.compile(rb"(?<![A-Z0-9])W(?:BA|BS|BY|MW)[A-HJ-NPR-Z0-9]{10}[0-9]{4}(?![A-Z0-9])")
LABELS = {"type": "Steuergerätetyp", "bosch_hw": "Bosch-Hardware", "bosch_sw": "Bosch-Software"}


def identify(path, measured):
    """Every hit is unverified text. A vehicle number is only reported as present."""
    from .binary_view import checked
    checked(path, measured)
    found = {key: [] for key, _ in RULES}
    vin = False
    counts = [0] * 256
    carry, size = b"", 0
    with path.open("rb") as stream:
        while block := stream.read(BLOCK):
            size += len(block)
            for value in range(256):
                counts[value] += block.count(value)
            last = size >= measured["bytes"]
            buf = carry + block
            # A match touching the end is judged again with the next block.
            edge = len(buf) if last else len(buf) - OVERLAP
            for key, rule in RULES:
                for hit in rule.finditer(buf):
                    text = hit.group(1).decode("ascii")
                    if hit.start() < edge and re.search("[0-9]", text) and text not in found[key] and len(found[key]) < FOUND:
                        found[key].append(text)
            vin = vin or any(hit.start() < edge for hit in VIN.finditer(buf))
            carry = buf[-2 * OVERLAP:]
    if size != measured["bytes"]:
        raise ValueError("Datei geändert. Erneut prüfen.")
    entropy = -sum(n / size * math.log2(n / size) for n in counts if n)
    return {"text_hits": {k: sorted(v) for k, v in found.items()}, "vehicle_number_present": vin,
            "erased_percent": round(100 * counts[255] / size, 1), "zero_percent": round(100 * counts[0] / size, 1),
            "entropy_bits": round(entropy, 2), "verified": False}


def describe(item):
    rows = [f"{LABELS[k]} · {', '.join(v)}" for k, v in item["text_hits"].items() if v]
    rows = rows or ["Keine bekannte Kennung im Klartext gefunden"]
    if item["entropy_bits"] >= 7.9:
        rows.append("Inhalt wirkt verschlüsselt oder gepackt. Als Original-Auslesung prüfen.")
    if item["erased_percent"] + item["zero_percent"] >= 90:
        rows.append("Über 90 % leere Bereiche. Möglicherweise unvollständig ausgelesen.")
    if item["vehicle_number_present"]:
        rows.append("Enthält eine Fahrzeugnummer. Datei nicht öffentlich weitergeben.")
    return ["Textfunde (ungeprüft)"] + ["  " + r for r in rows]
