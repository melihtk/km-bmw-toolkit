"""Check a previously downloaded, pinned car-brands.json offline."""
import hashlib
import json
from pathlib import Path
import sys

SHA256 = "93f90151ebe43cac2577611a504be24333b3a4213161339e5ff988d0c6e3103c"


def check(raw, data):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Expected the pinned car-brands.json. See docs/RC13.md.")
    lines = []
    for brand in json.loads(raw):
        for model in brand["models"]:
            for g in model["generations"]:
                lines.append("|".join((brand["brand"], model["name"], g["name"],
                                       str(g["yearFrom"]), str(g.get("yearTo") or ""))))
    if "\n".join(lines)+"\n" != data:
        raise ValueError("Model index differs from the pinned input.")
    return len(lines)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from kmtoolkit.model_data import DATA
    if len(sys.argv) != 2:
        raise SystemExit("python tools/check_models.py path/to/car-brands.json")
    with Path(sys.argv[1]).open("rb") as stream:
        raw = stream.read(1024 * 1024)
    print(check(raw, DATA), "verified rows")
