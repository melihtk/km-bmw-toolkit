"""Windows-local discovery. No traffic, device opens, DLL loads or target guesses."""
import os
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,
    QPushButton,QPlainTextEdit)
from .brand import STYLE,label

METHODS={
    "file":("Offline · ECU-Datei","Eine eigene Originaldatei oder eine autorisierte Kopie lokal prüfen. Dafür brauchst du keinen Adapter."),
    "elm":("ELM327 / vLinker · serieller COM-Port","Nur bei bestätigtem ELM-Modus, bekanntem COM-Port und korrekter Baudrate. Zuerst Adapter prüfen. Keine universelle vLinker-Freigabe."),
    "carly":("Carly · Bericht","Kein direkter Carly-Treiber. Aus dem eigenen Carly-Bericht standardisierte P-, B-, C- oder U-Codes einzeln übernehmen. Interne Hexcodes bleiben offen."),
    "opcom":("Opel OP-COM · Bericht","Im Originalprogramm Fehler als Text speichern. Im Dashboard OP-COM wählen. Kein direkter Zugriff auf die OP-COM-Hardware."),
    "vag":("VW / Audi · VCDS-Bericht","Auto-Scan als Text einlesen. Nur erkannte Adressblöcke und standardisierte Codezeilen werden ausgewertet."),
    "ble":("vLinker · BLE oder WLAN ohne COM-Port","Kein direkter BLE- oder WLAN-Transport. Berichte lokal auswerten. Nur bei dokumentiertem virtuellem COM-Port mit ELM-Modus den seriellen Weg verwenden."),
    "enet":("BMW ENET","Eine Ethernet-Schnittstelle am PC belegt weder ein ENET-Kabel noch ein Fahrzeug. Direkter FIN-Abgleich an einer bekannten Gateway-IP. Keine ECU-Sitzung."),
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
        self.setWindowTitle("KM   /   Verbindungsweg")
        self.setStyleSheet(STYLE)
        self.resize(680,452)
        v=QVBoxLayout(self)
        v.setContentsMargins(26,24,26,22)
        v.setSpacing(14)
        v.addWidget(label("VERBINDUNG    /    NICHT VERBUNDEN","accent"))
        v.addWidget(label("Wie möchtest du arbeiten?","title",True))
        self.choice=QComboBox()
        for k,(name,_) in METHODS.items():self.choice.addItem(name,k)
        self.choice.setCurrentIndex(self.choice.findData(key))
        v.addWidget(self.choice)
        self.help=label("","muted",True)
        v.addWidget(self.help)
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
        self.report=QPushButton("KM-Diagnose öffnen")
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
        self.choice.currentIndexChanged.connect(self.changed)
        self.changed()

    def changed(self):
        k=self.choice.currentData()
        self.bmw.setVisible(k in ("enet","kcan","file"))
        self.bmw.setText("Gateway-FIN prüfen" if k=="enet" else "EdiabasTest importieren")
        self.help.setText(METHODS[k][1])
        local=k in ("file","external")
        reports=k in ("carly","opcom","vag","ble")
        self.report.setVisible(reports)
        self.check.setVisible(not local and not reports)
        self.go.setVisible(local or k=="elm")
        self.go.setText("Original öffnen" if local else "OBD-Abfrage wählen")
        self.result.setPlainText("Nur Berichtimport. Kein Port wird geöffnet." if reports else "Nur lokale Dateien. Keine Cloud-Verarbeitung." if local else
            "Noch nicht geprüft. „PC prüfen“ liest lokale Einträge, ohne einen Port zu öffnen oder das Netzwerk abzusuchen.")

    def detect(self):
        try:self.result.setPlainText(inspect_local(self.choice.currentData()))
        except (OSError,ValueError,ImportError,RuntimeError):
            self.result.setPlainText("Windows-Einträge nicht lesbar. Keine Verbindung hergestellt.")

    def identify(self):
        from .bmw import BMW
        dialog=BMW(self,self.choice.currentData()=="enet")
        dialog.exec()
        dialog.deleteLater()
