"""Windows per-user installer. Version directories never replace user data."""
import ctypes
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from kmtoolkit.releases import VERSION


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def prepare(root, payload, expected, probe):
    if digest(payload)!=expected:
        raise ValueError("Paket beschädigt")
    root.mkdir(parents=True,exist_ok=True)
    dest=root/VERSION
    if dest.exists():
        raise FileExistsError("Version bereits vorhanden. Vorhandene Installation bleibt erhalten.")
    with tempfile.TemporaryDirectory(dir=root,prefix="stage-") as tmp:
        stage=Path(tmp)/"app"
        stage.mkdir()
        with zipfile.ZipFile(payload) as archive:
            for item in archive.infolist():
                if ":" in item.filename or "\\" in item.filename or not (stage/item.filename).resolve().is_relative_to(stage.resolve()):
                    raise ValueError("Ungültiger Archivpfad")
            archive.extractall(stage)
        exe=stage/"KM-BMW-Toolkit.exe"
        if not exe.is_file():
            raise ValueError("Programmdatei fehlt")
        probe(exe)
        stage.rename(dest)
    return dest/exe.name


def known(folder):
    buf=ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None,folder,None,0,buf)!=0 or not buf.value:
        raise OSError("Windows-Benutzerordner fehlt")
    return Path(buf.value)


def shortcut(folder,exe):
    folder.mkdir(parents=True,exist_ok=True)
    final=folder/"KM BMW Toolkit RC7.lnk"
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        link=Path(tmp)/"new.lnk"
        cmd=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        script="""$ErrorActionPreference='Stop'
$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:KM_LINK)
$s.TargetPath=$env:KM_TARGET
$s.WorkingDirectory=Split-Path -LiteralPath $env:KM_TARGET
$s.Save()"""
        subprocess.run([str(cmd),"-NoProfile","-NonInteractive","-Command",script],
            env=dict(os.environ,KM_LINK=str(link),KM_TARGET=str(exe)),check=True,
            timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
        if final.exists():
            backup=folder/("KM BMW Toolkit vor "+VERSION+".lnk")
            with backup.open("xb") as out, final.open("rb") as src:
                shutil.copyfileobj(src,out)
        os.replace(link,final)


def main():
    from tkinter import Tk,messagebox
    ui=Tk()
    ui.withdraw()
    title="KM BMW Toolkit "+VERSION
    try:
        if not messagebox.askyesno(title,"Lokal installieren und Startmenü anlegen? Alle KM-Fenster schließen, Fahrzeug trennen und laufende Arbeiten beenden. Nur bei geprüfter Herkunft fortfahren.",default="no"):
            return
        desktop=messagebox.askyesno(title,"Zusätzlich Desktop-Verknüpfung anlegen?",default="no")
        base=Path(__file__).resolve().parent
        root=known(28)/"Programs"/"KM BMW Toolkit"
        exe=prepare(root,base/"payload.zip",(base/"payload.sha256").read_text().strip(),
                    lambda path:subprocess.run([str(path),"--smoke-test"],cwd=path.parent,timeout=90,check=True))
        shortcut(known(2),exe)
        if desktop:
            try:
                shortcut(known(16),exe)
            except Exception as error:
                messagebox.showwarning(title,"Startmenü aktiv. Desktop-Verknüpfung nicht aktualisiert. "+str(error))
        messagebox.showinfo(title,"Startmenü eingerichtet. Vorversionen bleiben im Versionsordner.\n"+str(exe))
    except Exception as error:
        messagebox.showerror(title,"Einrichtung abgebrochen. Vorversion über ihren Versionsordner öffnen.\n"+str(error))
        raise SystemExit(1)


if __name__=="__main__":
    main()
