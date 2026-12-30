"""Local Qt host. No serial, network, ECU, or HMI transport."""
from datetime import datetime,timezone
import json
import math
from PySide6.QtCore import Qt,QRectF,QPointF,QRect
from PySide6.QtGui import QColor,QFont,QPainter,QPen,QRadialGradient
from PySide6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QPushButton,
    QFileDialog,QButtonGroup,QSlider,QApplication,QSizePolicy)
from . import drive,reports
from .brand import label,icon

GROUPS=(("Antrieb",("oil","coolant","rpm","torque")),
        ("Luft & Druck",("boost","map","ambient","absolute")),
        ("Partikelfilter",("dpf","exhaust","soot","ash")))
ERRORS=(ValueError,KeyError,TypeError,IndexError,OverflowError,RecursionError,AttributeError,OSError)
SCALE={"oil":(-40,220),"coolant":(-40,220),"rpm":(0,8000),"torque":(-200,800),
       "boost":(-100,300),"map":(0,260),"ambient":(0,260),"absolute":(0,3000),
       "dpf":(-100,500),"exhaust":(-50,950),"soot":(0,100),"ash":(0,200)}


def fmt(v):
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".",",")


class Instrument(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(264,286)
        self.reading=None

    def show_value(self,v):
        self.reading=v
        self.setAccessibleName(v.channel.label+" "+(fmt(v.number)+" "+v.channel.unit if v.number is not None else "nicht verfügbar"))
        self.update()

    def paintEvent(self,event):
        if not self.reading:return
        r=self.reading
        value=r.number
        c=r.channel
        low,high=SCALE[c.key]
        if value is not None:
            low=min(low,math.floor(value/10)*10)
            high=max(high,math.ceil(value/10)*10)
        p=QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.translate(self.width()/2,self.height()/2)
            factor=min(self.width()/400,self.height()/388)
            p.scale(factor,factor)
            grad=QRadialGradient(0,0,179)
            grad.setColorAt(0,QColor("#222836"))
            grad.setColorAt(1,QColor("#10151d"))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawEllipse(QPointF(0,0),180,180)
            p.setBrush(Qt.NoBrush)
            box=QRectF(-163,-163,326,326)
            def arc(color,width,fraction):
                p.setPen(QPen(QColor(color),width,Qt.SolidLine,Qt.RoundCap))
                p.drawArc(box,222*16,-round(264*16*fraction))
            arc("#343d4b",10,1)
            for i in range(61):
                p.save()
                p.rotate(-132+264*i/60)
                big=i%5==0
                p.setPen(QPen(QColor("#bfc9d8" if big else "#566276"),2 if big else 1))
                p.drawLine(0,-148,0,-136 if big else -142)
                p.restore()
            if value is not None:
                fraction=(value-low)/(high-low)
                arc("#ff4057",10,fraction)
                p.save()
                p.rotate(-132+264*fraction)
                p.setPen(QPen(QColor("#fff1f3"),4,Qt.SolidLine,Qt.RoundCap))
                p.drawLine(0,-174,0,-155)
                p.restore()
            def centered(y,size,text,color,weight=600,x=0,width=302):
                font=QFont(self.font())
                font.setPixelSize(size)
                font.setWeight(QFont.Weight(weight))
                p.setFont(font)
                p.setPen(QColor(color))
                p.drawText(QRectF(x-width/2,y-0.83*size,width,size*1.65),Qt.AlignCenter,text)
            centered(-64,17,c.label,"#dbe3ef")
            number=fmt(value) if value is not None else "—"
            centered(-6,min(69,222//len(number)*3//2),number,"#f7f9fd",700)
            centered(52,19,c.unit if value is not None else "Nicht verfügbar","#a9bacf")
            centered(133,14,str(low),"#cdd4df",500,-111,90)
            centered(133,14,str(high),"#cdd4df",500,111,90)
            centered(108,13,"KM   /   DRIVE","#ff6374",700)
        finally:p.end()


class Metric(QPushButton):
    """Use native focus/keyboard behaviour and keep long labels within their column."""
    def assign(self,v):
        self.title=v.channel.label
        self.has_value=v.number is not None
        self.quantity=fmt(v.number)+" "+v.channel.unit if self.has_value else "Nicht verfügbar"
        self.note=v.note
        if "_" in self.note and not self.note.startswith("Bericht"):
            self.note="Bericht · "+self.note
        if len(self.note)==4 and self.note.startswith("01"):
            self.note="PID 01 "+self.note[2:]
        if self.note.startswith("01 "):self.note="PID "+self.note
        if not self.has_value and v.note==v.channel.proof:self.note="Kein Messnachweis"
        self.setAccessibleName(" · ".join((self.title,self.quantity,self.note)))
        self.update()

    def paintEvent(self,event):
        super().paintEvent(event)
        if not hasattr(self,"title"):return
        p=QPainter(self)
        try:
            def draw(text,rect,size,color,bold,side):
                font=QFont(self.font())
                font.setPixelSize(size)
                font.setBold(bold)
                p.setFont(font)
                p.setPen(QColor(color))
                p.drawText(rect,side|Qt.AlignVCenter,p.fontMetrics().elidedText(text,Qt.ElideRight,rect.width()))
            w,h=self.width(),self.height()
            width=int(w*.56)
            step=min(h//2,22)
            draw(self.title,QRect(16,h//2-step,width-17,step),15 if w>=400 else 13,"#f5f7fb",True,Qt.AlignLeft)
            draw(self.note,QRect(16,h//2,width-17,step),12,"#b4c3d5",False,Qt.AlignLeft)
            draw(self.quantity,QRect(width,1,w-width-16,h-2),(22 if w>=445 else 16) if self.has_value else 13,
                 "#ffffff" if self.has_value else "#b4c3d5",self.has_value,Qt.AlignRight)
        finally:p.end()


class Drive(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("KM Drive · lokale Instrumente")
        self.setWindowIcon(icon())
        area=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1080,area.width()-26),min(695,area.height()-48))
        self.setStyleSheet(parent.styleSheet()+"""
        QDialog {background:#0e1117}
        QLabel#driveHead {color:#f6f8fc;font-size:26px;font-weight:bold}
        QLabel#proof {color:#cbd6e5;font-size:13px}
        QPushButton#signal {text-align:left;padding:8px 14px;font-size:14px;background:#191e28;
           border:1px solid #2e3643;border-left:3px solid #384355;border-radius:5px}
        QPushButton#signal:hover {background:#232c3a}
        QPushButton#signal:checked {background:#27202a;border-left:3px solid #ff4057;color:white}
        QPushButton#tab:checked {background:#c51d35;border-color:#f84259;color:white}
        QSlider::groove:horizontal {height:4px;background:#343f51}
        QSlider::sub-page:horizontal {background:#fa4055}
        QSlider::handle:horizontal {width:14px;background:white;border-radius:7px;margin:-5px 0}
        """)
        self.frames=[]
        self.frame=None
        self.active=0
        box=QVBoxLayout(self)
        box.setContentsMargins(24,16,24,18)
        box.setSpacing(10)
        header=QHBoxLayout()
        box.addLayout(header)
        header.addWidget(label("KM DRIVE","driveHead"))
        header.addStretch()
        header.addWidget(label("HOST-VORSCHAU    /    KEINE LIVE-VERBINDUNG","caption"))
        self.load=QPushButton("Messdatei öffnen")
        self.load.clicked.connect(self.open_file)
        header.addWidget(self.load)
        self.origin=label("","proof",True)
        box.addWidget(self.origin)
        tabs=QHBoxLayout()
        box.addLayout(tabs)
        self.tabs=QButtonGroup(self)
        for i,(name,_) in enumerate(GROUPS):
            item=QPushButton(name)
            item.setCheckable(True)
            item.setObjectName("tab")
            self.tabs.addButton(item,i)
            tabs.addWidget(item,1)
        self.tabs.idClicked.connect(self.page)
        center=QHBoxLayout()
        center.setSpacing(22)
        box.addLayout(center,1)
        self.dial=Instrument()
        center.addWidget(self.dial,46)
        right=QVBoxLayout()
        center.addLayout(right,54)
        self.rows=QButtonGroup(self)
        for i in range(4):
            item=Metric()
            item.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
            item.setMinimumHeight(56)
            item.setCheckable(True)
            item.setObjectName("signal")
            self.rows.addButton(item,i)
            right.addWidget(item,1)
        self.rows.idClicked.connect(self.focus_value)
        self.hint=label("","muted",True)
        box.addWidget(self.hint)
        line=QHBoxLayout()
        box.addLayout(line)
        self.pos=label("","caption")
        line.addWidget(self.pos)
        self.slider=QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("Einzelmessung auswählen")
        self.slider.valueChanged.connect(self.position)
        line.addWidget(self.slider,1)
        self.pos.setMinimumWidth(158)
        end=QPushButton("Schließen")
        end.setMaximumWidth(164)
        end.clicked.connect(self.reject)
        line.addWidget(end)
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
        try:
            docs=parent.series or (parent.history if len(parent.history)>1 else [parent.current])
            if docs and docs[0]:
                self.present([drive.project(d,parent.direct and (d is parent.current or bool(parent.series))) for d in docs])
            else:self.empty()
        except ERRORS:self.empty("Kein nutzbarer Zeitstempel oder kein passender Messkanal.")

    def empty(self,reason="Messung in der Werkstatt auswählen oder eine lokale JSON-Messdatei öffnen."):
        self.frames=[]
        self.frame=None
        self.slider.hide()
        self.pos.setText("Keine Messung")
        self.origin.setStyleSheet("")
        self.origin.setText(reason)
        self.page(0)

    def open_file(self):
        name=QFileDialog.getOpenFileName(self,"Einzelmessung öffnen","","KM JSON (*.json)")[0]
        if not name:return
        self.empty()
        try:
            from .ecu_files import local
            from pathlib import Path
            p=local(Path(name))
            if not p.is_file():raise ValueError()
            with p.open("rb") as stream:raw=stream.read(reports.LIMIT+1)
            if len(raw)>reports.LIMIT:raise ValueError()
            self.ingest(raw.decode("utf-8-sig"))
        except ERRORS:self.empty("Datei ungültig oder unlesbar. Pfad, Größe und Format prüfen.")

    def ingest(self,text):
        self.empty()
        try:
            if len(text)>reports.LIMIT:raise ValueError()
            d=json.loads(text,object_pairs_hook=reports.unique)
            if d["schema"]=="km.drive.obd/1":f=drive.capture(text)
            else:f=drive.project(reports.from_doc(d))
            self.present([f])
        except ERRORS:self.empty("Messung verworfen. Zeit, Quelle, Einheiten, PID-Masken und Duplikate prüfen.")

    def present(self,frames):
        if not 1<=len(frames)<=100:raise ValueError()
        self.frames=frames
        self.slider.blockSignals(True)
        self.slider.setRange(0,len(frames)-1)
        self.slider.setValue(len(frames)-1)
        self.slider.blockSignals(False)
        self.slider.setVisible(len(frames)>1)
        self.active=next((i for i,(_,keys) in enumerate(GROUPS)
                          if any(frames[-1].get(k).number is not None for k in keys)),0)
        self.position(len(frames)-1)

    def position(self,index):
        if not 0<=index<len(self.frames):return
        self.frame=f=self.frames[index]
        self.pos.setText(f"Einzelmessung   {index+1} / {len(self.frames)}")
        at=datetime.fromisoformat(f.stamp).astimezone(timezone.utc)
        self.origin.setStyleSheet("color:#ffd077;font-weight:bold" if f.origin==drive.Origin.DEMO else "")
        self.origin.setText(f"{f.origin.value}    ·    {at:%d.%m.%Y   %H:%M:%S} UTC    ·    Historischer Auszug")
        self.page(self.active)

    def reading(self,k):
        if self.frame:return self.frame.get(k)
        return drive.Value(drive.BY_KEY[k],None,"Keine Messung")

    def page(self,index):
        self.active=index
        self.tabs.button(index).setChecked(True)
        available=[]
        for i,key in enumerate(GROUPS[index][1]):
            v=self.reading(key)
            item=self.rows.button(i)
            if v.number is not None:available.append(i)
            item.assign(v)
        self.focus_value(available[0] if available else 0)

    def focus_value(self,i):
        self.rows.button(i).setChecked(True)
        v=self.reading(GROUPS[self.active][1][i])
        self.dial.show_value(v)
        note={"boost":"Saugrohrdruck abzüglich Umgebungsdruck. Negative Werte bedeuten Unterdruck.",
              "torque":"Aus Ist-Prozent und Referenzmoment berechnet. Keine Prüfstandsmessung.",
              "absolute":"Absolutdruck aus dem Bericht. Kein Relativdruck."}.get(v.channel.key,
              "Skala nur zur Orientierung. Keine fahrzeugspezifischen Grenzwerte oder Freigaben.")
        self.hint.setText(note+"    ·    Keine Installation auf iDrive.")
