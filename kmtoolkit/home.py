"""Selection is local. OBD replies never become catalog evidence."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget,QFrame,QPushButton,QHBoxLayout,QVBoxLayout,QSizePolicy,QGridLayout,
    QScrollArea,QStackedWidget,QApplication,QTableWidget,QTableWidgetItem,QHeaderView,
    QAbstractItemView,QLineEdit,QComboBox,QFileDialog,QMenu)
from .brand import STYLE,icon,label,mark
from .cockpit import Coupe
from .releases import VERSION
from .connections import Connections,METHODS
from .update_ui import Updates,last,blocked
from .catalog import REFERENCE,from_report
from . import user_catalog, vehicles

PAGE = 100
MODELS = 2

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
QPushButton {padding:8px 10px}
QWidget#mainbar QPushButton {padding:8px 8px;font-size:13px}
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
        self.setWindowTitle("KM Fahrzeug-Toolkit   /   "+VERSION)
        self.setWindowIcon(icon())
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1240,screen.width()-24),min(810,screen.height()-54))
        area=QScrollArea()
        area.setFrameShape(QFrame.NoFrame)
        area.setStyleSheet(CSS)
        area.setWidgetResizable(True)
        shell=QWidget()
        shell.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.setMinimumWidth(740)
        shell.setStyleSheet(CSS)
        self.addWidget(shell)
        fixed=QVBoxLayout(shell)
        fixed.setContentsMargins(0,0,0,0)
        fixed.setSpacing(0)
        fixed.addWidget(area,1)
        body=QWidget()
        area.setWidget(body)
        page=QVBoxLayout(body)
        page.setContentsMargins(0,0,0,0)
        page.setSpacing(0)
        from .link_ui import Status
        header=QWidget()
        header.setObjectName("mainbar")
        # Let the top bar shrink before calculating its compact layout.
        header.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        fixed.insertWidget(0,header)
        toolbar=QVBoxLayout(header)
        toolbar.setContentsMargins(18,10,18,8)
        toolbar.setSpacing(8)
        top=QHBoxLayout()
        logo=label("")
        logo.setPixmap(mark(34))
        top.addWidget(logo)
        self.brand_label=label("KM Fahrzeug-Toolkit","heading")
        top.addWidget(self.brand_label)
        top.addWidget(label(VERSION,"caption"))
        self.method="file"
        self.reading=False
        self.method_label=label("Keine Adapterwahl","caption",True)
        top.addWidget(self.method_label,1)
        self.last_check=label(last(),"muted",True)
        self.last_check.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        top.addWidget(self.last_check,1)
        self.updates=QPushButton("Updates prüfen")
        self.updates.clicked.connect(self.open_updates)
        top.addWidget(self.updates)
        extra=QPushButton("Werkzeuge")
        self.menu=QMenu(extra)
        extra.setMenu(self.menu)
        top.addWidget(extra)
        toolbar.addLayout(top)
        self.link=Status(self)
        self.connection=self.link.head
        toolbar.addWidget(self.link)
        self.strip=QGridLayout()
        self.strip.setSpacing(7)
        self.shortcuts=[]
        self.connect_btn=QPushButton("Verbindung wählen")
        self.connect_btn.setObjectName("main")
        self.connect_btn.clicked.connect(self.choose)
        self.f22=QPushButton("F22 · I-Stufe && WLAN")
        self.f22.clicked.connect(lambda:self.enet(False))
        self.scan=QPushButton("BMW · Steuergeräte && Fehler")
        self.scan.clicked.connect(lambda:self.enet(True))
        self.obd=QPushButton("OBD-II lesen")
        self.obd.clicked.connect(lambda:self.reader("connect"))
        self.workshop=QPushButton("Werkstatt")
        self.workshop.clicked.connect(self.open_workshop)
        self.open_original=QPushButton("ECU-Datei")
        self.open_original.clicked.connect(lambda:self.files("single"))
        self.apps_btn=QPushButton("iDrive-Apps")
        self.apps_btn.clicked.connect(self.show_apps)
        for button,tip in [
            (self.connect_btn,"Alle Adapter und Berichtformate anzeigen"),
            (self.f22,"ENET direkt am F22 · aktuelle I-Stufe prüfen, WLAN nur bei NBT Evo"),
            (self.scan,"BMW F-Reihe über ENET · Gateway-Liste und Fehlerspeicher einmal lesen"),
            (self.obd,"Serieller ELM327 oder vLinker · erst Adapter prüfen, dann Messwerte oder Fehler lesen"),
            (self.workshop,"Berichte laden, Messwerte vergleichen, Fahrzeugakte und PDF öffnen"),
            (self.open_original,"Eigene Originaldatei lokal prüfen und vergleichen"),
            (self.apps_btn,"Kompatibilität von Headunits prüfen · keine CarPlay-Aktivierung")]:
            button.setToolTip(tip)
            button.setAccessibleDescription(tip)
            self.shortcuts.append(button)
        toolbar.addLayout(self.strip)
        self.grid_width=None
        self.arrange_actions()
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
        side.setContentsMargins(18,12,16,12)
        side.setSpacing(5)
        side.addWidget(label("FAHRZEUG FILTERN","accent"))
        self.car=Coupe()
        self.car.setFixedHeight(110)
        self.car.setStyleSheet("background:transparent")
        side.addWidget(self.car)
        self.filter_box=QVBoxLayout()
        side.addLayout(self.filter_box)
        self.filters={}
        self.captions={}
        self.session_vehicle=None
        self.scope=None
        for name,title in [("vehicle_class","Fahrzeugklasse"),("brand","Marke"),("series","Baureihe"),("model","Modell"),("engine","Motor")]:
            self.captions[name]=label(title,"caption")
            self.filter_box.addWidget(self.captions[name])
            cb=QComboBox()
            cb.setAccessibleName(title)
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(7)
            cb.currentIndexChanged.connect(lambda _,k=name:self.cascade(k))
            self.filters[name]=cb
            self.filter_box.addWidget(cb)
        self.add_vehicle=QPushButton("Fahrzeug eingeben")
        self.add_vehicle.clicked.connect(self.enter_vehicle)
        side.addWidget(self.add_vehicle)
        self.obd_log=QPushButton("OBD-Daten auswerten")
        self.obd_log.clicked.connect(self.open_log)
        side.addWidget(self.obd_log)
        side.addStretch()
        self.reset=QPushButton("Auswahl zurücksetzen")
        self.reset.setObjectName("flat")
        self.reset.clicked.connect(self.clear)
        side.addWidget(self.reset)
        panel=QVBoxLayout()
        row.addLayout(panel,1)
        panel.setContentsMargins(20,12,18,12)
        panel.setSpacing(8)
        panel.addWidget(label("MODELLKATALOG    /    MANUELLE AUSWAHL","accent"))
        headings=QHBoxLayout()
        panel.addLayout(headings)
        self.heading=label("Modelle","title")
        headings.addWidget(self.heading)
        headings.addStretch()
        self.source=QComboBox()
        self.store=user_catalog.location()
        self.personal=[]
        self.store_error=False
        try:self.personal=user_catalog.read(self.store) if self.store.exists() else []
        except (OSError,ValueError):self.store_error=True
        self.source.addItem("ECU-Katalog")
        self.source.addItem("Mein Bestand")
        self.source.addItem("Modellverzeichnis")
        self.source.setCurrentIndex(MODELS)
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
        self.search.setMaxLength(100)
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
        pages=QHBoxLayout()
        pages.addWidget(self.count,1)
        self.prev=QPushButton("‹ Zurück")
        self.next=QPushButton("Weiter ›")
        self.prev.clicked.connect(lambda:self.page_at(self.offset-PAGE))
        self.next.clicked.connect(lambda:self.page_at(self.offset+PAGE))
        pages.addWidget(self.prev)
        pages.addWidget(self.next)
        panel.addLayout(pages)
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
        for key,title,callback in [("family","ECU-Hinweise",self.family),
                                   ("ecu","Datei prüfen",lambda:self.files("selected")),("compare","Vergleichen",lambda:self.files("pair")),
                                   ("backup","Sicherung öffnen",lambda:self.files("backup")),
                                   ("advanced","iDrive & Headunits",self.advanced),("coding","Bericht anzeigen",self.show_report)]:
            b=QPushButton(title)
            b.clicked.connect(callback)
            self.actions[key]=b
            buttons.addWidget(b)
        buttons.addStretch()
        panel.addWidget(self.detail)
        panel.addWidget(label("Die Fahrzeugauswahl startet keine Verbindung. OBD-II liest unabhängig vom Katalog.","muted",True))
        self.imported=[]
        self.raw=None
        self.clear()
        for title,callback in [("OBD-II · Adapter und Messwerte",lambda:self.reader("read")),
                               ("OBD-II · ECU-Name",lambda:self.reader("090A")),
                               ("OBD-II · Fehler lesen",lambda:self.reader("03")),
                               ("Abgasdiagnose · Bericht öffnen",self.diagnostics),
                               ("Lokale ECU-Dateien",self.files),("KM-Sicherung öffnen",lambda:self.files("unbound")),
                               ("Steuergerätebericht laden",self.load),("Import verwerfen",self.forget),
                               ("Eigene Fahrzeugangabe löschen",self.drop_vehicle),
                               ("Lokale Daten sichern und wiederherstellen",self.snapshots),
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

    def on_link(self,phase,channel,detail,card,body):
        self.link.update_status(phase,channel,detail,card,body)
        self.method="elm" if channel=="OBD-II" else "enet"
        self.method_label.setText("Zuletzt gewählt · "+("OBD-II" if self.method=="elm" else "BMW ENET"))

    def enet(self,scan):
        if self.reading:return
        from .f22_ui import F22
        from .ecu_scan_ui import EcuScan
        d=(EcuScan if scan else F22)(self)
        self.reading=True
        self.updates.setEnabled(False)
        try:d.exec()
        finally:
            d.deleteLater()
            self.reading=False
            self.updates.setEnabled(True)

    def open_workshop(self):
        from .workshop import launch
        if self.reading:
            self.method_label.setText("Zuerst die OBD-Abfrage abschließen.")
            return
        self.reading=True
        self.updates.setEnabled(False)
        try:launch(self,self.chosen,self.method)
        finally:
            self.reading=False
            self.updates.setEnabled(True)
            self.method_label.setText(METHODS[self.method][0]+" · Auswahl")

    def snapshots(self):
        if self.reading or blocked(self):
            self.method_label.setText("Zuerst Diagnose und Dateiprüfung beenden.")
            return
        from .casebook import Snapshots
        dlg=Snapshots(self,self.store.parent)
        dlg.exec()
        dlg.deleteLater()
        try:
            self.personal=user_catalog.read(self.store) if self.store.exists() else []
            self.store_error=False
        except (ValueError,OSError):
            self.personal=[]
            self.store_error=True
        self.clear()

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
        key=dialog.choice.currentData()
        dialog.deleteLater()
        if not proceed:return
        self.method=key
        self.method_label.setText(METHODS[key][0]+"   ·   Auswahl")
        if self.method=="elm":self.reader("connect")
        elif self.method in ("file","external"):self.files("single")
        elif self.method in ("carly","opcom","vag","ble"):self.open_workshop()

    def advanced(self):
        self.setCurrentIndex(1)

    def arrange_actions(self):
        # Wrap controls before long Windows font metrics can force a wide window.
        columns=4 if self.width()<1140 else 7
        if columns==self.grid_width:return
        self.grid_width=columns
        for button in self.shortcuts:
            self.strip.removeWidget(button)
        for i,button in enumerate(self.shortcuts):
            r,c=divmod(i,columns)
            self.strip.addWidget(button,r,c,1,2 if columns==4 and i==6 else 1)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"car"):self.car.setVisible(self.height()>=910)
        if hasattr(self,"table"):
            self.columns()
            self.table.setMinimumHeight(126 if self.height()<745 else 168)
            compact=self.width()<1140
            self.arrange_actions()
            self.link.compact=self.width()<=950
            self.link.render()
            self.last_check.setVisible(not compact)
            self.brand_label.setText("KM Toolkit" if compact else "KM Fahrzeug-Toolkit")
            self.connect_btn.setText("Adapter" if compact else "Verbindung wählen")
            self.f22.setText("F22 · ENET" if compact else "F22 · I-Stufe && WLAN")
            self.scan.setText("BMW · Fehler" if compact else "BMW · Steuergeräte && Fehler")
            self.obd.setText("OBD-II" if compact else "OBD-II lesen")
            self.apps_btn.setText("iDrive" if compact else "iDrive-Apps")

    def columns(self):
        models=self.source.currentIndex()==MODELS
        for col,limit in ((2,1040),(4,1130),(5,0),(6,920)):
            self.table.setColumnHidden(col, col>=4 if models else self.width()<limit)
        head=self.table.horizontalHeader()
        head.setSectionResizeMode(0,QHeaderView.Stretch if models else QHeaderView.Fixed)
        if not models:head.resizeSection(0,178)

    def clear(self,*_):
        self.scope=None
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        models=self.source.currentIndex()==MODELS
        self.heading.setText("Fahrzeuge" if models else "Steuergeräte")
        self.search.setPlaceholderText("Marke, Modell oder Generation" if models else "Typ, Motor, Marke oder Teilenummer")
        self.group.setAccessibleName("ECU-Verweise" if models else "Steuergerätegruppe")
        for key in ("vehicle_class","engine"):
            self.captions[key].setVisible(not models)
            self.filters[key].setVisible(not models)
        self.order=("brand","model","series") if models else tuple(self.filters)
        for key in self.order:
            self.filter_box.addWidget(self.captions[key])
            self.filter_box.addWidget(self.filters[key])
        self.captions["series"].setText("Generation" if models else "Baureihe")
        self.table.setHorizontalHeaderLabels(
            ["Marke","Modell","Generation","Baujahre","","",""] if models else
            ["Baureihe / Modell","Bereich","Hersteller","ECU / TCU","Motor","Teilenummer","Funktion"])
        self.columns()
        self.cascade(None)

    def cascade(self,key):
        models=self.source.currentIndex()==MODELS
        rows=(REFERENCE,self.personal,vehicles.MODELS,self.imported)[self.source.currentIndex()]
        if self.scope is not None:rows=self.scope
        if models and self.session_vehicle:rows=(self.session_vehicle,)+rows
        reset=key is None
        for name in self.order:
            cb=self.filters[name]
            if reset:
                cb.blockSignals(True)
                cb.clear()
                cb.addItem("Alle",None)
                # Until a make is selected, free search is faster than 2,000 options.
                active=not models or name=="brand" or self.filters["brand"].currentData() is not None
                cb.setEnabled(active)
                if active:
                    for val in sorted({getattr(r,name) for r in rows}):
                        if val:cb.addItem(val,val)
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
        if models:
            self.group.addItem("Alle Modelle",None)
            self.group.addItem("Mit ECU-Hinweis",True)
        else:
            self.group.addItem("Alle Bereiche",None)
            for val in sorted({r.category for r in rows}):self.group.addItem(val,val)
        self.group.blockSignals(False)
        self.refresh()

    def refresh(self,*_):
        year,group=self.year.currentData(),self.group.currentData()
        if self.source.currentIndex()==MODELS:
            tokens=vehicles.tokens(self.search.text())
            self.results=[r for r in self.filtered if r.in_year(year) and all(t in r.search for t in tokens)
                          and (not group or vehicles.candidates(r,year))]
        else:
            self.results=[r for r in self.filtered if r.in_year(year) and r.matches(self.search.text())
                          and group in (None,r.category)]
        self.page_at(0)

    def page_at(self,start):
        total=len(self.results)
        self.offset=max(0,min(start,max(0,total-1)//PAGE*PAGE))
        self.rows=self.results[self.offset:self.offset+PAGE]
        self.prev.setVisible(total>PAGE)
        self.next.setVisible(total>PAGE)
        self.prev.setEnabled(self.offset>0)
        self.next.setEnabled(self.offset+PAGE<total)
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setCurrentCell(-1,-1)
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.rows))
        for i,r in enumerate(self.rows):
            if isinstance(r,vehicles.Vehicle):
                values=(r.brand,r.model,r.series or "—",r.period)
            else:
                values=(r.series+"   "+r.model,r.category,r.supplier,r.kind,r.engine,r.part,r.function)
            for j,text in enumerate(values):
                self.table.setItem(i,j,QTableWidgetItem(text))
        self.table.scrollToTop()
        self.table.blockSignals(False)
        hint="Baureihenhinweise · Zurücksetzen für alle Geräte" if self.scope is not None else "Keine Fahrzeugmessung"
        if self.source.currentIndex()==MODELS:
            brands=len({r.brand for r in self.results})
            hint=f"{brands} {'Marke' if brands==1 else 'Marken'}  ·  Katalog"
            if self.session_vehicle in self.results:hint+=" + Eingabe"
        if total>PAGE:hint+=f"  ·  {self.offset+1}–{self.offset+len(self.rows)}"
        self.count.setText(f"{total} Treffer   /   {hint}")
        if self.source.currentIndex()==1 and self.store_error:self.count.setText("Eigener Bestand nicht lesbar. Datei prüfen, kein Überschreiben.")
        self.details()

    def family(self):
        if not isinstance(self.chosen,vehicles.Vehicle):return
        found=vehicles.candidates(self.chosen,self.year.currentData())
        if not found:return
        self.source.setCurrentIndex(0)
        self.scope=found
        self.cascade(None)

    def drop_vehicle(self):
        self.session_vehicle=None
        self.clear()

    def enter_vehicle(self):
        from PySide6.QtWidgets import QDialog,QFormLayout
        d=QDialog(self)
        d.setWindowTitle("Eigene Fahrzeugangabe")
        d.setStyleSheet(CSS)
        box=QVBoxLayout(d)
        box.addWidget(label("Fahrzeug eingeben","heading"))
        box.addWidget(label("Nur für diese Sitzung und gewählte Dateiberichte.\nKeine FIN, Kennzeichen oder Kundendaten.","muted"))
        form=QFormLayout()
        box.addLayout(form)
        edits=[]
        for title in ("Marke *","Modell *","Baureihe","Baujahr","Motor"):
            edit=QLineEdit()
            edit.setMaxLength(48)
            edit.setAccessibleName(title)
            form.addRow(title,edit)
            edits.append(edit)
        error=label("","accent",True)
        box.addWidget(error)
        save=QPushButton("Fahrzeug auswählen")
        save.setObjectName("main")
        def submit():
            try:self.session_vehicle=vehicles.manual(*(e.text() for e in edits))
            except ValueError as exc:
                error.setText(str(exc))
                return
            d.accept()
        save.clicked.connect(submit)
        box.addWidget(save)
        if d.exec():
            self.source.setCurrentIndex(MODELS)
            self.clear()
            self.table.selectRow(0)
        d.deleteLater()

    def open_log(self):
        from .obd_log import show
        show(self)

    def details(self):
        selected=self.table.selectionModel().selectedRows()
        r=self.rows[selected[0].row()] if selected else None
        self.chosen=r
        keys=[]
        if isinstance(r,vehicles.Vehicle):
            self.name.setText("  ·  ".join(v for v in (r.brand+" "+r.model,r.series,r.period,r.engine) if v))
            found=vehicles.candidates(r,self.year.currentData())
            self.info.setText(f"{len(found)} {'Eintrag' if len(found)==1 else 'Einträge'} zur Baureihe · Motor und Teilenummer separat prüfen." if found
                              else "Keine belegte ECU-Zuordnung. Eigene Dateien lassen sich unabhängig prüfen.")
            self.credit.setText("Quelle   ·   "+r.source+"   /   Fahrzeug ungeprüft")
            keys=(["family"] if found else [])+["ecu","compare","backup"]
        elif self.source.currentIndex()==MODELS:
            self.name.setText(f"{vehicles.MAKES} Marken   /   {vehicles.NAMES:,} Modelle".replace(",",".") if self.rows else "Kein passender Eintrag")
            self.info.setText("Marke wählen oder direkt suchen. Für eine Teilenummer oben zum ECU-Katalog wechseln." if self.rows else
                              "Filter zurücksetzen oder dein Fahrzeug selbst eingeben.")
            self.credit.setText("Offenes Endjahr bedeutet, dass das Produktionsende unbekannt ist.")
        elif r:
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
                if isinstance(r,vehicles.Vehicle):
                    d.set_vehicle(r)
                elif r and not r.imported:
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
        if self.source.count()>3:self.source.removeItem(3)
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
        self.source.setCurrentIndex(3)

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
