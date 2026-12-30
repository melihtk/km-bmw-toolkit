"""Single explicit Windows ELM327 snapshot and independent local ECU inventory."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import json, os, re, subprocess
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
 if($env:KM_SERVICE -eq 'carinfo'){
  $stage='vehicle'
  $caps=Read-Reply '0100'
  $data=($caps -replace '^0100\s+','' -replace ' ','')
  if($data -notmatch '^4100[0-9A-F]{8}$'){throw 'Response'}
  $bits=[Convert]::ToUInt32($data.Substring(4),16)
  $stage='values'
  $result=@{identity=$id;caps=$caps}
  foreach($pidNo in @(4,5,11,12,13,15,16,17)){
   if($bits -band (1 -shl (32-$pidNo))){
    $q='01'+$pidNo.ToString('X2')
    $result[$q]=Read-Reply $q
   }
  }
  if($bits -band 1){
   $m1=Read-Reply '0120'
   $h1=($m1 -replace '^0120\s+','' -replace ' ','')
   if($h1 -match '^4120[0-9A-F]{8}$' -and ([Convert]::ToUInt32($h1.Substring(4),16) -band 1)){
    $m2=Read-Reply '0140'
    $h2=($m2 -replace '^0140\s+','' -replace ' ','')
    if($h2 -match '^4140[0-9A-F]{8}$'){
     $b2=[Convert]::ToUInt32($h2.Substring(4),16)
     foreach($pidNo in @(66,92,94)){
      if($b2 -band (1 -shl (32-($pidNo-64)))){
       $q='01'+$pidNo.ToString('X2')
       $result[$q]=Read-Reply $q
      }
     }
    }
   }
  }
  $result|ConvertTo-Json -Compress
  return
 }
 if($env:KM_SERVICE -eq 'freeze'){
  $stage='vehicle'
  $result=@{identity=$id}
  $dtc=Read-Reply '020200'
  $hx=($dtc -replace '^020200\s+','' -replace ' ','')
  if($hx -match '^420200[0-9A-F]{4}$'){
   $stage='values'
   $result['020200']=$dtc
   foreach($pidNo in @(4,5,11,12,13,15,16,17)){
    $q='02'+$pidNo.ToString('X2')+'00'
    $result[$q]=Read-Reply $q
   }
  }
  $result|ConvertTo-Json -Compress
  return
 }
 $stage='vehicle'
 $caps=Read-Reply '0100'
 $data=($caps -replace '^0100\s+','' -replace ' ','')
 if($data -notmatch '^4100[0-9A-F]{8}$'){throw 'Response'}
 $bits=[Convert]::ToUInt32($data.Substring(4),16)
 $stage='values'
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
    "missing":"Die Unterstützungsmaske bestätigt diese Abfrage nicht.",
    "info":"Keine eindeutige CAN-Antwort. Protokoll, Unterstützung und Anzahl der Antworten prüfen.",
    "port":"COM-Port nicht verfügbar. Anschluss, Treiber und andere Diagnoseprogramme prüfen.",
    "adapter":"Port geöffnet. Keine eindeutige ELM327-Kennung. Baudrate und Adapter prüfen.",
    "vehicle":"Adapter antwortet. Keine eindeutige OBD-II-Antwort auf 0100. Zündung und Protokoll prüfen.",
    "unsupported":"OBD-II antwortet. Keine der drei abgefragten Messgrößen wird unterstützt.",
    "values":"OBD-II antwortet. Unvollständige oder mehrdeutige Messung verworfen.",
}


def snapshot(port,baud,adapter_only=False,service="01"):
    from .obd_info import INFO,report
    if service not in ("01","03","carinfo","freeze",*INFO):raise ReadFailure("info")
    if not re.fullmatch(r"COM[1-9][0-9]{0,2}",port) or port not in ports() or baud not in ("38400","9600","115200"):
        raise ReadFailure("port")
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    r=subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",READ],
        env=dict(os.environ,KM_SERVICE=service,KM_OBD_PORT=port,KM_OBD_BAUD=baud,KM_ONLY_ADAPTER="1" if adapter_only else "0"),
        timeout=19,capture_output=True,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    data=json.loads(r.stdout)
    if not isinstance(data,dict):
        raise ValueError("Format")
    if "failure" in data:
        raise ReadFailure(data["failure"])
    if adapter_only:
        return identity(data)
    if service=="carinfo":
        from .car_info import snapshot as car_snapshot
        try:
            identity(data)
            replies={k:v for k,v in data.items() if isinstance(k,str) and re.fullmatch("01[0-9A-F]{2}",k)}
            return car_snapshot(replies,datetime.now(timezone.utc).isoformat(timespec="seconds"))
        except (ValueError,KeyError,TypeError) as error:
            raise ReadFailure("values") from error
    if service=="freeze":
        from .freeze_frame import snapshot as fz_snapshot
        try:
            identity(data)
            replies={k:v for k,v in data.items() if isinstance(k,str) and re.fullmatch("02[0-9A-F]{4}",k)}
            return fz_snapshot(replies,measured_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        except (ValueError,KeyError,TypeError) as error:
            raise ReadFailure("values") from error
    try:
        if service!="01":
            try:return report(data,service,identity(data))
            except (ValueError,KeyError,TypeError) as error:raise ReadFailure("info") from error
        return measurement(data)
    except ReadFailure:
        raise
    except ValueError as error:
        raise ReadFailure("values") from error


def discover(available=None):
    """Gently find a connected ELM327 without manual COM/baud picking. For each
    port and baud it sends ONLY the ATI probe (adapter_only); the first valid
    signature wins. A port held open by another program fails to open and is
    skipped, so nothing else on the bus is disturbed. Returns (port, baud,
    identity) or None. No OBD data command is sent during the search."""
    from .obd_adapter import first_adapter
    available = ports() if available is None else available

    def probe(port, baud):
        try:
            return snapshot(port, baud, adapter_only=True)
        except (ReadFailure, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            return None

    return first_adapter(available, probe)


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
        self.resize(790,530)
        self.busy=False
        box=QVBoxLayout(self)
        self.status=QLabel("Nicht verbunden")
        box.addWidget(self.status)
        prompt=QLabel("ELM327 · einmalige OBD-II-Abfrage. Nur im Stand an bestätigtem Adapter. Adapter-Suche sendet nur ATI; keine BMW-Steuergeräteerkennung.")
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
        self.auto=QPushButton("Adapter automatisch suchen · sendet nur ATI an jeden Port")
        self.auto.clicked.connect(self.auto_detect)
        box.addWidget(self.auto)
        self.service=QComboBox()
        for title,key in [("Messwerte   /   Kühlmittel, Drehzahl, Tempo","01"),("KM Car Info   /   Live-Messwerte, nur lesen","carinfo"),("Freeze-Frame   /   Werte beim Fehler, Mode 02","freeze"),("Kalibrierungskennung   /   CALID","0904"),("Prüfwert   /   CVN","0906"),("Steuergerätename   /   ECU","090A"),("Gespeicherte OBD-Fehler lesen   /   03","03"),("FIN lokal anzeigen   /   kein Export","0902")]:
            self.service.addItem(title,key)
        self.service.currentIndexChanged.connect(self.reset)
        box.addWidget(self.service)
        self.confirm=QCheckBox("Port und Adapter geprüft · Fahrzeug steht · Zündung an")
        box.addWidget(self.confirm)
        for v in (self.port,self.rate):
            v.currentIndexChanged.connect(self.reset)
        self.confirm.toggled.connect(self.enable)
        self.read.clicked.connect(lambda:self.run(False))
        self.file=QPushButton("Steuergerätebericht öffnen · KM JSON")
        self.file.clicked.connect(self.load)
        box.addWidget(self.file)
        self.lookup=QPushButton("Fehlercode nachschlagen · offline, ohne Fahrzeug")
        self.lookup.clicked.connect(self.explain_code)
        box.addWidget(self.lookup)
        self.journal=QPushButton("DPF-Beobachtungen · Head-Unit-Werte festhalten")
        self.journal.clicked.connect(self.open_journal)
        box.addWidget(self.journal)
        self.view=QPlainTextEdit()
        self.view.setReadOnly(True)
        box.addWidget(self.view)
        self.save=QPushButton("Einzelmessung als JSON speichern")
        self.save.clicked.connect(self.export)
        box.addWidget(self.save)
        self.hupage=QPushButton("Als Head-Unit-Seite exportieren · HTML")
        self.hupage.setEnabled(False)
        self.hupage.clicked.connect(self.export_hu)
        box.addWidget(self.hupage)
        self.reset()
    def enable(self):
        ready=not self.busy and self.port.currentIndex()>0 and self.rate.currentIndex()>0 and self.confirm.isChecked()
        self.read.setEnabled(ready)
        self.probe.setEnabled(ready)
        self.auto.setEnabled(not self.busy and self.port.count()>1)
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
    def _hu_supported(self):
        r=self.report
        return bool(r) and (r.get("schema")=="km.carinfo.snapshot/1"
                            or (r.get("schema")=="km.obd.read/1" and r.get("request")=="03"))
    def export_hu(self):
        if self.busy or not self._hu_supported():return
        from . import hu_report
        carinfo=self.report.get("schema")=="km.carinfo.snapshot/1"
        start="KM-Headunit-CarInfo.html" if carinfo else "KM-Headunit-Fehler.html"
        path=QFileDialog.getSaveFileName(self,"KM Head-Unit-Seite speichern",start,"HTML (*.html)")[0]
        if not path:return
        try:
            hu_report.export_from_report(path,self.report)
        except FileExistsError:
            self.view.appendPlainText("\nDatei existiert. Neuen Namen wählen.")
            return
        except (OSError,ValueError) as error:
            self.view.appendPlainText("\nExport fehlgeschlagen: %s"%error)
            return
        self.view.appendPlainText("\nHead-Unit-Seite gespeichert: "+path)
    def reset(self):
        self.report=None
        self.save.setEnabled(False)
        self.hupage.setEnabled(False)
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
    def explain_code(self):
        if self.busy:return
        from PySide6.QtWidgets import QInputDialog
        from .dtc_reference import explain,describe
        code,ok=QInputDialog.getText(self,"KM-Fehlerdatenbank","OBD-Code eingeben (z. B. P2002):")
        if not ok or not code.strip():return
        try:
            self.view.setPlainText("\n".join(describe(explain(code)))+"\n\nNur Erklärung aus der KM-Fehlerdatenbank · kein Fahrzeugzugriff.")
        except ValueError:
            self.view.setPlainText("Kein gültiger OBD-Code. Format wie P2002, P0401 oder U0100.")
    def open_journal(self):
        if self.busy:return
        from .dpf_panel import Journal
        Journal(self).exec()
    def auto_detect(self):
        if self.busy:return
        if self.port.count()<=1:
            self.reset()
            self.view.setPlainText("Kein serieller Port erkannt. Adapter anschließen und Ports aktualisieren.")
            return
        self.busy=True
        self.reset()
        controls=(self.port,self.rate,self.refresh,self.probe,self.read,self.file,
                  self.confirm,self.service,self.lookup,self.journal,self.auto)
        for control in controls:control.setEnabled(False)
        self.status.setText("Adapter suchen · nur ATI · bis alle Ports geprüft sind")
        self.view.setPlainText("Adapter automatisch suchen · sendet nur ATI an jeden Port · bitte warten …")
        loop=QEventLoop()
        timer=QTimer()
        try:
            available=[self.port.itemText(i) for i in range(1,self.port.count())]
            with ThreadPoolExecutor(max_workers=1) as pool:
                task=pool.submit(discover,available)
                timer.timeout.connect(lambda:loop.quit() if task.done() else None)
                timer.start(30)
                if not task.done():loop.exec()
                found=task.result()
            from .obd_adapter import report_line
            if found:
                port,baud,_=found
                index=self.port.findText(port)
                if index>=0:self.port.setCurrentIndex(index)
                index=self.rate.findText(baud)
                if index>=0:self.rate.setCurrentIndex(index)
                self.view.setPlainText(report_line(found)+
                    "\nPort und Baudrate sind gesetzt. Zum Lesen Haken setzen und „Einmal lesen“.")
            else:
                self.view.setPlainText(report_line(None))
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
            self.view.setPlainText("Suche fehlgeschlagen. Adapter, Treiber und Baudrate prüfen.")
        finally:
            timer.stop()
            self.busy=False
            for control in controls:control.setEnabled(True)
            self.status.setText("Nicht verbunden")
            self.enable()
    def run(self,adapter_only=False):
        if self.busy or not self.read.isEnabled():return
        self.busy=True
        self.reset()
        controls=(self.port,self.rate,self.refresh,self.file,self.confirm,self.service,self.lookup,self.journal,self.auto)
        for control in controls:control.setEnabled(False)
        self.view.clear()
        self.status.setText("Adapter prüfen …" if adapter_only else "Adapter und OBD-II prüfen · bis 19 Sekunden")
        loop=QEventLoop()
        timer=QTimer()
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                service=self.service.currentData()
                args=() if adapter_only or service=="01" else (service,)
                task=pool.submit(snapshot,self.port.currentText(),self.rate.currentText(),adapter_only,*args)
                timer.timeout.connect(lambda:loop.quit() if task.done() else None)
                timer.start(30)
                if not task.done():loop.exec()
                result=task.result()
            if adapter_only:
                self.view.setPlainText("Adapterantwort · "+result+"\\nFahrzeug nicht abgefragt. Kennung ist kein Echtheitsnachweis. Port geschlossen.")
            elif service=="carinfo":
                from .car_info import report_lines,consumption
                values={s["key"]:s["value"] for s in result["sensors"]}
                lpk=consumption(values.get("fuel_rate"),values.get("speed"))
                extra="" if lpk is None else "\nVerbrauch · %g L/100 km · aus Kraftstoffrate und Tempo"%lpk
                self.view.setPlainText("KM Car Info · "+result["measured_utc"]+" · OBD-II Mode 01 · Einzelmessung · nur lesen\n\n"+
                    "\n".join(report_lines(result))+extra)
                self.report=result
                self.save.setEnabled(True)
            elif service=="freeze":
                from .freeze_frame import report_lines as fz_lines,frozen_dtc
                text=("Freeze-Frame · "+(result.get("measured_utc") or "")+
                    " · OBD-II Mode 02 · Werte beim Fehler · nur lesen\n\n"+"\n".join(fz_lines(result)))
                code=frozen_dtc(result)
                if code:
                    from .dtc_reference import explain,describe
                    try:text+="\n\n— Auslösender Fehler erklärt —\n"+"\n".join(describe(explain(code)))
                    except ValueError:pass
                self.view.setPlainText(text)
                self.report=result
                self.save.setEnabled(True)
            elif service!="01":
                body="\n".join(result["values"]) or "Keine gespeicherten Codes in dieser Antwort."
                if service=="03" and result["values"]:
                    from .dtc_reference import explain,describe
                    blocks=[]
                    for code in result["values"]:
                        try:blocks.append("\n".join(describe(explain(code))))
                        except ValueError:blocks.append(code+" · Code nicht lesbar")
                    body="\n\n".join(blocks)
                self.view.setPlainText(result["label"]+"   /   "+result["measured_utc"]+
                    "\nOBD-II CAN · Einzelantwort · Port geschlossen\n\n"+body+
                    "\n\nKeine vollständige Steuergeräteinventur oder Firmware-Datei.")
                if service!="0902":
                    self.report=result
                    self.save.setEnabled(True)
            else:
                self.view.setPlainText("Adapter · "+result["adapter_response"]+"  |  OBD-II antwortet · "+result["measured_utc"]+
                    "\\nEinzelmessung · Port geschlossen · Modell und Steuergeräte unbekannt\\n\\n"+"\\n".join(lines(result)))
                self.report=result
                self.save.setEnabled(True)
        except ReadFailure as e:
            self.view.setPlainText(ERRORS.get(str(e),"Keine eindeutige Antwort."))
        except subprocess.TimeoutExpired:
            self.view.setPlainText("Zeitüberschreitung · Verbindung beendet. Keine Messung übernommen.")
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
            self.view.setPlainText("Keine eindeutige Antwort. Adapter, Protokoll und Baudrate prüfen. Keine Messung übernommen.")
        finally:
            timer.stop()
            self.busy=False
            for control in controls:control.setEnabled(True)
            self.status.setText("Nicht verbunden")
            self.enable()
            self.hupage.setEnabled(self._hu_supported())
