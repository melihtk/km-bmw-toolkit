"""Capture the actual offline windows in CI without local network or vehicle data."""
from pathlib import Path
import sys
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QRawFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kmtoolkit import bmw
from kmtoolkit.desktop import Manager
from kmtoolkit.home import Home
from kmtoolkit.f22_ui import F22
from kmtoolkit.ecu_scan_ui import EcuScan


def capture(window, name):
    window.show()
    app.processEvents()
    print("Qt capture", name, window.width(), window.height())
    if not window.grab().save(str(out / (name + ".png"))):
        raise RuntimeError("Capture failed")


if __name__ == "__main__":
    app = QApplication([])
    app.setStyle("Fusion")
    out = ROOT / "out" / "preview"
    out.mkdir(parents=True, exist_ok=True)
    with patch.object(bmw, "cards", return_value={}):
        surface = QWidget()
        surface.resize(855, 590)
        surface.show()
        home = Home(Manager())
        home.setParent(surface)
        home.resize(1240, 805)
        capture(home, "rc19-home")
        raw = QRawFont.fromFont(home.link.head.font())
        if not raw.isValid() or not all(raw.supportsCharacter(ord(c)) for c in "KM Verbindung äÖüß"):
            raise RuntimeError("Missing German font support")
        print("Native UI", app.platformName(), raw.familyName())
        home.resize(855, 600)
        capture(home, "rc19-compact")
        for cls, page in [(F22, "rc19-f22"), (EcuScan, "rc19-inventory")]:
            dialog = cls(home)
            capture(dialog, page)
            dialog.close()
        home.close()
        surface.close()
