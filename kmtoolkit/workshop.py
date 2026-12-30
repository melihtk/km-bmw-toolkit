"""KM Workshop. Native Qt views, read-only adapters, local exports."""
from datetime import datetime
import json
from PySide6.QtCore import Qt, QBuffer, QIODevice, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QPdfWriter, QTextDocument
from PySide6.QtWidgets import (QApplication,QDialog,QHBoxLayout,QVBoxLayout,QWidget,
    QComboBox,QTableWidget,QTableWidgetItem,QHeaderView,QPushButton,QFileDialog,
    QAbstractItemView,QPlainTextEdit,QSplitter)
from .brand import label, icon
from .reports import parse,table,redacted,from_doc,LIMIT
from .vehicles import Vehicle
from . import adapters, records
from .connections import Connections
from .diagnosis import Reader

ERRORS=(ValueError,TypeError,KeyError,IndexError,AttributeError,RecursionError,OverflowError,OSError)


def compare_pdf(data):
    lines=["KM MOTOREN     /     MESSVERGLEICH",
           "Fahrzeug und externe Referenz ungeprüft. Einheit und Prüfbedingungen abgleichen.",""]
    for key in ("a","b"):
        item=data[key]
        stamp=item["report"]["at"] or "Messzeit unbekannt"
        lines.append(key.upper()+"    "+item["source"]+"    /    "+stamp)
    lines+=["","Kanal    |    A    |    B    |    B − A",""]
    lines.extend("   |   ".join(row) for row in data["comparison"])
    return render_pdf("\n".join(lines))


def pdf(report):
    return render_pdf("KM MOTOREN     /     WERKSTATTBERICHT\n\n"+report["origin"]+
        "\n"+(report["at"] or "Messzeit unbekannt")+
        "\nFahrzeug ungeprüft. Nur markierte Einzelwerte und standardisierte Codes.\n"
        "Keine FIN, Gerätekennungen oder Freitexte. Keine Reparaturfreigabe.\n\n"+
        "\n\n".join("   |   ".join(row) for row in table(report)))


def render_pdf(text):
    """Render a plain text report to memory before an exclusive filesystem write."""
    buf=QBuffer()
    buf.open(QIODevice.WriteOnly)
    writer=QPdfWriter(buf)
    writer.setCreator("KM Fahrzeug-Toolkit")
    writer.setTitle("KM Werkstattbericht")
    writer.setResolution(120)
    doc=QTextDocument()
    doc.setPlainText(text)
    doc.print_(writer)
    del writer
    buf.close()
    data=bytes(buf.data())
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-128:]:raise ValueError()
    return data


class Plot(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(134)
        self.setMaximumHeight(180)
        self.setData([], "")
    def setData(self,points,legend):
        self.points=points
        self.legend=legend
        self.setVisible(len(points)>1)
        self.update()
    def paintEvent(self,event):
        pts=self.points
        if len(pts)<2:return
        painter=QPainter(self)
        try:
            painter.fillRect(self.rect(),QColor("#171c25"))
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QColor("#cfd8e9"))
            painter.drawText(14,22,self.legend)
            low=min(min(p[1:]) for p in pts)
            high=max(max(p[1:]) for p in pts)
            if high==low:low-=1;high+=1
            width,height=self.width()-110,self.height()-65
            for y,v in ((38,high),(38+height,low)):
                painter.setPen(QColor("#cfd8e9"))
                painter.drawText(8,y+5,f"{v:.5g}")
                painter.setPen(QColor("#354051"))
                painter.drawLine(76,y,self.width()-34,y)
            painter.setPen(QColor('#cfd8e9'))
            for x,v in ((74,pts[0][0]),(self.width()-80,pts[-1][0])):
                painter.drawText(x,self.height()-7,f"{v:g}")
            painter.setPen(QPen(QColor("#303c4d"),1))
            for n in range(1,4):
                y=38+int(height*n/4)
                painter.drawLine(76,y,self.width()-34,y)
            for j in range(1,len(pts[0])):
                painter.setPen(QPen(QColor("#ff536d" if j==1 else "#66d1df"),2.5))
                last=None
                for pt in pts:
                    point=QPointF(76+(pt[0]-pts[0][0])*width/(pts[-1][0]-pts[0][0]),
                                  38+height*(high-pt[j])/(high-low))
                    if last is not None:painter.drawLine(last,point)
                    if len(pts)<=60:painter.drawEllipse(point,2.4,2.4)
                    last=point
        finally:
            painter.end()


class Workshop(QDialog):
    def __init__(self,parent=None,vehicle=None,method="file"):
        super().__init__(parent)
        from .home import CSS
        self.setStyleSheet(CSS)
        self.setWindowTitle("KM Fahrzeug-Toolkit   /   Werkstatt")
        self.setWindowIcon(icon())
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1180,screen.width()-26),min(768,screen.height()-54))
        self.current=None
        self.history=[]
        self.device=None
        self.car=records.vehicle(vehicle)
        self.context=(" · ".join(filter(None,[vehicle.brand,vehicle.model,vehicle.series])) if
                      isinstance(vehicle,Vehicle) else "Ohne Modellauswahl")
        root=QVBoxLayout(self)
        root.setContentsMargins(22,18,22,18)
        root.setSpacing(12)
        top=QHBoxLayout()
        top.addWidget(label("KM   /   WERKSTATT     •     RC19.1","accent"))
        top.addStretch()
        self.transport=label("●  Nicht verbunden    /    Einzelabfragen","muted",True)
        top.addWidget(self.transport)
        root.addLayout(top)
        titlebar=QHBoxLayout()
        titlebar.addWidget(label("Diagnose & Messwerte","title"))
        titlebar.addStretch()
        self.drive=QPushButton("KM Drive")
        self.drive.clicked.connect(self.open_drive)
        titlebar.addWidget(self.drive)
        self.book=QPushButton("Fahrzeugakte")
        self.book.setObjectName("main")
        self.book.clicked.connect(self.open_cases)
        titlebar.addWidget(self.book)
        root.addLayout(titlebar)
        self.info=label(self.context+"    ·    Katalog / eigene Angabe    ·    Fahrzeug ungeprüft","muted",True)
        root.addWidget(self.info)
        split=QSplitter(Qt.Horizontal)
        root.addWidget(split,1)
        left=QWidget()
        split.addWidget(left)
        sidebar=QVBoxLayout(left)
        sidebar.setContentsMargins(0,0,14,0)
        sidebar.addWidget(label("01    VERBINDUNG","accent"))
        self.connect=QPushButton("Adapter auswählen")
        self.connect.clicked.connect(self.wizard)
        sidebar.addWidget(self.connect)
        self.device_info=label("","muted",True)
        sidebar.addWidget(self.device_info)
        self.read=QPushButton("OBD-II lesen")
        self.read.setObjectName("main")
        self.read.clicked.connect(self.measure)
        sidebar.addWidget(self.read)
        sidebar.addSpacing(10)
        sidebar.addWidget(label("02    LOKALER BERICHT","accent"))
        self.format=QComboBox()
        for title,key in [("Automatisch erkennen","auto"),("Carly · DTC","carly"),("Opel · OP-COM","opcom"),
                          ("VW / Audi · VCDS","vag"),("Einzelcodes","codes")]:
            self.format.addItem(title,key)
        sidebar.addWidget(self.format)
        self.load=QPushButton("Datei öffnen …")
        self.load.clicked.connect(self.open_file)
        sidebar.addWidget(self.load)
        self.input=QPlainTextEdit()
        self.input.setPlaceholderText("Fehlercodes oder Bericht einfügen\nEin Code je Zeile · Text, KM JSON, Prüfstand-CSV")
        self.input.setMaximumHeight(135)
        sidebar.addWidget(self.input,1)
        self.analyse=QPushButton("Text auswerten")
        self.analyse.clicked.connect(lambda:self.process(self.input.toPlainText()))
        sidebar.addWidget(self.analyse)
        self.input.textChanged.connect(self.invalidate)
        self.format.currentIndexChanged.connect(self.invalidate)
        self.clear=QPushButton("Sitzung leeren")
        self.clear.clicked.connect(self.reset)
        sidebar.addWidget(self.clear)
        right=QWidget()
        split.addWidget(right)
        body=QVBoxLayout(right)
        body.setContentsMargins(14,0,0,0)
        body.setSpacing(9)
        self.head=label("","heading",True)
        body.addWidget(self.head)
        self.note=label("","muted",True)
        body.addWidget(self.note)
        self.grid=QTableWidget(0,4)
        self.grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.grid.setAlternatingRowColors(True)
        self.grid.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.grid.setShowGrid(False)
        self.grid.verticalHeader().hide()
        self.grid.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch)
        for i,width in enumerate((85,110,95)):self.grid.setColumnWidth(i,width)
        self.grid.setTextElideMode(Qt.ElideNone)
        self.grid.setWordWrap(True)
        body.addWidget(self.grid,2)
        self.detail=label("","muted",True)
        body.addWidget(self.detail)
        self.grid.itemSelectionChanged.connect(self.explain)
        self.channel=QComboBox()
        self.channel.currentIndexChanged.connect(self.graph)
        body.addWidget(self.channel)
        self.plot=Plot()
        body.addWidget(self.plot)
        self.log=label("","muted",True)
        body.addWidget(self.log)
        bar=QHBoxLayout()
        self.compare=QPushButton("Vergleichen …")
        self.compare.clicked.connect(lambda:self.open_file(True))
        bar.addWidget(self.compare)
        bar.addStretch()
        self.json=QPushButton("JSON speichern")
        self.pdf=QPushButton("PDF erstellen")
        self.json.clicked.connect(lambda:self.save("json"))
        self.pdf.clicked.connect(lambda:self.save("pdf"))
        bar.addWidget(self.json)
        bar.addWidget(self.pdf)
        body.addLayout(bar)
        split.setSizes([280,790])
        self.select(method)
        self.reset()

    def select(self,key):
        self.device=key
        self.device_info.setText(adapters.PROFILES[key].capability)
        self.format.setCurrentIndex(max(0,self.format.findData(key)))
        self.read.setVisible(key=="elm")

    def open_drive(self):
        from .drive_ui import Drive
        dlg=Drive(self)
        dlg.exec()
        dlg.deleteLater()

    def open_cases(self):
        from .casebook import CaseBook
        dlg=CaseBook(self)
        accepted=dlg.exec()
        chosen=dlg.chosen
        dlg.deleteLater()
        if accepted and chosen:
            self.reset()
            self.display(chosen[0])
            self.head.setText("Fahrzeugakte   /   gespeicherte Messung")
            if len(chosen)>1:self.append(chosen[1])

    def on_link(self,phase,channel,detail,card,body):
        if phase in ("reading","search"):
            self.invalidate()
        if channel.startswith("ENET"):
            self.select("enet")
        phase_text={"verified":"Verbunden · FIN bestätigt", "reading":"Prüfung läuft",
            "search":"Gateway suchen", "found":"FIN vergleichen", "lost":"Verbindung verloren",
            "fail":"Getrennt · keine Messung", "partial":"Teilweise gelesen · getrennt",
            "done":"Messung beendet · getrennt","adapter":"Adapter geprüft · Port geschlossen"}
        self.transport.setText(channel+"   /   "+phase_text[phase])
        if channel.startswith("ENET"):
            self.log.setText(detail)

    def wizard(self):
        d=Connections(self,self.device)
        ok=d.exec()
        key=d.choice.currentData()
        d.deleteLater()
        if not ok:return
        self.reset()
        self.select(key)
        if key=="elm":self.measure()
        elif key in ("file","external") and hasattr(self.parent(),"files"):self.parent().files("single")
        else:self.input.setFocus()

    def measure(self):
        if self.device!="elm":return
        self.invalidate()
        dlg=Reader(self)
        dlg.setWindowTitle("KM   /   ELM327 · einmalig lesen")
        dlg.service.setCurrentIndex(dlg.service.findData("extended"))
        accepted=dlg.exec()
        doc=dlg.report if accepted else None
        samples=list(dlg.samples)
        dlg.deleteLater()
        if not doc:
            self.log.setText("Keine neue Messung übernommen. Anschluss geschlossen.")
            return
        if doc.get("request") in ("0904","0906","090A"):
            self.head.setText("OBD-II · Identifikation")
            self.note.setText(doc["label"]+"   /   "+doc["measured_utc"])
            self.rows([(doc["request"],"OBD-II","Einzelantwort",x) for x in doc["values"]])
            self.log.setText("Keine Modellzuordnung. Kennungen nur im Lesedialog separat speichern.")
            return
        self.display(from_doc(doc),True)
        if len(samples)>1:
            self.series=[from_doc(x) for x in samples]
            self.history=[self.series[0]]
            for item in self.series[1:]:self.append(item)
            self.log.setText(f"{len(samples)} Einzelmessungen. Die Fahrzeugakte übernimmt diese Serie. Der Einzelexport enthält die letzte Messung.")

    def invalidate(self):
        self.current=None
        self.direct=False
        self.series=[]
        self.history=[]
        self.detail.clear()
        self.detail.hide()
        self.grid.setRowCount(0)
        self.grid.setHorizontalHeaderLabels(["Code","Bereich","Wert","Hinweis"])
        self.plot.setData([],"")
        self.channel.hide()
        self.head.setText("Bereit zur Prüfung")
        self.note.setText("Wähle einen Adapter für eine Einzelabfrage oder öffne einen vorhandenen Bericht.")
        self.log.setText("Nur lokale Verarbeitung. Keine automatische Übertragung oder Fehlerlöschung.")
        for b in (self.json,self.pdf,self.compare):b.setEnabled(False)

    def reset(self):
        self.input.clear()
        self.invalidate()

    def open_file(self,compare=False):
        name=QFileDialog.getOpenFileName(self,"Lokale Messung" if compare else "Autorisierter Bericht",
                                        "","Berichte (*.txt *.log *.json *.csv)")[0]
        if not name:return
        if not compare:self.reset()
        try:
            with open(name,"rb") as stream:data=stream.read(LIMIT+1)
            if len(data)>LIMIT:raise ValueError()
            try:text=data.decode("utf-8-sig")
            except UnicodeDecodeError:text=data.decode("cp1252")
            if compare:self.append(parse(text))
            else:self.process(text)
        except ERRORS:
            self.log.setText("Datei nicht lesbar oder keine vergleichbaren, zeitlich eindeutigen Messwerte. Max. 256 KiB.")

    def process(self,text):
        self.invalidate()
        try:self.display(parse(text,self.format.currentData()))
        except ERRORS:
            self.invalidate()
            self.head.setText("Bericht nicht übernommen")
            self.note.setText("Format, Einheiten, Codeanzahl und Vollständigkeit prüfen. Nur einzelne gültige Antworten verwenden.")

    def explain(self):
        i=self.grid.currentRow()
        if self.current and i>=0 and i<len(self.current["codes"]):
            full=list(table(self.current))[i]
            self.detail.setText(full[0]+"   /   "+full[-1])
            self.detail.show()
        else:self.detail.hide()

    def rows(self,rows):
        if self.current and self.current["codes"]:
            self.grid.setHorizontalHeaderLabels(["DTC","Bereich","Status","Befund"])
            for i in range(len(self.current["codes"])):
                rows[i]=(*rows[i][:3],rows[i][3].split(" · ")[0])
        if self.current and (self.current["values"] or self.current["signals"]):
            self.grid.setHorizontalHeaderLabels(["PID / Quelle","Messgröße","Wert","Einheit"])
        self.grid.setColumnWidth(0,85)
        self.grid.setColumnWidth(1,110 if self.width()<955 else 170)
        self.grid.setColumnWidth(2,95 if self.width()<955 else 135)
        self.grid.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row):
                self.grid.setItem(i,j,QTableWidgetItem(value))
        self.grid.resizeRowsToContents()
        if rows:self.grid.selectRow(0)

    def display(self,r,direct=False):
        self.current=r
        self.direct=direct
        self.head.setText("OBD-II   /   Einzelabfrage abgeschlossen" if direct else r["origin"])
        self.note.setText((r["at"] or "Zeit unbekannt")+"   ·   "+("Port geschlossen" if direct else "Datei oder Texteingabe")+"   ·   keine Live-Verbindung")
        rows=list(table(r))
        if r.get("inventory"):self.grid.setHorizontalHeaderLabels(["Adresse","Steuergerät","Hardware","Software"])
        elif r["curves"]:self.grid.setHorizontalHeaderLabels(["Drehzahl","Reihenfolge","Drehmoment","Leistung"])
        self.rows(rows)
        self.log.setText(f"{len(rows)} Zeilen   ·   Auszug ohne Freitexte und Gerätekennungen exportierbar.")
        try:redacted(r)
        except ERRORS:
            self.log.setText("Nur lokale Anzeige. Kein exportierbarer Auszug ohne private Felder.")
        else:
            self.pdf.setEnabled(True)
            self.json.setEnabled(True)
        if r["curves"]:
            self.plot.setData([(x["rpm"],x["vorher_nm"],x["nachher_nm"]) for x in r["curves"]],
                              "Drehmoment in Nm   /   U/min    ·    Rot vorher    ·    Türkis nachher")
        if r["at"] and self.fields(r):
            self.history=[r]
            self.compare.setEnabled(True)

    @staticmethod
    def fields(r):
        return {(x.get("pid") or x["key"],x["label"],x["unit"]):x["value"]
                for x in r["values"]+r["signals"] if x["unit"]!="status"}

    def append(self,r):
        if not self.history or not r["at"] or len(self.history)>=100:raise ValueError()
        points=sorted(self.history+[r],key=lambda t:datetime.fromisoformat(t["at"]))
        if len(set(datetime.fromisoformat(p["at"]) for p in points))!=len(points):raise ValueError()
        shared=set.intersection(*(set(self.fields(x)) for x in points))
        if not shared:raise ValueError()
        self.history=points
        self.channel.clear()
        for k in sorted(shared):self.channel.addItem(k[1]+"  /  "+k[2],list(k))
        self.channel.show()
        self.graph()

    def graph(self):
        if self.channel.currentIndex()<0 or len(self.history)<2:return
        k=tuple(self.channel.currentData())
        start=datetime.fromisoformat(self.history[0]["at"])
        pts=[((datetime.fromisoformat(r["at"])-start).total_seconds(),self.fields(r)[k]) for r in self.history]
        self.plot.setData(pts,f"{k[1]}  ·  {k[2]}     /     {len(pts)} Messungen     /     Bereich {min(x[1] for x in pts):g} bis {max(x[1] for x in pts):g}     /     Zeit in s")
        self.log.setText(f"{len(pts)} Messungen   ·   Änderung {pts[-1][1]-pts[0][1]:+.4g} {k[2]}   ·   Fahrzeuggleichheit ungeprüft. Export der ersten geöffneten Messung.")

    def save(self,kind):
        if not self.current:return
        name=QFileDialog.getSaveFileName(self,"Neuer Auszug","KM-Bericht."+kind,kind.upper()+" (*."+kind+")")[0]
        if not name:return
        try:
            data=redacted(self.current)
            raw=pdf(data) if kind=="pdf" else json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
            with open(name,"xb") as stream:stream.write(raw)
            self.log.setText("Auszug lokal gespeichert.")
        except ERRORS:
            self.log.setText("Speichern fehlgeschlagen. Neuen Dateinamen wählen und Schreibrechte prüfen.")


def launch(parent,vehicle=None,method="file"):
    dlg=Workshop(parent,vehicle,method)
    try:dlg.exec()
    finally:dlg.deleteLater()
