"""Selection is local. OBD replies never become catalog evidence."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget,QFrame,QPushButton,QHBoxLayout,QVBoxLayout,
    QScrollArea,QStackedWidget,QApplication,QTableWidget,QTableWidgetItem,QHeaderView,
    QAbstractItemView,QLineEdit,QComboBox,QFileDialog,QMenu)
from .brand import STYLE,icon,label,mark
from .cockpit import Coupe
from .releases import VERSION
from .connections import Connections,METHODS
from .update_ui import Updates,last,blocked
from .catalog import REFERENCE,from_report
from . import user_catalog

CSS=STYLE+"""
QFrame#rail {background:#171a21;border-right:1px solid #303540}
QLabel#caption {color:#b6c0d1;font-size:12px;font-weight:600}
QTableWidget {background:#161921;alternate-background-color:#191d26;border:1px solid #303642;
              outline:none;selection-background-color:#502631;selection-color:#ffffff}
QTableWidget::item {padding:4px;border-bottom:1px solid #292e38}
QTableWidget::item:selected {border-bottom:1px solid #c74454;background:#502631;color:white}
QHeaderView::section {background:#232832;color:#c9d2e2;padding:9px 6px;font-size:12px;font-weight:bold;border:0}
QComboBox {padding:8px;background:#20242d}
QComboBox QAbstractItemView {selection-background-color:#742637;selection-color:white}
QLineEdit {padding:10px;border-color:#414959;background:#1a1e27}
QLineEdit:focus,QComboBox:focus {border-color:#ff6371}
QPushButton {padding:8px 12px}
QPushButton#flat {background:transparent;color:#c6cfe0;border:1px solid #414959}
QPushButton#flat:hover {background:#303847;color:white}
QMenu {background:#1b1f29;border:1px solid #414959;padding:6px}
QMenu::item {padding:9px 24px}
QMenu::item:selected {background:#562634}
QScrollBar:vertical {width:12px}
"""

class Home(QStackedWidget):
    def __init__(self,manager):
        super().__init__()
        self.manager=manager
        self.setWindowTitle("KM BMW Toolkit   /   "+VERSION)
        self.setWindowIcon(icon())
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1240,screen.width()-24),min(810,screen.height()-54))
        area=QScrollArea()
        area.setFrameShape(QFrame.NoFrame)
        area.setStyleSheet(CSS)
        area.setWidgetResizable(True)
        self.addWidget(area)
        body=QWidget()
        area.setWidget(body)
        page=QVBoxLayout(body)
        page.setContentsMargins(0,0,0,0)
        page.setSpacing(0)
        top=QHBoxLayout()
        top.setContentsMargins(22,14,22,14)
        logo=label("")
        logo.setPixmap(mark(38))
        top.addWidget(logo)
        top.addWidget(label(" BMW Toolkit","heading"))
        top.addWidget(label("    /    "+VERSION,"muted"))
        top.addStretch()
        self.connection=label("●   Nicht verbunden    ","muted")
        top.addWidget(self.connection)
        self.method="file"
        self.reading=False
        self.connect_btn=QPushButton("Verbindung wählen")
        self.connect_btn.clicked.connect(self.choose)
        self.open_original=QPushButton("Original öffnen")
        self.open_original.setObjectName("main")
        self.open_original.clicked.connect(lambda:self.files("single"))
        top.addSpacing(8)
        top.addWidget(self.open_original)
        top.addSpacing(8)
        top.addWidget(self.connect_btn)
        top.addSpacing(8)
        extra=QPushButton("Werkzeuge")
        self.menu=QMenu(extra)
        extra.setMenu(self.menu)
        top.addWidget(extra)
        page.addLayout(top)
        strip=QHBoxLayout()
        strip.setContentsMargins(22,2,22,12)
        self.method_label=label("Offline · ECU-Datei","caption",True)
        self.apps_btn=QPushButton("iDrive-Apps")
        self.apps_btn.clicked.connect(self.show_apps)
        strip.addWidget(self.apps_btn)
        strip.addWidget(self.method_label,2)
        self.last_check=label(last(),"muted",True)
        self.last_check.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        strip.addWidget(self.last_check,4)
        strip.addSpacing(12)
        self.updates=QPushButton("Updates prüfen")
        self.updates.clicked.connect(self.open_updates)
        strip.addWidget(self.updates)
        page.addLayout(strip)
        self.manager.update_check.clicked.disconnect()
        self.manager.update_check.clicked.connect(self.open_updates)
        row=QHBoxLayout()
        row.setSpacing(0)
        page.addLayout(row,1)
        rail=QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(236)
        row.addWidget(rail)
        side=QVBoxLayout(rail)
        side.setContentsMargins(20,22,20,18)
        side.setSpacing(7)
        side.addWidget(label("01    /    FAHRZEUG","accent"))
        self.car=Coupe()
        self.car.setFixedHeight(110)
        self.car.setStyleSheet("background:transparent")
        side.addWidget(self.car)
        self.filters={}
        for name,title in [("vehicle_class","Fahrzeugklasse"),("brand","Marke"),("series","Baureihe"),("model","Modell"),("engine","Motor")]:
            side.addWidget(label(title,"caption"))
            cb=QComboBox()
            cb.setAccessibleName(title)
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(7)
            cb.currentIndexChanged.connect(lambda _,k=name:self.cascade(k))
            self.filters[name]=cb
            side.addWidget(cb)
            side.addSpacing(6)
        side.addStretch()
        self.reset=QPushButton("Auswahl zurücksetzen")
        self.reset.setObjectName("flat")
        self.reset.clicked.connect(self.clear)
        side.addWidget(self.reset)
        panel=QVBoxLayout()
        row.addLayout(panel,1)
        panel.setContentsMargins(24,22,24,18)
        panel.setSpacing(12)
        panel.addWidget(label("02    /    GERÄTEAUSWAHL","accent"))
        headings=QHBoxLayout()
        panel.addLayout(headings)
        headings.addWidget(label("Steuergeräte","title"))
        headings.addStretch()
        self.source=QComboBox()
        self.store=user_catalog.location()
        self.personal=[]
        self.store_error=False
        try:self.personal=user_catalog.read(self.store) if self.store.exists() else []
        except (OSError,ValueError):self.store_error=True
        self.source.addItem("KM-Katalog")
        self.source.addItem("Mein Bestand")
        self.source.currentIndexChanged.connect(self.clear)
        headings.addWidget(self.source)
        self.catalog_btn=QPushButton("Katalog +")
        self.catalog_btn.clicked.connect(self.import_catalog)
        headings.addWidget(self.catalog_btn)
        self.importer=QPushButton("Bericht laden")
        self.importer.clicked.connect(self.load)
        headings.addWidget(self.importer)
        line=QHBoxLayout()
        panel.addLayout(line)
        self.search=QLineEdit()
        self.search.setPlaceholderText("Typ, Motor, Marke oder Teilenummer")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        line.addWidget(self.search,1)
        self.year=QComboBox()
        self.year.addItem("Baujahr","")
        self.year.setAccessibleName("Baujahr")
        self.year.currentIndexChanged.connect(self.refresh)
        line.addWidget(self.year)
        self.group=QComboBox()
        self.group.setAccessibleName("Steuergerätegruppe")
        self.group.currentIndexChanged.connect(self.refresh)
        line.addWidget(self.group)
        self.count=label("","muted",True)
        panel.addWidget(self.count)
        self.table=QTableWidget(0,7)
        self.table.setHorizontalHeaderLabels(["Baureihe / Modell","Bereich","Hersteller","ECU / TCU","Motor","Teilenummer","Funktion"])
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(41)
        head=self.table.horizontalHeader()
        head.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        head.setSectionResizeMode(QHeaderView.Stretch)
        head.setMinimumSectionSize(104)
        head.setSectionResizeMode(0,QHeaderView.Fixed)
        head.resizeSection(0,178)
        head.setSectionResizeMode(5,QHeaderView.Fixed)
        head.resizeSection(5,128)
        self.table.setMinimumHeight(168)
        self.table.setMinimumWidth(430)
        self.table.itemSelectionChanged.connect(self.details)
        panel.addWidget(self.table,1)
        self.detail=QFrame()
        self.detail.setObjectName("panel")
        box=QVBoxLayout(self.detail)
        box.setContentsMargins(18,14,18,14)
        box.setSpacing(7)
        self.name=label("","heading",True)
        self.info=label("","",True)
        self.credit=label("","muted",True)
        for w in (self.name,self.info,self.credit):box.addWidget(w)
        buttons=QHBoxLayout()
        box.addLayout(buttons)
        self.actions={}
        for key,title,callback in [("ecu","Datei prüfen",lambda:self.files("selected")),("compare","Vergleichen",lambda:self.files("pair")),
                                   ("backup","Sicherung öffnen",lambda:self.files("backup")),
                                   ("advanced","iDrive & Headunits",self.advanced),("coding","Bericht anzeigen",self.show_report)]:
            b=QPushButton(title)
            b.clicked.connect(callback)
            self.actions[key]=b
            buttons.addWidget(b)
        buttons.addStretch()
        panel.addWidget(self.detail)
        panel.addWidget(label("Keine direkte Geräteverbindung. OBD-II liest separat und ordnet Antworten keinem Tabelleneintrag zu.","muted",True))
        self.imported=[]
        self.raw=None
        self.clear()
        for title,callback in [("OBD-II · Adapter und Messwerte",lambda:self.reader("read")),
                               ("OBD-II · ECU-Name",lambda:self.reader("090A")),
                               ("OBD-II · Fehler lesen",lambda:self.reader("03")),
                               ("Abgasdiagnose · Bericht öffnen",self.diagnostics),
                               ("Lokale ECU-Dateien",self.files),("KM-Sicherung öffnen",lambda:self.files("unbound")),
                               ("Steuergerätebericht laden",self.load),("Import verwerfen",self.forget),
                               ("iDrive, SVT, TAL & Updates",self.advanced)]:
            self.menu.addAction(title,callback)
        tech=QWidget()
        stack=QVBoxLayout(tech)
        stack.setContentsMargins(0,0,0,0)
        stack.setSpacing(0)
        self.back=QPushButton("←   Startseite      /      iDrive & Headunits")
        self.back.setStyleSheet("text-align:left;background:#161920;color:white;border:0;padding:10px 20px;font-weight:bold")
        self.back.clicked.connect(lambda:self.setCurrentIndex(0))
        stack.addWidget(self.back)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(manager)
        manager.setMinimumSize(1000,720)
        stack.addWidget(scroll)
        self.addWidget(tech)

    def open_updates(self):
        dlg=Updates(self)
        if not blocked(self):dlg.start("check")
        else:dlg.status.setText("Zuerst Diagnose beenden und Dateiauswahl leeren.")
        dlg.exec()
        dlg.deleteLater()

    def show_apps(self):
        from .hu_apps import Apps
        d=Apps(self)
        d.exec()
        d.deleteLater()

    def choose(self):
        dialog=Connections(self,self.method)
        proceed=dialog.exec()
        self.method=dialog.choice.currentData()
        self.method_label.setText(METHODS[self.method][0]+"   ·   Auswahl")
        dialog.deleteLater()
        if not proceed:return
        if self.method=="elm":self.reader("connect")
        elif self.method in ("file","external"):self.files("single")

    def advanced(self):
        self.setCurrentIndex(1)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"car"):self.car.setVisible(self.height()>=802)
        if hasattr(self,"table"):
            self.table.setColumnHidden(4,self.width()<1130)
            self.table.setColumnHidden(2,self.width()<1040)
            self.table.setColumnHidden(6,self.width()<920)
            self.table.setMinimumHeight(126 if self.height()<745 else 168)
            self.connection.setText("●   Nicht verbunden" if self.width()>950 else "●   Offline")

    def clear(self,*_):
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.cascade(None)

    def cascade(self,key):
        rows=(REFERENCE,self.personal,self.imported)[self.source.currentIndex()]
        reset=key is None
        for name,cb in self.filters.items():
            if reset:
                cb.blockSignals(True)
                cb.clear()
                cb.addItem("Alle",None)
                for val in sorted({getattr(r,name) for r in rows}):cb.addItem(val,val)
                cb.blockSignals(False)
            if cb.currentData() is not None:rows=[r for r in rows if getattr(r,name)==cb.currentData()]
            if key==name:reset=True
        self.filtered=rows
        from datetime import date
        self.year.blockSignals(True)
        self.year.clear()
        self.year.addItem("Baujahr","")
        years={str(y) for r in rows if r.since for y in range(int(r.since[:4]),int(r.until[:4] or date.today().year)+1)}
        for year in sorted(years,reverse=True):self.year.addItem(year,year)
        self.year.blockSignals(False)
        self.group.blockSignals(True)
        self.group.clear()
        self.group.addItem("Alle Bereiche",None)
        for val in sorted({r.category for r in rows}):self.group.addItem(val,val)
        self.group.blockSignals(False)
        self.refresh()

    def refresh(self,*_):
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setCurrentCell(-1,-1)
        self.rows=[r for r in self.filtered if r.in_year(self.year.currentData()) and r.matches(self.search.text()) and self.group.currentData() in (None,r.category)]
        self.table.setRowCount(len(self.rows))
        for i,r in enumerate(self.rows):
            for j,text in enumerate((r.series+"   "+r.model,r.category,r.supplier,r.kind,r.engine,r.part,r.function)):
                self.table.setItem(i,j,QTableWidgetItem(text))
        self.table.blockSignals(False)
        kind=self.source.currentText()
        self.count.setText(f"{kind}   /   {len(self.rows)} Treffer     ·     Keine Fahrzeugmessung")
        if self.source.currentIndex()==1 and self.store_error:self.count.setText("Eigener Bestand nicht lesbar. Datei prüfen, kein Überschreiben.")
        self.details()

    def details(self):
        selected=self.table.selectionModel().selectedRows()
        r=self.rows[selected[0].row()] if selected else None
        self.chosen=r
        keys=[]
        if r:
            self.name.setText(f"{r.brand} {r.series} {r.model}   /   {r.kind}     ·     {r.part}")
            self.info.setText(f"{r.supplier}  /  {r.engine}  /  {r.variant}  /  {r.period}   ·   "+r.note)
            self.credit.setText("Quelle   ·   "+r.source)
            keys=["coding"] if r.imported else ["advanced"] if r.function=="SVT / TAL" else ["ecu","compare","backup"]
        else:
            self.name.setText("Steuergerät auswählen" if self.rows else "Keine passende Variante")
            self.info.setText("Wähle eine Zeile für Quelle und verfügbare Aktionen." if self.rows else "Filter zurücksetzen oder eigenen KM-Bericht laden.")
            self.credit.setText("Unbekannte Angaben sind mit einem Strich markiert.")
        for k,b in self.actions.items():
            b.setVisible(k in keys)
            b.setObjectName("main" if keys and k==keys[0] else "")
            b.style().unpolish(b)
            b.style().polish(b)

    def reader(self,mode):
        from .diagnosis import Reader
        if self.reading:return
        self.method="elm"
        self.method_label.setText("ELM327 · OBD-II   ·   Auswahl")
        d=Reader(self)
        d.setWindowTitle("OBD-II   /   Unabhängig von der Auswahl")
        if mode=="connect":d.probe.setObjectName("main")
        else:d.read.setObjectName("main")
        if mode in ("090A","03"):d.service.setCurrentIndex(d.service.findData(mode))
        d.setStyleSheet(STYLE)
        self.reading=True
        self.updates.setEnabled(False)
        try:d.exec()
        finally:
            d.reset()
            d.deleteLater()
            self.reading=False
            self.updates.setEnabled(True)

    def files(self,mode=None):
        from .ecu_files import EcuFiles
        d=EcuFiles(self.manager)
        try:
            if mode in ("pair","backup","selected"):
                r=self.chosen
                if r and not r.imported:
                    d.set_context(r)
            if mode in ("backup","unbound"):
                folder=QFileDialog.getExistingDirectory(self,"KM-Sicherung mit report.json")
                if not folder:return
                d.open_backup(Path(folder))
            elif mode in ("single","selected"):
                d.pick("original")
                if not d.paths:return
                d.check()
            elif mode=="pair":
                for role in ("original","comparison"):
                    d.pick(role)
                    if role not in d.paths:return
                d.check()
            d.exec()
        finally:d.deleteLater()

    def import_catalog(self):
        from PySide6.QtWidgets import QMessageBox
        path=QFileDialog.getOpenFileName(self,"Eigene Katalogdatei importieren","","KM-Katalog (*.csv *.json)")[0]
        if not path:return
        try:
            rows=user_catalog.read(Path(path))
            if QMessageBox.question(self,"Mein Bestand",f"{len(rows)} Einträge lokal speichern? Nur eigene oder lizenzierte Daten ohne FIN und Kundendaten importieren.",
                                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            self.personal=user_catalog.append(self.store,rows)
            self.store_error=False
            self.source.setCurrentIndex(1)
            self.clear()
        except (ValueError,OSError) as exc:
            self.count.setText("Katalogimport abgebrochen · "+(str(exc)[:140] if isinstance(exc,ValueError) else "Dateizugriff prüfen."))

    def forget(self):
        self.raw=None
        self.imported=[]
        self.source.setCurrentIndex(0)
        if self.source.count()>2:self.source.removeItem(2)
        self.clear()

    def load(self):
        from .ecu_files import local
        path=QFileDialog.getOpenFileName(self,"KM-Inventur öffnen","","JSON (*.json)")[0]
        if not path:return
        self.forget()
        try:
            f=local(Path(path))
            if not f.is_file():raise ValueError()
            with f.open("rb") as stream:raw=stream.read(1048577)
            rows=from_report(raw)
        except (ValueError,OSError,TypeError,KeyError,RecursionError,AttributeError):
            self.count.setText("Import fehlgeschlagen. KM-Inventur km.inventory/1 bis 1 MiB wählen.")
            return
        self.raw=raw
        self.imported=rows
        self.source.addItem("Eigener Bericht")
        self.source.setCurrentIndex(2)

    def show_report(self):
        if not self.raw or not self.chosen or not self.chosen.imported:return
        from .diagnosis import inventory
        from PySide6.QtWidgets import QDialog,QPlainTextEdit
        dialog=QDialog(self)
        dialog.setStyleSheet(STYLE)
        dialog.setWindowTitle("Codierung   /   Lokaler Bericht")
        dialog.resize(760,440)
        box=QVBoxLayout(dialog)
        box.addWidget(label("Steuergerätebericht","heading"))
        box.addWidget(label("Lokale Vorschau · keine Verbindung","muted"))
        view=QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText("\n".join(inventory(self.raw)))
        box.addWidget(view)
        dialog.exec()
        dialog.deleteLater()

    def diagnostics(self):
        from .case_file import diagnostics
        from PySide6.QtWidgets import QPlainTextEdit,QDialog
        path=QFileDialog.getOpenFileName(self,"Lokaler Diagnosebericht","","KM JSON (*.json)")[0]
        if not path:return
        d=QDialog(self)
        d.setStyleSheet(STYLE)
        d.setWindowTitle("Abgasdiagnose   /   Lokaler Bericht")
        d.resize(760,440)
        box=QVBoxLayout(d)
        box.addWidget(label("Diagnosebericht   /   Keine Livewerte","heading"))
        view=QPlainTextEdit()
        view.setReadOnly(True)
        box.addWidget(view)
        try:
            doc=diagnostics(path)
            lines=["Quelle   ·   "+doc["source"],"Messzeit laut Bericht   ·   "+doc["measured_at"],""]
            for key,name in [("dpf_pressure","DPF-Differenzdruck"),("exhaust_temperature","Abgastemperatur"),
                             ("regeneration","Regeneration"),("dpf_faults","DPF"),("egr_faults","AGR"),("scr_faults","SCR")]:
                item=doc["readings"].get(key)
                value="nicht im Bericht"
                if item:
                    if item["unit"]=="codes":value=", ".join(item["value"]) or "leere Codeliste"
                    elif item["unit"]=="status":value=item["value"]
                    else:value=f'{item["value"]} {item["unit"]}'
                lines.append(name+"   ·   "+value)
            view.setPlainText("\n".join(lines+["","SHA-256   ·   "+doc["report_sha256"]]))
        except (OSError,ValueError,RecursionError,TypeError):
            view.setPlainText("Ungültiger Bericht. km.diagnostics/1 bis 64 KiB mit passenden Einheiten wählen.")
        d.exec()
        d.deleteLater()
