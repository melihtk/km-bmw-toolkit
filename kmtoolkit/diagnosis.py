"""Single explicit Windows ELM327 snapshot and independent local ECU inventory."""
import json, math, os, re, subprocess
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QPushButton,QComboBox,
    QCheckBox,QPlainTextEdit,QFileDialog,QHBoxLayout,QApplication)
from PySide6.QtCore import Qt

# Fixed requests only. No user-supplied commands, initialization changes or ECU writes.
READ = r"""
$ErrorActionPreference='Stop'
$n=$env:KM_OBD_PORT
if ($n -notmatch '^COM[1-9][0-9]{0,2}$' -or $n -notin [IO.Ports.SerialPort]::GetPortNames()){throw 'Port'}
$p=[IO.Ports.SerialPort]::new($n,[int]$env:KM_OBD_BAUD)
$p.ReadTimeout=2500
$p.WriteTimeout=1000
function Read-Reply([string]$q) {
 $p.Write($q+[char]13)
 $v=$p.ReadTo('>').Trim()
 if($v.Length -gt 300){throw 'Response'}
 return $v
}
try {
 $p.Open()
 $id=Read-Reply 'ATI'
 if($id -notmatch '^(ATI\s+)?ELM327 v[0-9]+\.[0-9]+[a-z]?$'){throw 'Adapter'}
 $caps=Read-Reply '0100'
 $data=($caps -replace '^0100\s+','' -replace '\s','')
 if($data -notmatch '^4100[0-9A-F]{8}$'){throw 'Response'}
 $bits=[Convert]::ToUInt32($data.Substring(4),16)
 $result=@{identity=$id;caps=$caps}
 foreach($pidNo in @(5,12,13)){
  if($bits -band (1 -shl (32-$pidNo))){
   $q='01'+$pidNo.ToString('X2')
   $result[$q]=Read-Reply $q
  }
 }
 $result|ConvertTo-Json -Compress
} finally {$p.Dispose()}
"""

def ports():
    if os.name!="nt":return []
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            return sorted({v for i in range(winreg.QueryInfoKey(key)[1])
                           if re.fullmatch("COM[1-9][0-9]{0,2}",v:=winreg.EnumValue(key,i)[1])})
    except OSError:return []

def decode(reply):
    if not re.fullmatch(r"(ATI\s+)?ELM327 v\d+\.\d+[a-z]?",reply["identity"],re.I):
        raise ValueError("Adapter")
    def value(pid,width):
        cmd="01%02X"%pid
        raw=reply[cmd if pid else "caps"].upper().strip()
        raw=re.sub("^"+cmd+r"\s+","",raw)
        if "\n" in raw or "\r" in raw: raise ValueError("Mehrere Antworten")
        data=raw.replace(" ","")
        if not re.fullmatch("41%02X"%pid+"[0-9A-F]{"+str(width)+"}",data):raise ValueError("Format")
        return int(data[4:],16)
    mask=value(0,8)
    rows=[]
    for pid,title,unit in [(5,"Kühlmittel","°C"),(12,"Drehzahl","U/min"),(13,"Tempo","km/h")]:
        if not mask & (1<<(32-pid)):
            rows.append(title+" · nicht unterstützt")
            continue
        raw=value(pid,4 if pid==12 else 2)
        n=raw-40 if pid==5 else raw/4 if pid==12 else raw
        rows.append(f"{title} · {n:g} {unit} · OBD-II 01 {pid:02X}")
    if not mask & 0x08180000:raise ValueError("Keine passenden PIDs")
    return rows

def snapshot(port,baud):
    if port not in ports() or baud not in ("38400","9600","115200"):raise ValueError("Port nicht bestätigt")
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    r=subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",READ],
        env=dict(os.environ,KM_OBD_PORT=port,KM_OBD_BAUD=baud),timeout=19,
        capture_output=True,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    return decode(json.loads(r.stdout))

def inventory(raw):
    def unique(pairs):
        obj=dict(pairs)
        if len(pairs)!=len(obj):raise ValueError()
        return obj
    if len(raw)>1048576:raise ValueError()
    data=json.loads(raw,object_pairs_hook=unique)
    if data["schema"]!="km.inventory/1":raise ValueError()
    def field(row,k):
        s=row[k]
        if not isinstance(s,str) or not 1<=len(s)<=100 or not s.isprintable() or s!=s.strip():raise ValueError()
        return s
    def identity(row):return tuple(field(row,k) for k in ("series","address","ecu","hardware","software"))
    records=data["units"]
    options=data.get("options",[])
    if not isinstance(records,list) or not 1<=len(records)<=150 or not isinstance(options,list) or len(options)>500:raise ValueError()
    result=["Lokaler Import · Zuordnung und Quelle nicht am Fahrzeug bestätigt"]
    seen=set()
    for row in records:
        key=identity(row)
        if key[1] in seen or key[0]!=field(data,"series"):raise ValueError()
        seen.add(key[1])
        result.append(" | ".join(key)+" · "+field(row,"source"))
        match=False
        for opt in options:
            if identity(opt)!=key or opt.get("feature")!="lock_ack" or opt.get("domain")!="comfort_alarm":continue
            if key[2].upper().startswith(("DME","DDE","EGS","TCU","ECU")):continue
            if row.get("domain")!="comfort_alarm":continue
            if match:raise ValueError()
            original=field(row,"lock_ack")
            other=field(opt,"comparison")
            if {original,other}-{"on","off"}:raise ValueError()
            result.append(f"   Akustische Verriegelungsquittierung · Original {original} / Vergleich {other} · "+field(opt,"source"))
            match=True
        if not match:result.append("   Keine passende dokumentierte Option im Import")
    return result

class Reader(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("KM · Diagnose lesen")
        self.resize(730,455)
        box=QVBoxLayout(self)
        self.status=QLabel("Nicht verbunden")
        box.addWidget(self.status)
        prompt=QLabel("ELM327 · einmalige OBD-II-Abfrage. Nur im Stand an bestätigtem Adapter. Keine automatische Portsuche, keine BMW-Steuergeräteerkennung.")
        prompt.setWordWrap(True)
        box.addWidget(prompt)
        row=QHBoxLayout()
        box.addLayout(row)
        self.port=QComboBox()
        self.port.addItem("COM wählen")
        self.port.addItems(ports())
        self.rate=QComboBox()
        self.rate.addItems(["Baud wählen","38400","9600","115200"])
        self.read=QPushButton("Einmal lesen")
        for v in (self.port,self.rate,self.read):row.addWidget(v)
        self.confirm=QCheckBox("Port und Adapter geprüft · Fahrzeug steht · Zündung an")
        box.addWidget(self.confirm)
        for v in (self.port,self.rate):
            v.currentIndexChanged.connect(self.reset)
        self.confirm.toggled.connect(self.enable)
        self.read.clicked.connect(self.run)
        self.file=QPushButton("Steuergerätebericht öffnen · KM JSON")
        self.file.clicked.connect(self.load)
        box.addWidget(self.file)
        self.view=QPlainTextEdit()
        self.view.setReadOnly(True)
        box.addWidget(self.view)
        self.reset()
    def enable(self):
        self.read.setEnabled(self.port.currentIndex()>0 and self.rate.currentIndex()>0 and self.confirm.isChecked())
    def reset(self):
        self.confirm.setChecked(False)
        self.enable()
        self.status.setText("Nicht verbunden")
        self.view.setPlainText("Kein serieller Port erkannt. Nach Anschluss Dialog neu öffnen." if self.port.count()==1 else "Keine Messung.")
    def load(self):
        path=QFileDialog.getOpenFileName(self,"Autorisierter Bericht","","JSON (*.json)")[0]
        if not path:return
        self.reset()
        try:
            with open(path,'rb') as f:rows=inventory(f.read(1048577))
            self.view.setPlainText("\n".join(rows))
        except (OSError,ValueError,KeyError,TypeError,RecursionError):
            self.view.setPlainText("Bericht ungültig oder unvollständig. Keine Zuordnung.")
    def run(self):
        if not self.read.isEnabled():return
        self.view.clear()
        self.confirm.setChecked(False)
        self.status.setText("Adapter prüfen · bis 19 Sekunden")
        self.status.repaint()
        try:
            rows=snapshot(self.port.currentText(),self.rate.currentText())
            self.view.setPlainText("Abgeschlossene Einzelmessung · Verbindung geschlossen\n"+"\n".join(rows))
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
            self.view.setPlainText("Keine eindeutige Antwort. Adapter, Protokoll und Baudrate prüfen. Keine Messung übernommen.")
        finally:self.status.setText("Nicht verbunden")
