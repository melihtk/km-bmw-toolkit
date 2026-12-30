"""Windows-local discovery. No traffic, device opens, DLL loads or target guesses."""
import os,subprocess
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QTimer
from . import adapters
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,
    QPushButton,QPlainTextEdit)
from .brand import STYLE,label

METHODS={
    "file":("Offline · ECU-Datei","Eine eigene Originaldatei oder eine autorisierte Kopie lokal prüfen. Dafür brauchst du keinen Adapter."),
    "elm":("ELM327 / vLinker · serieller COM-Port","Schritt 1   ·   USB-Hinweis und Herstellerangaben abgleichen. Schritt 2   ·   COM und Baudrate bestätigen. Erst ATI, dann Einzelabfrage. BLE ohne COM ist nicht geeignet."),
    "carly":("Carly · Bericht","Kein direkter Carly-Treiber. Aus dem eigenen Carly-Bericht standardisierte P-, B-, C- oder U-Codes einzeln übernehmen. Interne Hexcodes bleiben offen."),
    "opcom":("Opel OP-COM · Bericht","Im Originalprogramm Fehler als Text speichern. Im Bericht OP-COM wählen. Kein direkter Zugriff auf die OP-COM-Hardware."),
    "vag":("VW / Audi · VCDS-Bericht","Auto-Scan als Text einlesen. Nur erkannte Adressblöcke und standardisierte Codezeilen werden ausgewertet."),
    "ble":("vLinker · BLE oder WLAN ohne COM-Port","Kein direkter BLE- oder WLAN-Transport. Berichte lokal auswerten. Nur bei dokumentiertem virtuellem COM-Port mit ELM-Modus den seriellen Weg verwenden."),
    "enet":("BMW ENET","Steuergeräte, Softwarestände und Fehlerspeicher einer F-Reihe direkt am ENET-Kabel lesen. F22 zusätzlich mit I-Stufe. WLAN nur mit bestätigtem NBT Evo. Alternativ FIN einer F-Reihe an bekannter Gateway-IP abgleichen."),
    "kcan":("BMW K+DCAN","K-CAN im Fahrzeug ist nicht das K+DCAN-Diagnosekabel. Ein USB-Treiber kann einen COM-Port bereitstellen. Der BMW-Protokolltreiber fehlt in dieser Version. Diesen Anschluss nicht als ELM327 verwenden."),
    "icom":("BMW ICOM","ICOM nutzt eine eigene Schnittstelle über LAN. Die PC-Prüfung erkennt keine ICOM-Geräte. Diese Version enthält keinen ICOM-Client."),
    "j2534":("J2534 · Pass-Thru","Windows kann registrierte Pass-Thru-Treiber auflisten. Die Registrierung bestätigt keine angeschlossene Hardware. Keine Treiber-DLL wird geladen."),
    "external":("Externes Lesegerät","Für ein vollständiges Original sind je nach ECU ein freigegebenes Lesegerät und ein passendes Verfahren nötig. Nur die bereits ausgelesene Datei importieren. Kein direkter Gerätezugriff.")
}

def registered():
    import winreg
    found=set()
    for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
        for branch in ("PassThruSupport.04.04","PassThruSupport.05.00"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,"SOFTWARE\\"+branch,0,winreg.KEY_READ|view) as key:
                    for i in range(min(64,winreg.QueryInfoKey(key)[0])):
                        name=winreg.EnumKey(key,i)
                        if name.isprintable():found.add(name[:96])
            except FileNotFoundError:continue
    return sorted(found)

def ethernet():
    from PySide6.QtNetwork import QNetworkInterface as NIC
    return [n.humanReadableName()[:96] for n in NIC.allInterfaces()
            if n.type()==NIC.InterfaceType.Ethernet and n.humanReadableName().isprintable()][:32]

def inspect_local(key):
    if key not in ("enet","icom","elm","kcan","j2534"):raise ValueError("Kein Adapter")
    if os.name!="nt":return "Die lokale Adapterprüfung ist nur unter Windows verfügbar."
    if key in ("elm","kcan"):
        from .diagnosis import ports
        name,values="COM-Ports",ports()
    elif key=="j2534":
        name,values="J2534-Registrierungen",registered()
    else:
        name,values="Ethernet-Schnittstellen (auch virtuelle möglich)",ethernet()
    return name+"   ·   "+(", ".join(values) or "Keine Einträge gefunden")+"\nNur lokale Hinweise. Keine Fahrzeugantwort."

class Connections(QDialog):
    def __init__(self,parent,key):
        super().__init__(parent)
        self.setWindowTitle("KM   /   Verbindungsassistent")
        self.setStyleSheet(STYLE)
        self.resize(736,530)
        v=QVBoxLayout(self)
        v.setContentsMargins(26,24,26,22)
        v.setSpacing(14)
        self.transport=label("VERBINDUNG    /    NICHT VERBUNDEN","accent",True)
        v.addWidget(self.transport)
        v.addWidget(label("Adapter & Schnittstelle","title",True))
        self.choice=QComboBox()
        for k,profile in adapters.PROFILES.items():self.choice.addItem(profile.group+"   /   "+METHODS[k][0],k)
        self.choice.setCurrentIndex(self.choice.findData(key))
        v.addWidget(self.choice)
        self.help=label("","muted",True)
        v.addWidget(self.help)
        self.summary=label("Lokale USB-Erkennung unter Windows · keine Portöffnung.","muted",True)
        v.addWidget(self.summary)
        self.result=QPlainTextEdit()
        self.result.setReadOnly(True)
        v.addWidget(self.result,1)
        row=QHBoxLayout()
        v.addLayout(row)
        self.check=QPushButton("PC prüfen")
        self.check.clicked.connect(self.detect)
        row.addWidget(self.check)
        self.bmw=QPushButton()
        self.bmw.clicked.connect(self.identify)
        row.addWidget(self.bmw)
        self.f22=QPushButton("F22 · I-Stufe && WLAN")
        self.f22.setObjectName("main")
        self.f22.clicked.connect(self.open_f22)
        row.addWidget(self.f22)
        self.scan=QPushButton("Steuergeräte && Fehler")
        self.scan.clicked.connect(self.open_scan)
        row.addWidget(self.scan)
        self.report=QPushButton("Bericht auswerten")
        self.report.clicked.connect(self.accept)
        row.addWidget(self.report)
        row.addStretch()
        done=QPushButton("Schließen")
        done.clicked.connect(self.reject)
        row.addWidget(done)
        self.go=QPushButton()
        self.go.setObjectName("main")
        self.go.clicked.connect(self.accept)
        row.addWidget(self.go)
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.usb=None
        self.ticker=QTimer(self)
        self.ticker.timeout.connect(self.finish_usb)
        self.finished.connect(self.stop_usb)
        self.choice.currentIndexChanged.connect(self.changed)
        self.changed()
        if os.name=="nt":self.discover()

    def on_link(self,phase,channel,detail,card,body):
        self.transport.setText(channel+"    /    "+{
            "search":"Gateway suchen","found":"FIN vergleichen","verified":"Verbunden · FIN bestätigt",
            "reading":"Prüfung läuft","lost":"Anschluss getrennt","fail":"Abgebrochen oder fehlgeschlagen",
            "done":"Gelesen · Verbindung beendet","partial":"Teilweise gelesen · getrennt",
            "adapter":"Adapter geprüft"}[phase])
        self.result.setPlainText(detail)

    def changed(self):
        self.transport.setText("VERBINDUNG    /    NICHT VERBUNDEN")
        k=self.choice.currentData()
        self.f22.setVisible(k=="enet")
        self.scan.setVisible(k=="enet")
        self.bmw.setVisible(k in ("enet","kcan","file"))
        self.bmw.setText("Gateway-FIN prüfen" if k=="enet" else "EdiabasTest importieren")
        self.help.setText(METHODS[k][1])
        local=k in ("file","external")
        reports=k in ("carly","opcom","vag","ble")
        self.report.setVisible(reports)
        self.check.setVisible(not local and not reports)
        self.go.setVisible(local or k=="elm")
        self.go.setText("Original öffnen" if local else "Adapter prüfen →")
        self.result.setPlainText("Nur Berichtimport. Kein Port wird geöffnet." if reports else "Nur lokale Dateien. Keine Cloud-Verarbeitung." if local else
            "Noch nicht geprüft. „PC prüfen“ liest lokale Einträge, ohne einen Port zu öffnen oder das Netzwerk abzusuchen.")

    def discover(self):
        if self.usb is not None:return
        self.summary.setText("Lokale USB-Kennungen lesen …")
        self.usb=self.pool.submit(adapters.devices)
        self.ticker.start(80)

    def finish_usb(self):
        if not self.usb or not self.usb.done():return
        self.ticker.stop()
        try:
            from .diagnosis import ports
            rows=adapters.describe(ports(),self.usb.result())
            self.summary.setText(("   /   ".join(rows[:5]) if rows else "Keine COM-Einträge sichtbar.")+
                                 "   ·   Gerätekennung allein bestätigt kein Diagnoseprotokoll.")
        except (OSError,ValueError,KeyError,subprocess.SubprocessError):
            self.summary.setText("USB-Kennung nicht lesbar. Windows-Geräteüberblick prüfen. Keine Hardware bestätigt.")
        self.usb=None

    def stop_usb(self,*_):
        self.ticker.stop()
        self.pool.shutdown(wait=False,cancel_futures=True)

    def detect(self):
        if os.name=="nt" and self.choice.currentData() in ("elm","kcan"):self.discover()
        try:self.result.setPlainText(inspect_local(self.choice.currentData()))
        except (OSError,ValueError,ImportError,RuntimeError):
            self.result.setPlainText("Windows-Einträge nicht lesbar. Keine Verbindung hergestellt.")

    def open_f22(self):
        from .f22_ui import F22
        dialog=F22(self)
        dialog.exec()
        dialog.deleteLater()

    def open_scan(self):
        from .ecu_scan_ui import EcuScan
        dialog=EcuScan(self)
        dialog.exec()
        dialog.deleteLater()

    def identify(self):
        from .bmw import BMW
        dialog=BMW(self,self.choice.currentData()=="enet")
        dialog.exec()
        dialog.deleteLater()
