"""Windows per-user installer. Version directories never replace user data."""
import sys
import ctypes
import base64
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


def prepare(root, payload, expected, probe, progress=lambda *args:None):
    progress(5,"Paketintegrität prüfen")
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
            items=archive.infolist()
            for i,item in enumerate(items):
                archive.extract(item,stage)
                progress(15+int(55*(i+1)/len(items)),"Programmdateien entpacken")
        exe=stage/"KM-BMW-Toolkit.exe"
        if not exe.is_file():
            raise ValueError("Programmdatei fehlt")
        progress(75,"Programmstart prüfen")
        probe(exe)
        stage.rename(dest)
    return dest/exe.name


def known(folder):
    buf=ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None,folder,None,0,buf)!=0 or not buf.value:
        raise OSError("Windows-Benutzerordner fehlt")
    return Path(buf.value)


def shortcut(folder,exe):
    exe=exe.resolve(strict=True)
    folder.mkdir(parents=True,exist_ok=True)
    final=folder/"KM BMW Toolkit RC19.1.lnk"
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        link=Path(tmp)/"new.lnk"
        cmd=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        script="""$ErrorActionPreference='Stop'
$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:KM_LINK)
$s.TargetPath=$env:KM_TARGET
$s.WorkingDirectory=Split-Path -LiteralPath $env:KM_TARGET
$s.IconLocation=$env:KM_TARGET+',0'
$s.Save()"""
        subprocess.run([str(cmd),"-NoProfile","-NonInteractive","-Command",script],
            env=dict(os.environ,KM_LINK=str(link),KM_TARGET=str(exe)),check=True,
            timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
        if final.exists():
            backup=folder/("KM BMW Toolkit vor "+VERSION+".lnk")
            with backup.open("xb") as out, final.open("rb") as src:
                shutil.copyfileobj(src,out)
        os.replace(link,final)


from PySide6.QtCore import QThread,Signal,Qt
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QPushButton,
                               QCheckBox,QProgressBar,QFrame,QScrollArea)
from kmtoolkit.brand import STYLE,icon,label,mark

def install(root,desktop,progress,folders=None):
    base=Path(__file__).resolve().parent
    exe=prepare(root,base/"payload.zip",(base/"payload.sha256").read_text().strip(),
                lambda path:subprocess.run([str(path),"--smoke-test"],cwd=path.parent,timeout=90,check=True,
                    env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1",QT_QPA_PLATFORM="offscreen")),progress)
    warnings=[]
    for name,folder in [("Startmenü",2)]+([("Desktop",16)] if desktop else []):
        progress(90 if folder==2 else 96,name+" einrichten")
        try:
            shortcut(known(folder) if folders is None else folders[folder],exe)
        except Exception as error:
            warnings.append(name+" nicht eingerichtet · "+str(error))
    return warnings

def verified_link(folder,exe):
    # Resolve while the file still exists. Windows can expand short paths and
    # track moves, causing a stale or unexpected target after a directory rename.
    link=folder/"KM BMW Toolkit RC19.1.lnk"
    if not link.is_file() or link.is_symlink():return None
    original=digest(link)
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    code="""$ErrorActionPreference='Stop'
$link=(New-Object -ComObject WScript.Shell).CreateShortcut($env:KM_LINK)
if($link.Arguments -or !$link.TargetPath){exit 7}
[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($link.TargetPath))"""
    answer=subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",code],
                          env=dict(os.environ,KM_LINK=str(link)),timeout=15,check=True,
                          capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    target=Path(base64.b64decode(answer.stdout.strip(),validate=True).decode("utf-16-le"))
    if target not in (exe,exe.resolve(strict=True)) or digest(link)!=original:
        raise ValueError("Verknüpfungsziel stimmt nicht überein")
    return link,original


def remove(root,progress,folders=None):
    """Retire only our version. Unknown files remain in a separate recovery directory."""
    base=Path(__file__).resolve().parent
    payload=base/"payload.zip"
    dest=root/VERSION
    if not dest.is_dir() or dest.is_symlink() or dest.resolve()!=root.resolve()/VERSION:
        raise ValueError("Versionsordner nicht eindeutig")
    if digest(payload)!=(base/"payload.sha256").read_text().strip():
        raise ValueError("Paket beschädigt")
    progress(5,"Programmdateien vergleichen")
    manifest={}
    with zipfile.ZipFile(payload) as archive:
        for entry in archive.infolist():
            file=dest/entry.filename
            if (not file.is_file() or file.is_symlink() or file.resolve()!=dest.resolve()/entry.filename
                    or file.stat().st_size!=entry.file_size):
                raise ValueError("Paket oder installierte Dateien weichen ab. Keine automatische Entfernung.")
            with archive.open(entry) as src:
                value=hashlib.file_digest(src,"sha256").hexdigest()
            if digest(file)!=value:
                raise ValueError("Datei geändert. Alle Dateien bleiben erhalten.")
            manifest[entry.filename]=value
    if "KM-BMW-Toolkit.exe" not in manifest:raise ValueError("Anwendung fehlt")
    links=[]
    notes=[]
    for folder in (2,16):
        try:
            candidate=verified_link(known(folder) if folders is None else folders[folder],dest/"KM-BMW-Toolkit.exe")
            if candidate:links.append(candidate)
        except Exception:notes.append("Abweichende oder gesperrte Verknüpfung erhalten.")
    progress(48,"Version deaktivieren")
    recovery=Path(tempfile.mkdtemp(prefix="Daten-"+VERSION+"-",dir=root))
    retired=recovery/"Dateien"
    try:dest.rename(retired)
    except OSError:
        recovery.rmdir()
        raise
    for link,expected in links:
        try:
            if link.is_symlink() or digest(link)!=expected:raise ValueError()
            link.unlink()
        except (OSError,ValueError):notes.append("Abweichende oder gesperrte Verknüpfung erhalten.")
    progress(65,"Nur geprüfte Programmdateien entfernen")
    dirs={retired}
    for name,value in manifest.items():
        file=retired/name
        try:
            if file.resolve()==retired.resolve()/name and digest(file)==value:
                file.unlink()
                dirs.update(p for p in file.parents if retired in p.parents)
        except OSError:pass
    for folder in sorted(dirs,key=lambda p:len(p.parts),reverse=True):
        try:folder.rmdir()
        except OSError:pass
    try:recovery.rmdir()
    except OSError:notes.append("Übrige Dateien gesichert in "+str(recovery))
    return notes


def package_check():
    """Exercise the actual bundled payload and links only in an isolated temporary tree."""
    with tempfile.TemporaryDirectory(prefix="KM Test ") as td:
        root=Path(td)/"Werkstatt ä"
        folders={2:root/"Start",16:root/"Desktop"}
        root.mkdir()
        old=root/"Vorversion"
        old.write_text("unchanged")
        quiet=lambda *_:None
        if install(root,True,quiet,folders):return 10
        dest=root/VERSION
        if not (dest/"KM-BMW-Toolkit.exe").is_file():return 11
        if not all((x/"KM BMW Toolkit RC19.1.lnk").is_file() for x in folders.values()):return 12
        try:
            for folder in folders.values():
                if not verified_link(folder,dest/"KM-BMW-Toolkit.exe"):return 17
        except ValueError:return 18
        except subprocess.SubprocessError:return 19
        if any(dest.rglob("KM-Diagnose.html")):return 13
        (dest/"Bericht.txt").write_text("keep")
        try:install(root,False,quiet,folders)
        except FileExistsError:pass
        else:return 14
        remove(root,quiet,folders)
        if dest.exists():return 15
        if any((x/"KM BMW Toolkit RC19.1.lnk").exists() for x in folders.values()):return 20
        saved=list(root.rglob("Bericht.txt"))
        if old.read_text()!="unchanged" or len(saved)!=1 or saved[0].read_text()!="keep":return 16
        return 0


class Worker(QThread):
    step=Signal(int,str)
    def run(self):
        try:
            self.notes=remove(self.root,self.step.emit) if self.removing else install(self.root,self.desktop,self.step.emit)
        except Exception as exc:
            self.failure=str(exc) or type(exc).__name__

class Wizard(QWidget):
    def __init__(self,root):
        super().__init__()
        self.root=root
        self.worker=None
        self.removing=(root/VERSION/'KM-BMW-Toolkit.exe').is_file()
        self.setWindowTitle("KM BMW Toolkit   /   Installation "+VERSION)
        self.setWindowIcon(icon())
        self.setStyleSheet(STYLE)
        self.resize(828,548)
        outer=QHBoxLayout(self)
        outer.setContentsMargins(18,18,18,18)
        outer.setSpacing(22)
        rail=QFrame()
        rail.setObjectName("panel")
        rail.setFixedWidth(206)
        left=QVBoxLayout(rail)
        left.setContentsMargins(20,24,14,22)
        logo=label("")
        logo.setPixmap(mark(60))
        left.addWidget(logo)
        left.addWidget(label("KM Werkstatt","heading"))
        left.addSpacing(24)
        self.steps=[]
        for text in ["Willkommen","Ziel & Optionen","Übersicht","Installation"]:
            item=label("")
            self.steps.append((item,text))
            left.addWidget(item)
            left.addSpacing(12)
        left.addStretch()
        left.addWidget(label(VERSION+"   /   x64","muted"))
        outer.addWidget(rail)
        right=QVBoxLayout()
        outer.addLayout(right,1)
        area=QScrollArea()
        area.setFrameShape(QFrame.NoFrame)
        area.setWidgetResizable(True)
        body=QWidget()
        area.setWidget(body)
        right.addWidget(area,1)
        layout=QVBoxLayout(body)
        layout.setSpacing(17)
        layout.setContentsMargins(3,27,8,8)
        self.top=label("","accent")
        self.title=label("","title",True)
        self.detail=label("","muted",True)
        self.location=label("","heading",True)
        self.desktop=QCheckBox("Auch auf dem Desktop anzeigen")
        self.confirm=QCheckBox("Fahrzeug getrennt und alle KM-Fenster geschlossen")
        self.bar=QProgressBar()
        self.bar.setTextVisible(False)
        for w in (self.top,self.title,self.detail,self.location,self.desktop,self.confirm,self.bar):
            layout.addWidget(w)
        layout.addStretch()
        controls=QHBoxLayout()
        right.addLayout(controls)
        self.cancel=QPushButton("Abbrechen")
        self.cancel.clicked.connect(self.close)
        self.back=QPushButton("Zurück")
        self.back.clicked.connect(lambda:self.show_step(self.index-1))
        self.go=QPushButton()
        self.go.setObjectName("main")
        self.go.clicked.connect(self.advance)
        self.confirm.toggled.connect(self.go.setEnabled)
        controls.addWidget(self.cancel)
        controls.addStretch()
        controls.addWidget(self.back)
        controls.addWidget(self.go)
        self.show_step(0)

    def show_step(self,i):
        self.index=i
        for n,(item,text) in enumerate(self.steps):
            item.setText(f"{n+1:02}    "+text)
            item.setStyleSheet("color:#ff6573;font-weight:bold" if i==n else "color:#b4bac6")
        self.top.setText(f"WINDOWS   /   SCHRITT {i+1} VON 4")
        self.title.setText(["Willkommen bei KM","Wo wird installiert?","Bereit zur Installation?","Installation läuft"][i])
        self.detail.setText([
            "Mit dem KM Fahrzeug-Toolkit kannst du Diagnosedaten lesen, lokale ECU-Dateien vergleichen und Berichte sichern.\n\n"+
            "Die Einrichtung gilt nur für dein Windows-Konto. Ältere Versionen bleiben erhalten. Eigene Daten vor dem Wechsel in der App sichern.\n\nInstalliere nur Pakete aus geprüfter Quelle. Bis zum Klick auf „Installieren“ kannst du ohne Änderungen abbrechen.",
            "Der feste Versionsordner schützt deine bisherigen Installationen. Im Startmenü erhält RC19.1 einen eigenen Eintrag. Für den Rückweg die ältere Version direkt starten.",
            "Nur für dieses Konto  ·  Startmenü"+("  +  Desktop" if self.desktop.isChecked() else "")+"\n\nDie Paketprüfung und ein Starttest erfolgen vor der Übernahme.",
            "Paket vorbereiten …"][i])
        self.location.setText(str(self.root/VERSION))
        self.location.setVisible(i in (1,2))
        self.confirm.setChecked(False)
        self.confirm.setVisible(i==2)
        self.desktop.setVisible(i==1)
        self.back.setVisible(i in (1,2))
        self.bar.setVisible(i==3)
        self.cancel.setVisible(i<3)
        self.go.setText(["Weiter   →","Weiter   →","Installieren","Bitte warten"][i])
        if self.removing:
            self.desktop.hide()
            self.title.setText(["RC19.1 verwalten","Programmdateien prüfen","RC19.1 deinstallieren?","RC19.1 wird entfernt"][i])
            self.detail.setText("Nur diese Version und ihre zugehörigen Verknüpfungen werden entfernt. Zusätzliche Dateien bleiben im Datenordner neben der Version. Bei Änderungen an Programmdateien bricht die Prüfung ab. Zum Wiederherstellen dieses Setup erneut starten.")
            if i==2:self.go.setText("Deinstallieren")
        self.go.setEnabled(i<2)

    def advance(self):
        if self.index==4:
            self.close()
        elif self.index<2:
            self.show_step(self.index+1)
        elif self.index==2 and self.confirm.isChecked():
            self.show_step(3)
            job=self.worker=Worker(self)
            job.root=self.root
            job.removing=self.removing
            job.desktop=self.desktop.isChecked()
            job.failure=None
            job.step.connect(self.progress)
            job.finished.connect(self.finish)
            job.start()

    def progress(self,n,text):
        self.bar.setValue(n)
        self.detail.setText(text)

    def finish(self):
        self.index=4
        self.top.setText("KM BMW TOOLKIT   /   "+VERSION)
        if self.worker.failure:
            self.title.setText("Entfernen gestoppt" if self.removing else "Installation gestoppt")
            self.detail.setText(self.worker.failure+"\n\nVorversionen bleiben erhalten. Prüfe Zielordner und Paket, bevor du erneut startest.")
            self.bar.hide()
        elif self.removing:
            self.title.setText("RC19.1 entfernt")
            self.detail.setText("\n".join(self.worker.notes) or "Andere Versionen bleiben verfügbar.")
            self.bar.setValue(100)
        else:
            self.title.setText("Installiert mit Hinweis" if self.worker.notes else "Installation abgeschlossen")
            self.detail.setText("\n".join(self.worker.notes) or "Öffne KM BMW Toolkit RC19.1 über das Startmenü.")
            self.location.setText(str(self.root/VERSION/"KM-BMW-Toolkit.exe"))
            self.location.show()
            self.bar.setValue(100)
        self.go.setText("Schließen")
        self.go.setEnabled(True)

    def closeEvent(self,event):
        if self.index==3:event.ignore()
        else:super().closeEvent(event)

def main():
    if '--package-check' in sys.argv:return package_check()
    app=QApplication([])
    app.setStyle("Fusion")
    try:
        root=known(28)/"Programs"/"KM BMW Toolkit"
    except OSError:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(None,"KM Setup","Windows-Benutzerordner fehlt. Installation abgebrochen.")
        return 1
    window=Wizard(root)
    if "--smoke-test" in sys.argv:
        from PySide6.QtCore import QTimer
        window.setAttribute(Qt.WA_DontShowOnScreen)
        def check():
            window.go.click()
            window.go.click()
            valid=window.index==2 and not window.go.isEnabled() and not window.worker
            window.cancel.click()
            app.exit(0 if valid else 5)
        QTimer.singleShot(100,check)
        window.show()
        return app.exec()
    window.show()
    app.exec()
    return int(bool(window.worker and window.worker.failure))

if __name__=="__main__":
    raise SystemExit(main())
