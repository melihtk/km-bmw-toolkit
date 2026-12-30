"""Open only the packaged local dashboard. No remote resource, automatic COM or VIN."""
from hashlib import sha256
from pathlib import Path
import sys
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


DASHBOARD_HASH = "626ee032dc17fb2f67fb2bcfef57fcc335131c5d826ba917d1c3ad3913162bef"


def path():
    root = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    return root / "KM-Diagnose.html"


def launch(vehicle=None):
    file = path()
    try:
        if file.is_symlink() or not file.is_file() or file.stat().st_size > 512 * 1024:
            return False
        with file.open("rb") as stream:
            raw = stream.read(512 * 1024 + 1)
        if sha256(raw).hexdigest() != DASHBOARD_HASH:
            return False
        from .vehicles import MODELS, Vehicle
        url = QUrl.fromLocalFile(str(file))
        # Only the public row number can leave the Qt process.
        if isinstance(vehicle, Vehicle) and not vehicle.manual and vehicle in MODELS:
            url.setFragment("km-" + str(MODELS.index(vehicle)))
        return QDesktopServices.openUrl(url)
    except OSError:
        return False
