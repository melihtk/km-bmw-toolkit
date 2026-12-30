"""Isolated macOS 15 Apple Silicon engineering check. No publishing or installs."""
from pathlib import Path
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run(*args):
    subprocess.run([str(x) for x in args], cwd=ROOT, timeout=360, check=True)


def main():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise SystemExit("Apple Silicon required")
    from PySide6.QtWidgets import QApplication
    from kmtoolkit.brand import mark
    from kmtoolkit.releases import VERSION
    app = QApplication([])
    scratch = ROOT / "out" / ("check-" + VERSION)
    scratch.mkdir(parents=True, exist_ok=False)
    icons = scratch / "km.iconset"
    icons.mkdir()
    for size in (16, 32, 128, 256, 512):
        for factor, suffix in ((1, ""), (2, "@2x")):
            name = icons / f"icon_{size}x{size}{suffix}.png"
            if not mark(size * factor).save(str(name), "PNG"):
                raise RuntimeError("Artwork")
    run("iconutil", "-c", "icns", icons)
    name = "KM-Toolkit"
    package = scratch / ("KM-Toolkit-" + VERSION + "-macOS-arm64")
    package.mkdir()
    spec = scratch / "KM-Toolkit.spec"
    # Local network consent on macOS, with a specific explanation for the user.
    spec.write_text(f"""
a = Analysis([{str(ROOT/'windows/start.py')!r}], pathex=[{str(ROOT)!r}])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='KM-Toolkit',
          console=False, upx=False, target_arch='arm64')
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name='KM-Toolkit')
app = BUNDLE(coll, name='KM-Toolkit.app', icon={str(scratch/'km.icns')!r},
             bundle_identifier='de.km-motoren.toolkit', version={VERSION!r},
             info_plist={{'CFBundleVersion':'2.3.18','CFBundleShortVersionString':'2.3.0',
                          'NSLocalNetworkUsageDescription':
                          'Das Toolkit sucht das Gateway am gewählten ENET-Kabel nach deiner Bestätigung.'}})
""", encoding="utf-8")
    run(sys.executable, "-m", "PyInstaller", "--workpath", scratch / "work",
        "--distpath", scratch / "dist", spec)
    built = scratch / "dist" / (name + ".app")
    run("codesign", "--verify", "--deep", "--strict", built)
    run("ditto", built, package / built.name)
    shutil.copytree(ROOT / "LICENSES", package / "LICENSES")
    for doc in ("LICENSE.md", "docs/RC18.md"):
        shutil.copy2(ROOT / doc, package)
    source = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    if not source.exists():
        source = Path(sys.base_prefix) / "LICENSE.txt"
    shutil.copy2(source, package / "LICENSES/Python.txt")
    sums = {}
    for item in package.rglob("*"):
        if item.is_file() and not item.is_symlink():
            sums[item.relative_to(package).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    (package / "files.json").write_text(json.dumps(sums, sort_keys=True), encoding="utf8")
    archive = Path(str(package) + ".zip")
    run("ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", package, archive)
    restored = scratch / "restore"
    run("ditto", "-x", "-k", archive, restored)
    unpacked = restored / package.name
    for path, digest in sums.items():
        if hashlib.sha256((unpacked / path).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Archive content differs")
    checked = unpacked / built.name
    run("codesign", "--verify", "--deep", "--strict", checked)
    env = {k:v for k,v in os.environ.items() if not k.startswith(("PYTHON","VIRTUAL_ENV"))}
    env["PATH"] = "/usr/bin:/bin"
    subprocess.run([str(checked / "Contents/MacOS" / name), "--smoke-test"],
                   cwd=scratch, env=env, check=True, timeout=50)
    print("macOS smoke passed, ad hoc only, not notarized", len(sums), "files",
          hashlib.sha256(archive.read_bytes()).hexdigest(), archive.name)
    app.quit()


if __name__ == "__main__":
    main()
