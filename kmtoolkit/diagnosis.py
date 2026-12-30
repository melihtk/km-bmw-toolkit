"""Single explicit Windows ELM327 snapshot and independent local ECU inventory."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import json, os, re, subprocess, threading, time
from .brand import label
from . import adapters, readings
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QPushButton,QComboBox,
    QCheckBox,QPlainTextEdit,QFileDialog,QHBoxLayout,QApplication)
from PySide6.QtCore import Qt, QEventLoop, QTimer

# Fixed requests only. No user-supplied commands, initialization changes or ECU writes.
READ = r"""
$ErrorActionPreference='Stop'
$stage='port'
try {
$n=$env:KM_OBD_PORT
if ($n -notmatch '^COM[1-9][0-9]{0,2}$' -or $n -notin [IO.Ports.SerialPort]::GetPortNames()){throw 'Port'}
$p=[IO.Ports.SerialPort]::new($n,[int]$env:KM_OBD_BAUD)
$p.ReadTimeout=2500
$p.WriteTimeout=1000
function Read-Reply([string]$q) {
 $p.Write($q+[char]13)
 $v=''
 while($true){
  $c=$p.ReadChar()
  if($c -eq 62){break}
  if($c -lt 0 -or $v.Length -ge 300){throw 'Response'}
  $v+=[char]$c
 }
 $v=$v.Trim()
 return $v
}
try {
 $p.Open()
 $stage='adapter'
 $id=Read-Reply 'ATI'
 if($id -notmatch '^(ATI\s+)?ELM327 v[0-9]+\.[0-9]+[a-z]?$'){throw 'Adapter'}
 if($env:KM_ONLY_ADAPTER -eq '1'){
  @{identity=$id}|ConvertTo-Json -Compress
  return
 }
 $stage='changed'
 if((($id -replace '^ATI\s+','').Trim()) -ine $env:KM_EXPECTED_ELM){throw 'Changed'}
 if($env:KM_SERVICE -in @('0904','0906','090A','0902','03')){
  $stage='info'
  $mode=$env:KM_SERVICE
  $query=if($mode -eq '03'){'0100'}else{'0900'}
  $mask=Read-Reply $query
  $hex=($mask -replace ('^'+$query+'\s+'),'') -replace ' ',''
  $prefix=if($mode -eq '03'){'4100'}else{'4900'}
  if($hex -notmatch ('^'+$prefix+'[0-9A-F]{8}$')){throw 'Mask'}
  $bit=if($mode -eq '03'){1}else{[Convert]::ToInt32($mode.Substring(2),16)}
  if(([Convert]::ToUInt32($hex.Substring(4),16) -band ([long]1 -shl (32-$bit))) -eq 0){$stage='missing';throw 'Support'}
  $proto=Read-Reply 'ATDPN'
  if($proto -notmatch '^(ATDPN\s+)?A?[6789]$'){throw 'CAN'}
  $result=@{identity=$id;mask=$mask;protocol=$proto}
  if($mode -eq '03'){
   $state=Read-Reply '0101'
   if((($state -replace '^0101\s+','') -replace ' ','') -notmatch '^4101[0-9A-F]{8}$'){throw 'State'}
   $result['state']=$state
  }
  $result['answer']=Read-Reply $mode
  $result|ConvertTo-Json -Compress
  return
 }
 $stage='vehicle'
 $caps=Read-Reply '0100'
 $data=($caps -replace '^0100\s+','' -replace ' ','')
 if($data -notmatch '^4100[0-9A-F]{8}$'){throw 'Response'}
 $bits=[Convert]::ToUInt32($data.Substring(4),16)
 if($env:KM_CAN_REQUIRED -eq '1'){
  $stage='info'
  $proto=Read-Reply 'ATDPN'
  if($proto -notmatch '^(ATDPN\s+)?A?[6789]$'){throw 'CAN'}
 }
 $stage='values'
 if($env:KM_SERVICE -eq 'extended'){
  $result=@{'0100'=$caps;identity=$id}
  foreach($page in @(0,32,64)){
   if($page -gt 0){
    if(($bits -band 1) -eq 0){break}
    $q='01'+$page.ToString('X2')
    $result[$q]=Read-Reply $q
    $packet=($result[$q] -replace ('^'+$q+'\s+'),'') -replace ' ',''
    if($packet -notmatch ('^41'+$q.Substring(2)+'[0-9A-F]{8}$')){throw 'Mask'}
    $bits=[Convert]::ToUInt32($packet.Substring(4),16)
   }
   foreach($pidNo in @(4,5,11,12,13,15,16,17,35,44,45,51,66,70,92)){
    if($pidNo -gt $page -and $pidNo -le ($page+32) -and
       ([long]$bits -band ([long]1 -shl (32+$page-$pidNo)))){
      $q='01'+$pidNo.ToString('X2')
      $result[$q]=Read-Reply $q
    }
   }
  }
  $result|ConvertTo-Json -Compress
  return
 }
 $result=@{identity=$id;caps=$caps}
 foreach($pidNo in @(5,12,13)){
  if($bits -band (1 -shl (32-$pidNo))){
   $q='01'+$pidNo.ToString('X2')
   $result[$q]=Read-Reply $q
  }
 }
 $result|ConvertTo-Json -Compress
} finally {$p.Dispose()}
} catch {
 @{failure=$stage}|ConvertTo-Json -Compress
}
"""

def ports():
    if os.name!="nt":return []
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            return sorted({v for i in range(winreg.QueryInfoKey(key)[1])
                           if re.fullmatch("COM[1-9][0-9]{0,2}",v:=winreg.EnumValue(key,i)[1])})
    except OSError:return []

def identity(reply):
    value=reply.get("identity")
    if not isinstance(value,str) or not re.fullmatch(
            r"(?:ATI\s+)?ELM327 v[0-9]{1,3}\.[0-9]{1,3}[a-z]?",value,re.I|re.ASCII):
        raise ValueError("Adapter")
    return re.sub(r"^ATI\s+","",value,flags=re.I)


def measurement(reply):
    adapter=identity(reply)

    def value(pid,width):
        cmd="01%02X"%pid
        raw=reply.get(cmd if pid else "caps")
        if not isinstance(raw,str) or len(raw)>300 or not raw.isascii():
            raise ValueError("Format")
        raw=re.sub("^"+cmd+r"\s+","",raw.upper().strip())
        data=raw.replace(" ","")
        if not re.fullmatch("41%02X"%pid+"[0-9A-F]{"+str(width)+"}",data):
            raise ValueError("Format")
        return int(data[4:],16)

    mask=value(0,8)
    sensors=[]
    for pid,title,unit in [(5,"Kühlmittel","°C"),(12,"Drehzahl","U/min"),(13,"Tempo","km/h")]:
        supported=bool(mask & (1<<(32-pid)))
        number=None
        if supported:
            raw=value(pid,4 if pid==12 else 2)
            number=raw-40 if pid==5 else raw/4 if pid==12 else raw
        sensors.append(dict(pid=f"01{pid:02X}",label=title,unit=unit,
                            supported=supported,value=number))
    if not any(s["supported"] for s in sensors):
        raise ReadFailure("unsupported")
    return dict(schema="km.obd.snapshot/1",measured_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                adapter_response=adapter,source="OBD-II Mode 01",support_0100=f"{mask:08X}",
                vehicle_identified=False,sensors=sensors)


def lines(report):
    return [s["label"]+" · "+(f'{s["value"]:g} {s["unit"]}' if s["supported"] else "nicht unterstützt")
            +" · OBD-II 01 "+s["pid"][2:] for s in report["sensors"]]


def decode(reply):
    return lines(measurement(reply))


class ReadFailure(ValueError):
    pass


ERRORS={
    "changed":"Kennung gewechselt oder Bestätigung abgelaufen. Adapter erneut prüfen.",
    "missing":"Die Unterstützungsmaske bestätigt diese Abfrage nicht.",
    "info":"Keine eindeutige CAN-Antwort. Protokoll, Unterstützung und Anzahl der Antworten prüfen.",
    "port":"COM-Port nicht verfügbar. Anschluss, Treiber und andere Diagnoseprogramme prüfen.",
    "adapter":"Port geöffnet. Keine eindeutige ELM327-Kennung. Baudrate und Adapter prüfen.",
    "vehicle":"Adapter antwortet. Keine eindeutige OBD-II-Antwort auf 0100. Zündung und Protokoll prüfen.",
    "unsupported":"OBD-II antwortet. Keine der drei abgefragten Messgrößen wird unterstützt.",
    "values":"OBD-II antwortet. Unvollständige oder mehrdeutige Messung verworfen.",
}


def snapshot(port,baud,adapter_only=False,service="01",can_required=False,expected=None):
    from .obd_info import INFO,report
    if service not in ("01","03","extended",*INFO):raise ReadFailure("info")
    if not re.fullmatch(r"COM[1-9][0-9]{0,2}",port) or port not in ports() or baud not in ("38400","9600","115200"):
        raise ReadFailure("port")
    if not adapter_only and (not expected or identity({"identity":expected})!=expected):raise ReadFailure("changed")
    data=json.loads(adapters.invoke(READ,dict(os.environ,KM_EXPECTED_ELM=expected or "",KM_SERVICE=service,KM_OBD_PORT=port,KM_CAN_REQUIRED="1" if can_required else "0",
                    KM_OBD_BAUD=baud,KM_ONLY_ADAPTER="1" if adapter_only else "0")))
    if not isinstance(data,dict):
        raise ValueError("Format")
    if "failure" in data:
        raise ReadFailure(data["failure"])
    if adapter_only:
        return identity(data)
    if identity(data).upper()!=expected.upper():raise ReadFailure("changed")
    try:
        if service=="extended":return readings.expanded(data,identity(data))
        if service!="01":
            try:return report(data,service,identity(data))
            except (ValueError,KeyError,TypeError) as error:raise ReadFailure("info") from error
        return measurement(data)
    except ReadFailure:
        raise
    except ValueError as error:
        raise ReadFailure("values") from error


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
        self.resize(894,638)
        self.approved=None
        self.deadline=0
        self.transport_log=[]
        self.samples=[]
        self.busy=False
        box=QVBoxLayout(self)
        self.stage=label("01    ANSCHLUSS BESTÄTIGEN","accent")
        box.addWidget(self.stage)
        self.status=QLabel("Nicht verbunden")
        box.addWidget(self.status)
        prompt=QLabel("ELM327 / vLinker mit seriellem ELM-Modus. Port und Baudrate aus Herstellerangaben wählen. Erst Adapter, dann Fahrzeug im Stand prüfen.")
        prompt.setWordWrap(True)
        box.addWidget(prompt)
        row=QHBoxLayout()
        box.addLayout(row)
        self.port=QComboBox()
        self.port.addItem("COM wählen")
        self.port.addItems(ports())
        self.refresh=QPushButton("Ports aktualisieren")
        self.refresh.clicked.connect(self.refresh_ports)
        self.probe=QPushButton("Nur Adapter prüfen")
        self.probe.clicked.connect(lambda:self.run(True))
        self.rate=QComboBox()
        self.rate.addItems(["Baud wählen","38400","9600","115200"])
        self.read=QPushButton("Einmal lesen")
        for v in (self.port,self.refresh,self.rate,self.probe,self.read):row.addWidget(v)
        self.binding=label("","muted",True)
        box.addWidget(self.binding)
        self.protocol=QComboBox()
        self.protocol.addItems(["Aktive Adaptereinstellung · keine Protokolländerung","Nur bestätigtes CAN · ISO 15765-4"])
        self.protocol.currentIndexChanged.connect(self.reset)
        box.addWidget(self.protocol)
        self.model=QComboBox()
        self.model.addItems(["ELM327 · seriell, Modell manuell prüfen","vLinker USB · bestätigter ELM-Modus","vLinker Bluetooth · bestätigter COM-Modus"])
        self.model.currentIndexChanged.connect(self.reset)
        box.addWidget(self.model)
        self.service=QComboBox()
        for title,key in [("Messwerte   /   Kühlmittel, Drehzahl, Tempo","01"),("Kalibrierungskennung   /   CALID","0904"),("Prüfwert   /   CVN","0906"),("Steuergerätename   /   ECU","090A"),("Gespeicherte OBD-Fehler lesen   /   03","03"),("FIN lokal anzeigen   /   kein Export","0902"),("Erweitert   /   bis 15 bestätigte Messgrößen","extended")]:
            self.service.addItem(title,key)
        self.service.currentIndexChanged.connect(self.switch_service)
        box.addWidget(self.service)
        self.confirm=QCheckBox()
        box.addWidget(self.confirm)
        for v in (self.port,self.rate):
            v.currentIndexChanged.connect(self.reset)
        self.confirm.toggled.connect(self.enable)
        self.read.clicked.connect(lambda:self.run(False))
        self.file=QPushButton("Steuergerätebericht öffnen · KM JSON")
        self.file.clicked.connect(self.load)
        box.addWidget(self.file)
        self.view=QPlainTextEdit()
        self.view.setReadOnly(True)
        box.addWidget(self.view)
        self.save=QPushButton("Einzelmessung als JSON speichern")
        self.save.clicked.connect(self.export)
        box.addWidget(self.save)
        self.history=[]
        self.scope=QComboBox()
        self.scope.hide()
        self.scope.currentIndexChanged.connect(self.chart)
        box.addWidget(self.scope)
        from .workshop import Plot
        self.plot=Plot()
        box.addWidget(self.plot)
        self.stop=threading.Event()
        self.cancel=QPushButton("Abfrage abbrechen")
        self.cancel.clicked.connect(self.stop.set)
        self.cancel.hide()
        box.addWidget(self.cancel)
        self.done_btn=QPushButton("Schließen · Ergebnis übernehmen" if parent and parent.__class__.__name__=="Workshop" else "Schließen")
        self.done_btn.clicked.connect(self.accept)
        box.addWidget(self.done_btn)
        self.audit=label("Bereit · kein Port geöffnet.","muted",True)
        box.addWidget(self.audit)
        self.validity=QTimer(self)
        self.validity.timeout.connect(self.expire)
        self.validity.start(1000)
        self.reset()

    def expire(self):
        if not self.busy and self.approved and time.monotonic()>=self.deadline:
            self.approved=None
            self.confirm.setChecked(False)
            self.enable()
            self.binding.setText("Bestätigung abgelaufen. Die letzte Einzelmessung bleibt als historisches Ergebnis sichtbar.")
            self.clear_samples()

    def switch_service(self,*_):
        self.reset(keep=True)

    def chart(self,*_):
        if self.scope.currentIndex()<0 or len(self.history)<2:return
        p=self.scope.currentData()
        pts=[((stamp-self.history[0][0]).total_seconds(),row[p]["value"]) for stamp,row in self.history]
        item=self.history[0][1][p]
        self.plot.setData(pts,item["label"]+" in "+item["unit"]+"   /   Sekunden seit erster Einzelmessung")

    def clear_samples(self):
        self.history.clear()
        self.samples.clear()
        self.scope.clear()
        self.scope.hide()
        self.plot.setData([],"")

    def sample(self,data):
        t=datetime.fromisoformat(data["measured_utc"])
        row={r["pid"]:r for r in data["sensors"] if r["supported"]}
        if self.history and (t<=self.history[-1][0] or row.keys()!=self.history[-1][1].keys()):
            self.clear_samples()
        self.samples=(self.samples+[data])[-100:]
        self.history.append((t,row))
        self.history=self.history[-100:]
        if len(self.history)<2:return
        if not self.scope.count():
            for pid,item in row.items():self.scope.addItem(item["label"],pid)
        self.scope.show()
        self.chart()

    def enable(self):
        ready=not self.busy and self.port.currentIndex()>0 and self.rate.currentIndex()>0 and self.confirm.isChecked()
        verified=bool(self.approved and time.monotonic()<self.deadline)
        self.confirm.setText("Fahrzeug steht · Zündung an · Einzelabfrage mit Fachpersonal bestätigt" if verified
                             else "ELM-Modus, COM-Port und Baudrate am Adapter überprüft")
        self.read.setEnabled(ready and verified)
        self.probe.setEnabled(ready and not verified)
        self.stage.setText("02    OBD-II LESEN" if verified else "01    ADAPTER PRÜFEN")
        self.binding.setText((self.approved+"   /   "+self.port.currentText()+"   /   "+self.rate.currentText()+" Baud   ·   Port geschlossen. Kennung wird erneut verglichen.") if verified else
                             "Nur ATI prüft die Adapterkennung. Kein OBD-Befehl vor erfolgreicher Bestätigung.")
    def refresh_ports(self):
        if self.busy:return
        self.port.clear()
        self.port.addItems(["COM wählen",*ports()])
        self.reset()
    def reject(self):
        if not self.busy:super().reject()
    def closeEvent(self,event):
        if self.busy:event.ignore()
        else:super().closeEvent(event)
    def export(self):
        if not self.report or self.busy:return
        name=QFileDialog.getSaveFileName(self,"Neue Datei · Einzelmessung","KM-OBD.json","JSON (*.json)")[0]
        if not name:return
        try:
            with open(name,"x",encoding="utf-8") as out:
                json.dump(self.report,out,ensure_ascii=False,indent=2)
            self.view.appendPlainText("JSON gespeichert.")
        except FileExistsError:
            self.view.appendPlainText("Datei existiert. Neuen Namen wählen.")
        except OSError:
            self.view.appendPlainText("Speichern fehlgeschlagen. Datei prüfen.")
    def reset(self,*_,keep=False):
        if not self.busy:
            if not keep:self.approved=None
            self.clear_samples()
        self.report=None
        self.save.setEnabled(False)
        self.confirm.setChecked(False)
        self.enable()
        self.status.setText("Nicht verbunden")
        self.view.setPlainText("Kein serieller Port erkannt. Nach Anschluss Ports aktualisieren." if self.port.count()==1 else "Port verfügbar · Adapter und Fahrzeug ungeprüft. Nur Adapter prüfen sendet ausschließlich ATI.")
    def load(self):
        path=QFileDialog.getOpenFileName(self,"Autorisierter Bericht","","JSON (*.json)")[0]
        if not path:return
        self.reset()
        try:
            with open(path,'rb') as f:rows=inventory(f.read(1048577))
            self.view.setPlainText("\n".join(rows))
        except (OSError,ValueError,KeyError,TypeError,RecursionError):
            self.view.setPlainText("Bericht ungültig oder unvollständig. Keine Zuordnung.")
    def run(self,adapter_only=False):
        if self.busy:return
        self.expire()
        if not (self.probe if adapter_only else self.read).isEnabled():return
        if not adapter_only and not self.approved:return
        from .link_ui import publish
        publish(self,"reading","OBD-II","Adapter prüfen …" if adapter_only else "Einzelabfrage läuft …")
        self.busy=True
        self.stop.clear()
        self.cancel.show()
        self.reset()
        controls=(self.port,self.rate,self.refresh,self.file,self.confirm,self.service,self.protocol,self.model,self.done_btn)
        for control in controls:control.setEnabled(False)
        self.view.clear()
        self.plot.hide()
        self.scope.hide()
        self.status.setText("Adapter prüfen …" if adapter_only else "Adapter und OBD-II prüfen · bis 19 Sekunden")
        loop=QEventLoop()
        timer=QTimer()
        success=False
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                service=self.service.currentData()
                args=() if adapter_only else (service,self.protocol.currentIndex()==1,self.approved)
                task=pool.submit(adapters.cancellable,self.stop,snapshot,self.port.currentText(),self.rate.currentText(),adapter_only,*args)
                timer.timeout.connect(lambda:loop.quit() if task.done() else None)
                timer.start(30)
                if not task.done():loop.exec()
                result=task.result()
                if self.stop.is_set():raise adapters.Cancelled()
            if adapter_only:
                self.approved=identity({"identity":result})
                self.deadline=time.monotonic()+120
                self.view.setPlainText("Adapterantwort · "+result+"\nFahrzeug nicht abgefragt. Kennung ist kein Echtheitsnachweis. Port geschlossen.")
            elif service not in ("01","extended"):
                self.view.setPlainText(result["label"]+"   /   "+result["measured_utc"]+
                    "\nOBD-II CAN · Einzelantwort · Port geschlossen\n\n"+
                    ("\n".join(result["values"]) or "Keine gespeicherten Codes in dieser Antwort.")+
                    "\n\nKeine vollständige Steuergeräteinventur oder Firmware-Datei.")
                if service!="0902":
                    self.report=result
                    self.save.setEnabled(True)
            else:
                self.view.setPlainText("Adapter · "+result["adapter_response"]+"  |  OBD-II antwortet · "+result["measured_utc"]+
                    "\nEinzelmessung · Port geschlossen · Modell und Steuergeräte unbekannt\n\n"+"\n".join(lines(result)))
                self.sample(result)
                self.report=result
                self.save.setEnabled(True)
            success=True
        except adapters.Cancelled:
            self.view.setPlainText("Abgebrochen · Port geschlossen. Für eine neue Abfrage erneut bestätigen.")
        except ReadFailure as e:
            self.view.setPlainText(ERRORS.get(str(e),"Keine eindeutige Antwort."))
        except subprocess.TimeoutExpired:
            self.view.setPlainText("Zeitüberschreitung · Verbindung beendet. Keine Messung übernommen.")
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
            self.view.setPlainText("Keine eindeutige Antwort. Adapter, Protokoll und Baudrate prüfen. Keine Messung übernommen.")
        finally:
            timer.stop()
            self.cancel.hide()
            if not success:self.approved=None
            self.transport_log.append((datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                       "ATI" if adapter_only else self.service.currentData(),
                                       "Antwort" if success else "Verworfen"))
            self.transport_log=self.transport_log[-30:]
            self.audit.setText("   ·   ".join(self.transport_log[-1]))
            if self.report is None:self.clear_samples()
            self.busy=False
            for control in controls:control.setEnabled(True)
            self.status.setText("Nicht verbunden")
            if success and adapter_only:
                publish(self,"adapter","OBD-II","Adapter hat geantwortet. Fahrzeug noch ungeprüft.")
            elif success:
                recap = ""
                if service in ("01", "extended"):
                    recap = "\n".join(lines(result))
                elif service == "03":
                    recap = "\n".join(result["values"]) or "Keine gespeicherten Codes in dieser Antwort."
                publish(self,"done","OBD-II","Einzelantwort erhalten." if recap else
                        "Identifikation nur im OBD-II-Fenster sichtbar.", body=recap)
            else:
                publish(self,"fail","OBD-II","Abgebrochen oder keine bestätigte Antwort.")
            self.enable()
