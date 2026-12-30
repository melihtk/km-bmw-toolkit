"""Explicit stable-channel checks. Only validated packages reach the setup handoff."""
from datetime import datetime
import os
from pathlib import Path
import sys
from urllib.error import HTTPError
from PySide6.QtCore import QSettings,QThread,Signal,Qt
from PySide6.QtWidgets import (QApplication,QDialog,QVBoxLayout,QHBoxLayout,QPushButton,
    QCheckBox,QPlainTextEdit,QProgressBar)
from . import releases
from .brand import STYLE,label

def enabled():
    return bool(releases.TRUSTED_SIGNERS and os.name=="nt" and getattr(sys,"frozen",False))

def blocked(home):
    return bool(home.reading or getattr(home.manager,"_scanning",False)
                or home.manager.paths or QApplication.overrideCursor() is not None)

def settings():
    return QSettings("KM","Toolkit Updates")

def last():
    return str(settings().value("stable/"+releases.VERSION,"Noch nicht geprüft"))[:128]

class Job(QThread):
    progress=Signal(int)
    def __init__(self,parent,operation,info=None,path=None):
        super().__init__(parent)
        self.operation,self.info,self.path=operation,info,path
        self.result=self.error=None

    def run(self):
        try:
            if self.operation=="check":
                self.result=releases.latest()
            elif self.operation=="stage" and enabled():
                self.result=releases.stage(self.info,Path(os.environ["LOCALAPPDATA"])/"KM-Updates",
                    lambda n,total:self.progress.emit(n*100//total))
            elif self.operation=="launch" and enabled():
                releases.launch(self.path,self.info)
            else:raise ValueError("Keine Freigabe für das Setup.")
        except HTTPError as exc:
            self.error=("Kein stabiles Release auf GitHub abrufbar (404)." if exc.code==404 and self.operation=="check"
                        else f"GitHub nicht verfügbar (HTTP {exc.code}).")
        except ValueError as exc:
            self.error=str(exc)[:180] if self.operation!="launch" else "Startprüfung fehlgeschlagen. Setup nicht gestartet."
        except Exception:
            self.error=("GitHub nicht erreichbar. Netzwerk und Uhrzeit prüfen." if self.operation=="check"
                        else "Paketprüfung oder Start fehlgeschlagen. Bisherige Version bleibt erhalten.")

class Updates(QDialog):
    def __init__(self,home):
        super().__init__(home)
        self.home=home
        self.info=self.path=self.job=None
        self.setWindowTitle("KM   /   Software-Updates")
        self.setStyleSheet(STYLE)
        self.resize(690,475)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(26,24,26,22)
        layout.setSpacing(14)
        layout.addWidget(label("GITHUB    /    STABILE VERSIONEN","accent"))
        layout.addWidget(label("Software aktualisieren","title"))
        layout.addWidget(label("Aktiv   "+releases.VERSION+"     ·     "+releases.REPO,"muted"))
        self.status=label(last(),"heading",True)
        layout.addWidget(self.status)
        self.notes=QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setPlainText("Die Prüfung fragt ausschließlich öffentliche Release-Daten bei GitHub ab. Es werden keine Fahrzeugdateien übertragen.")
        layout.addWidget(self.notes,1)
        self.bar=QProgressBar()
        self.bar.hide()
        layout.addWidget(self.bar)
        self.confirm=QCheckBox("Fahrzeug getrennt und alle Arbeiten beendet")
        self.confirm.toggled.connect(self.buttons)
        layout.addWidget(self.confirm)
        row=QHBoxLayout()
        layout.addLayout(row)
        self.exit_button=QPushButton("Schließen")
        self.exit_button.clicked.connect(self.reject)
        row.addWidget(self.exit_button)
        row.addStretch()
        self.check=QPushButton("Updates prüfen")
        self.check.setObjectName("main")
        self.check.clicked.connect(lambda:self.start("check"))
        row.addWidget(self.check)
        self.install=QPushButton()
        self.install.clicked.connect(lambda:self.start("launch" if self.path else "stage"))
        row.addWidget(self.install)
        self.buttons()

    def buttons(self):
        self.check.setEnabled(not self.job)
        self.exit_button.setEnabled(not self.job)
        show=bool(self.info and enabled())
        self.confirm.setVisible(show)
        self.install.setVisible(show)
        self.confirm.setEnabled(not self.job)
        self.install.setEnabled(bool(show and self.confirm.isChecked() and not self.job))
        self.install.setText("Setup starten" if self.path else "Laden und prüfen")

    def start(self,op):
        if self.job:return
        if blocked(self.home):
            self.status.setText("Zuerst Diagnose beenden und Dateiauswahl leeren.")
            return
        if op!="check" and (not self.info or not enabled() or not self.confirm.isChecked()):return
        if op=="check":
            self.path=self.info=None
            self.notes.clear()
        self.status.setText({"check":"GitHub wird geprüft …","stage":"Signatur und Paket werden geprüft …",
                             "launch":"Abschließende Prüfung …"}[op])
        self.bar.setRange(0,0)
        self.bar.show()
        self.job=Job(self,op,self.info,self.path)
        self.job.progress.connect(self.progress)
        self.job.finished.connect(self.finish)
        self.buttons()
        self.job.start()

    def progress(self,n):
        self.bar.setRange(0,100)
        self.bar.setValue(n)

    def finish(self):
        job=self.job
        self.job=None
        job.deleteLater()
        self.bar.hide()
        self.confirm.setChecked(False)
        if job.error:
            message=job.error
            self.info=self.path=None
            self.notes.setPlainText("Keine Installation. Die bisherige Version bleibt verfügbar.")
        elif job.operation=="check":
            self.info=job.result
            if not self.info:
                message="Keine neuere stabile Version."
                self.notes.setPlainText("GitHub hat keine neuere stabile Version gemeldet.")
            else:
                message="Version "+self.info["version"]+" gemeldet"
                policy=("Download erst nach Bestätigung. Signiertes Manifest und Setup werden lokal geprüft." if enabled()
                        else "Installation gesperrt. Dieser Build hat keine aktive Windows-Herausgeberfreigabe.")
                self.notes.setPlainText(policy+"\n\nHinweise von GitHub\n"+self.info["notes"]+"\n\nSHA-256 laut GitHub\n"+self.info["sha"])
        elif job.operation=="stage":
            self.path=job.result
            message="Paket geprüft · Start bestätigen"
            self.notes.setPlainText("Manifest, Herausgebersignatur und SHA-256 geprüft. Vor dem Start werden vorhandene KM-Profildaten lokal gesichert. Andere KM-Fenster schließen.")
        else:
            self.path=self.info=None
            message="Setup gestartet · Installation noch offen"
            self.notes.setPlainText("Toolkit schließen. Die neue Version erst nach Abschluss über ihren eigenen Startmenüeintrag öffnen.")
        if job.operation=="check":
            message=datetime.now().strftime("%d.%m.%Y %H:%M")+"   ·   "+message
            settings().setValue("stable/"+releases.VERSION,message[:128])
            self.home.last_check.setText(message)
        self.status.setText(message)
        self.buttons()

    def reject(self):
        if not self.job:super().reject()

    def closeEvent(self,event):
        if self.job:event.ignore()
        else:super().closeEvent(event)
