"""Verify the frozen app and installer in a disposable Windows user workspace."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kmtoolkit.releases import VERSION


def main():
    if sys.platform!="win32":raise RuntimeError("Windows x64 erforderlich")
    out=ROOT/"out"/VERSION
    prefix=f"KM-BMW-Toolkit-{VERSION}-win-x64"
    installer=out/(prefix+"-Setup.exe")
    portable=out/(prefix+"-Portable.zip")
    sums=(out/"SHA256SUMS").read_text().splitlines()
    if len(sums)!=2:raise ValueError("Paketliste")
    for item in (installer,portable):
        with item.open("rb") as stream:
            checksum=hashlib.file_digest(stream,"sha256").hexdigest()
        if checksum+"  "+item.name not in sums:raise ValueError("SHA-256")
    with zipfile.ZipFile(portable) as archive:
        paths=archive.namelist()
        if "RC19.md" not in paths or "RC18.md" not in paths or "RC17.md" not in paths or any("drive-offline" in n.lower() or "nbte_canvas" in n.lower() or n.lower().endswith((".nbtr",".nbtd",".hpp",".cpp")) for n in paths):
            raise ValueError("Unexpected host or missing drive documentation")
        if archive.testzip() or "KM-BMW-Toolkit.exe" not in paths or "SBOM.json" not in paths:
            raise ValueError("Portable-Paket")
        for name in ("GPL-3.0-only.txt","LGPL-3.0-only.txt","lifeofcapo-MIT.txt","PyInstaller-COPYING.txt","Windows-Komponenten.md"):
            if archive.read("LICENSES/"+name)!=(ROOT/"LICENSES"/name).read_bytes():
                raise ValueError("License notice differs from source")
        if not any(n.lower().endswith("python312.dll") for n in paths):raise ValueError("Python runtime")
        if any(n.lower().endswith((".html",".pfx",".pem",".key")) for n in paths):raise ValueError("Unexpected content")
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(("PYTHON","VIRTUAL_ENV","QT_"))}
    env["PATH"]=os.environ["SystemRoot"]+r"\System32;"+os.environ["SystemRoot"]
    env["QT_QPA_PLATFORM"]="offscreen"
    for exe,arg in [(out/"KM-BMW-Toolkit"/"KM-BMW-Toolkit.exe","--smoke-test"),
                    (installer,"--smoke-test"),(installer,"--package-check")]:
        subprocess.run([str(exe),arg],check=True,env=env,cwd=out,timeout=240)
        print(exe.name,arg,"OK")
    print("Validated portable archive, isolated setup, shortcut targets, retained report and uninstall.")


if __name__=="__main__":
    main()
