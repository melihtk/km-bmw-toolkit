"""Invoke from a clean Windows x64 CPython 3.12 build environment."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import platform
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kmtoolkit.releases import VERSION

def run(*args):
    subprocess.run([str(a) for a in args],cwd=ROOT,check=True,timeout=420)


def publish_directory(source, destination):
    """Wait for transient Windows image locks, never replace an existing build."""
    for attempt in range(9):
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Ziel bereits vorhanden. Vorhandenen Build erhalten.")
        try:
            source.rename(destination)
            return
        except PermissionError as exc:
            if getattr(exc,"winerror",None) not in (5,32,33) or attempt==8:
                raise
            time.sleep(min(.25 * (2**attempt),3))


def build():
    if sys.platform!="win32" or platform.machine().lower()!="amd64" or sys.version_info[:2]!=(3,12) or sys.maxsize<=2**32:
        raise SystemExit("Windows x64 und CPython 3.12 x64 erforderlich")
    root=ROOT/"out"
    root.mkdir(exist_ok=True)
    dest=root/VERSION
    if dest.exists():
        raise SystemExit("Vorhandenen Build erhalten. In frischem Ordner bauen.")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work=Path(tmp)
        out=work/"release"
        from PySide6.QtWidgets import QApplication
        from kmtoolkit.brand import write_icon
        ui=QApplication([])
        logo=work/"km.ico"
        write_icon(logo)
        base=[sys.executable,"-m","PyInstaller","--windowed","--icon",logo,"--noupx","--specpath",work,
              "--distpath",out,"--workpath",work/"work","--paths",ROOT]
        def data(src,sub):
            return ["--add-data",str(src)+";"+sub]
        app="KM-BMW-Toolkit"
        run(*base,"--onedir","--name",app,
            ROOT/"windows/start.py")
        run(out/app/(app+".exe"),"--smoke-test")
        for folder in ("LICENSES",):
            shutil.copytree(ROOT/folder,out/app/folder)
        for name in ("KUNDENMODUS.md","LICENSE.md"):
            shutil.copy2(ROOT/name,out/app)
        for extra in ("KM-Beispiel.json","KM-Beispiel.csv","RC11.md","RC12.md","RC13.md","RC15.md","RC16.md","RC17.md","RC18.md","RC19.md"):
            shutil.copy2(ROOT/"docs"/extra,out/app)
        from importlib.metadata import distribution
        import json
        licenses=out/app/"LICENSES"
        shutil.copy2(Path(sys.base_prefix)/"LICENSE.txt",licenses/"Python.txt")
        packages=[]
        for name in ("PySide6-Essentials","shiboken6","pyinstaller"):
            d=distribution(name)
            packages.append(dict(name=name,version=d.version,license=d.metadata.get("License-Expression") or d.metadata.get("License") or "prüfen"))
            for i,f in enumerate(d.files or []):
                if ".dist-info/" in str(f) and ("license" in str(f).lower() or "notice" in str(f).lower()):
                    shutil.copy2(d.locate_file(f),licenses/(name+"-"+str(i)+"-"+f.name))
        inventory={p.relative_to(out/app).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted((out/app).rglob("*")) if p.is_file()}
        (out/app/"SBOM.json").write_text(json.dumps(dict(python=platform.python_version(),
             packages=packages,files_sha256=inventory),indent=2),encoding="utf-8")
        payload=work/"payload.zip"
        with zipfile.ZipFile(payload,"w",zipfile.ZIP_DEFLATED) as z:
            for path in sorted((out/app).rglob("*")):
                if path.is_file():
                    z.write(path,path.relative_to(out/app))
        checksum=work/"payload.sha256"
        checksum.write_text(hashlib.sha256(payload.read_bytes()).hexdigest())
        prefix=f"{app}-{VERSION}-win-x64"
        run(*base,"--onefile","--name",prefix+"-Setup",*data(payload,"."),*data(checksum,"."),ROOT/"windows/setup.py")
        run(out/(prefix+"-Setup.exe"),"--smoke-test")
        shutil.copyfile(payload,out/(prefix+"-Portable.zip"))
        (out/"SHA256SUMS").write_text("".join(hashlib.sha256(f.read_bytes()).hexdigest()+"  "+f.name+"\n" for f in sorted(out.iterdir()) if f.is_file()))
        publish_directory(out,dest)
    print(dest)

if __name__=="__main__":
    build()
