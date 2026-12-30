"""Local BMW identification. No persistent transport, no diagnostic session."""
import hashlib
import ipaddress
import re
import socket
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QNetworkInterface as NIC
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QComboBox,QLineEdit,QCheckBox,
    QPushButton,QPlainTextEdit,QFileDialog,QHBoxLayout)
from .brand import STYLE,label

def vin(value):
    if not re.fullmatch(r"[A-HJ-NPR-Z0-9]{13}[0-9]{4}",value) or len(set(value))<4:
        raise ValueError("FIN fehlt oder ist unplausibel. 17 Zeichen ohne I, O, Q erforderlich.")
    return value

def reply(raw,expected):
    if (not 56<=len(raw)<=512 or int.from_bytes(raw[:4],"big")!=len(raw)-6
            or raw[4:15]!=b"\x00\x11DIAGADR10" or not re.fullmatch(rb"[0-9a-fA-F]{12}",raw[21:33])):
        raise ValueError("Unbekannte oder unvollständige Gateway-Antwort.")
    actual=vin(raw[39:56].decode("ascii","replace"))
    if actual!=vin(expected):
        raise ValueError("Abweichende FIN. Fahrzeug und Adresse prüfen.")
    return "Gateway-FIN stimmt überein (…"+actual[-4:]+"). Keine Baureihen- oder ECU-Bestätigung."

def cards():
    result={}
    for n in NIC.allInterfaces():
        if n.type()!=NIC.InterfaceType.Ethernet or not n.flags() & NIC.InterfaceFlag.IsRunning:
            continue
        for entry in n.addressEntries():
            ip=entry.ip().toString()
            if ip.startswith("169.254.") and entry.prefixLength()==16:
                result[(n.index(),ip)]=n.humanReadableName()[:64]+"  ·  "+ip
    return result

def request(card,target,expected,series,confirmed):
    if not confirmed or not re.fullmatch("F[0-9]{2}",series):
        raise ValueError("BMW F-Baureihe und direkten Anschluss bestätigen.")
    vin(expected)
    try:
        address=ipaddress.IPv4Address(target)
    except ValueError:
        raise ValueError("Bekannte IPv4-Adresse des Gateways eingeben.") from None
    local=cards()
    if (card not in local or not address.is_link_local or not 0<address.packed[2]<255
            or target in [ip for _,ip in local] or address.packed[-1] in (0,255)):
        raise ValueError("Aktiven direkten Ethernet-Anschluss und einzelne Link-Local-Adresse prüfen.")
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        s.setblocking(False)
        s.bind((card[1],0))
        if hasattr(socket,"IP_UNICAST_IF") or sys.platform=="win32":
            s.setsockopt(socket.IPPROTO_IP,getattr(socket,"IP_UNICAST_IF",31),card[0].to_bytes(4,"big"))
        s.connect((target,6811))
        if s.send(bytes.fromhex("000000000011"))!=6:
            raise OSError()
        return s
    except Exception:
        s.close()
        raise

def report(path,expected="",series=""):
    if expected:vin(expected)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Lokale Textdatei wählen.")
    with path.open("rb") as f:
        raw=f.read(1048577)
    if not raw or len(raw)>1048576:
        raise ValueError("Leere Datei oder größer als 1 MiB.")
    try:
        lines=raw.decode("utf-8-sig").splitlines()
    except UnicodeError:
        raise ValueError("UTF-8-Ausgabe von EdiabasTest erforderlich.") from None
    fields={"VARIANTE","SGBD","ECU","HW_NR","SW_NR","HW_NUMMER","SW_NUMMER",
        "HARDWARE_NR","SOFTWARE_NR","ZB_NR","AIF_ZB_NR","BAUREIHE","MODELL",
        "FG_NR","FIN","VIN","AIF_FG_NR","F_ORT_NR","F_ORT_TEXT","F_CODE","JOB_STATUS"}
    job=None
    ds=None
    seen={}
    suffixes=set()
    results=[]
    ids=set()
    for line in lines:
        if len(line)>2048 or len(results)>500:
            raise ValueError("Bericht zu umfangreich.")
        name,sep,value=line.partition(":")
        key=name.strip().upper()
        value=value.strip()
        if key.startswith(("ERROR OCCUR","JOB EXECUTION FAILED","RESOLVESGBDFILE FAILED")):
            raise ValueError("Jobfehler im Bericht. Keine sichere Zuordnung.")
        if not sep:continue
        if key=="JOB":
            if not re.fullmatch("[A-Za-z0-9_]{1,64}",value):
                raise ValueError("Unklarer Jobname.")
            job=value
            ds=None
            continue
        if key=="DATASET":
            if not job or not re.fullmatch("[0-9]{1,4}",value):
                raise ValueError("Datensatz ohne eindeutigen Job.")
            ds=(job,int(value))
            if ds in seen or len(seen)>=512:raise ValueError("Doppelte oder zu viele Datensätze.")
            seen[ds]=set()
            continue
        if key not in fields or ds is None or not value:continue
        if key in seen[ds] or not value.isprintable() or len(value)>128:
            raise ValueError("Mehrdeutiges oder ungültiges Ergebnisfeld.")
        seen[ds].add(key)
        if key=="JOB_STATUS":
            if value.upper()!="OKAY":raise ValueError("Jobstatus nicht OKAY.")
            continue
        if key in ("VIN","FIN","FG_NR","AIF_FG_NR"):
            if len(value)==7 and value.isalnum():
                suffixes.add(value)
                if expected and not expected.endswith(value):raise ValueError("Abweichende Kurz-FIN.")
                value="Kurz-FIN · nicht bestätigt"
            else:
                if expected and vin(value)!=expected:raise ValueError("Abweichende FIN.")
                suffixes.add(value[-7:])
                ids.add(("VIN",vin(value)))
                value="…"+value[-4:]
        if key in ("VARIANTE","ECU","SGBD","BAUREIHE"):
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}",value):
                raise ValueError("Ungültige Kennung.")
            if key=="BAUREIHE" and series and value.upper()!=series:raise ValueError("Abweichende Baureihe.")
            ids.add((key,value.upper()))
        results.append(f"{job}   /   {ds[1]}     {key}   {value}")
    if not results:raise ValueError("Keine unterstützten EdiabasTest-Ergebnisse (JOB / DATASET).")
    if len(suffixes)>1:raise ValueError("Abweichende Kurz-FIN.")
    if len(ids)!=len({k for k,v in ids}):raise ValueError("Widersprüchliche Identifikationen.")
    return "\n".join(["EdiabasTest · lokaler Import · keine Live-Verbindung",
        "Import UTC "+datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "SHA-256 "+hashlib.sha256(raw).hexdigest(),
        "Nur Protokollangaben. Keine automatische Zuordnung zum Katalog.",*results])

class BMW(QDialog):
    def __init__(self,parent,enet):
        super().__init__(parent)
        self.setStyleSheet(STYLE)
        self.resize(755,585)
        self.setWindowTitle("KM BMW Toolkit · Identifikation")
        self.sock=None
        self.checking=False
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(24,20,24,20)
        layout.addWidget(label("BMW    /    "+("ENET   ·   EINZELABFRAGE" if enet else "EDIABASTEST   ·   OFFLINE"),"accent"))
        layout.addWidget(label("Fahrzeug prüfen" if enet else "Diagnosebericht lesen","title",True))
        self.model=QComboBox()
        self.model.addItem("Fahrzeug auswählen" if enet else "Bericht ohne Modellabgleich","")
        from .catalog import REFERENCE
        for series,model in sorted({(r.series,r.model) for r in REFERENCE if r.brand=="BMW" and (not enet or re.fullmatch("F[0-9]{2}",r.series))}):
            self.model.addItem("BMW "+series+"   /   "+model,series)
        self.fin=QLineEdit()
        self.fin.setMaxLength(32)
        self.fin.setPlaceholderText("Erwartete FIN · nur lokal"+("" if enet else " · optional"))
        self.card=QComboBox()
        self.target=QLineEdit()
        self.target.setPlaceholderText("Bekannte Gateway-IP aus deiner Konfiguration · 169.254.x.x")
        self.confirm=QCheckBox("Direktes ENET-Kabel und eigenes Fahrzeug angeschlossen. Adresse geprüft.")
        self.result=QPlainTextEdit()
        self.result.setReadOnly(True)
        self.go=QPushButton("FIN einmal abgleichen" if enet else "EdiabasTest-Text öffnen")
        self.go.setObjectName("main")
        self.go.clicked.connect(self.start if enet else self.read)
        for w in (self.model,self.fin):layout.addWidget(w)
        if enet:
            layout.addWidget(label("Nur direkter F-Baureihen-Anschluss · Hardwaretest offen. Keine ECU-Suche.","muted",True))
            for w in (self.card,self.target,self.confirm):layout.addWidget(w)
            self.refresh=QPushButton("Ethernet aktualisieren")
            self.refresh.clicked.connect(self.reload)
            self.reload()
        else:
            layout.addWidget(label("UTF-8 mit JOB und DATASET · bis 1 MiB. Quelle und Messzeit selbst prüfen.","muted",True))
            self.result.setPlainText("Keine Datei geladen. K+DCAN wird nicht geöffnet.")
        layout.addWidget(self.result,1)
        row=QHBoxLayout()
        layout.addLayout(row)
        if enet:row.addWidget(self.refresh)
        row.addStretch()
        close=QPushButton("Schließen")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        row.addWidget(self.go)
        for sig in (self.model.currentIndexChanged,self.fin.textChanged,self.target.textChanged,self.card.currentIndexChanged):
            sig.connect(self.reset)
        self.confirm.toggled.connect(self.consent)

    def consent(self,on):
        if not on:self.stop("Abgebrochen · keine Verbindung.")

    def reload(self):
        self.reset()
        self.card.clear()
        self.card.addItem("Ethernet auswählen",None)
        for key,name in cards().items():self.card.addItem(name,key)
        self.result.setPlainText("Keine aktive Ethernet-Schnittstelle mit 169.254.x.x/16." if self.card.count()==1 else "Keine Abfrage gestartet.")

    def stop(self,msg):
        self.timer.stop()
        if self.sock is not None:
            self.sock.close()
            self.sock=None
        if self.checking:
            from .link_ui import publish
            publish(self,"fail","ENET","FIN-Abgleich nicht abgeschlossen.")
            self.checking=False
        self.go.setEnabled(True)
        self.result.setPlainText(msg)

    def reset(self):
        self.confirm.setChecked(False)
        self.stop("Keine aktuelle Antwort.")

    def done(self,n):
        self.reset()
        self.fin.clear()
        super().done(n)

    def read(self):
        self.reset()
        name=QFileDialog.getOpenFileName(self,"EdiabasTest", "", "Text (*.txt *.log)")[0]
        if not name:return
        try:self.stop(report(Path(name),self.fin.text().strip().upper(),self.model.currentData()))
        except ValueError as e:self.stop(str(e))
        except OSError:self.stop("Datei nicht lesbar.")

    def start(self):
        from .link_ui import publish
        self.stop("Warte auf Gateway …")
        self.checking=True
        publish(self,"search","ENET","FIN-Abgleich an gewählter Adresse.")
        try:
            self.sock=request(self.card.currentData(),self.target.text().strip(),
                self.fin.text().strip().upper(),self.model.currentData(),self.confirm.isChecked())
            self.deadline=time.monotonic()+2
            self.go.setEnabled(False)
            self.timer.start(40)
        except ValueError as e:self.stop(str(e))
        except OSError:self.stop("Anschluss oder Ziel nicht erreichbar.")

    def poll(self):
        if self.sock is None:return
        try:
            if time.monotonic()>=self.deadline:
                self.stop("Zeitüberschreitung · keine bestätigte Antwort.")
                return
            raw=self.sock.recv(513)
            if self.card.currentData() not in cards():raise OSError()
            text=reply(raw,self.fin.text().strip().upper())
            self.checking=False
            from .link_ui import publish
            publish(self,"done","ENET","Gateway-FIN geprüft. Keine ECU-Liste.",self.card.currentData())
            self.stop(text+"\nEinzelabfrage beendet · "+datetime.now().strftime("%H:%M:%S"))
        except BlockingIOError:pass
        except ValueError as e:self.stop(str(e))
        except OSError:self.stop("Verbindung verloren. Keine aktuelle Antwort.")
