"""Local diagnostic command. No network access or automatic installation."""
from importlib import metadata
from pathlib import Path
import platform
import struct
import sys

PIN = "6.8.3"


def runtime():
    arch = platform.machine().lower()
    return (sys.implementation.name == "cpython" and (3,10) <= sys.version_info[:2] <= (3,13)
            and struct.calcsize("P") == 8
            and (arch in {"x86_64", "amd64"} or (sys.platform == "darwin" and arch == "arm64")))


def check():
    print(f"System: {platform.system()} {platform.machine()} | CPython: {platform.python_version()}")
    print(f"Interpreter: {sys.executable}")
    if not runtime():
        print("Erforderlich: CPython 3.10 bis 3.13, x64 oder macOS arm64.")
        return 2
    ok = True
    for package in ("PySide6-Essentials", "shiboken6"):
        try:
            actual = metadata.version(package)
        except metadata.PackageNotFoundError:
            actual = "fehlt"
        print(f"{package}: {actual} | Soll {PIN}")
        ok &= actual == PIN
    if not ok:
        return 3
    try:
        from PySide6 import QtWidgets, QtCore
        print("Qt:", QtCore.qVersion())
        if sys.platform in ("win32", "darwin"):
            directory = QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.PluginsPath)
            plugin = "libqcocoa.dylib" if sys.platform == "darwin" else "qwindows.dll"
            if not (Path(directory) / "platforms" / plugin).is_file():
                raise ImportError(plugin + " fehlt")
    except (ImportError, OSError) as e:
        print("Qt-Ladefehler:", e)
        return 4
    print("Lokale Importe OK. Fensterstart und Fahrzeug separat pruefen.")
    return 0
