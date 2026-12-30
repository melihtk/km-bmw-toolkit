"""Local read-only measurement history, comparison and controlled snapshots."""
import json
import sqlite3
from PySide6.QtWidgets import (QCheckBox,QComboBox,QDialog,QFileDialog,QHBoxLayout,QVBoxLayout,
    QPushButton,QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView)
from . import archive,records
from .reports import redacted
from .brand import label

ERRORS=(ValueError,TypeError,KeyError,AttributeError,IndexError,RecursionError,OverflowError,OSError,sqlite3.Error)


def button(layout,title,handler,primary=False):
    item=QPushButton(title)
    if primary:item.setObjectName("main")
    item.setAutoDefault(False)
    item.clicked.connect(handler)
    layout.addWidget(item)
    return item


class Snapshots(QDialog):
    def __init__(self,parent,base):
        super().__init__(parent)
        from .home import CSS
        self.setStyleSheet(CSS)
        self.setWindowTitle("KM · Sicherung und Wiederherstellung")
        self.base=base
        self.resize(690,440)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(25,22,25,22)
        layout.addWidget(label("LOKAL    /    PROFILDATEN","accent"))
        layout.addWidget(label("Daten sichern","title"))
        layout.addWidget(label("Der eigene Katalog, die ECU-Referenzdatenbank und die Fahrzeugakten bleiben auf diesem PC. Extern gespeicherte Dateien und Berichte separat sichern. Sicherungen liegen im selben Benutzerprofil.","muted",True))
        self.location=label(str(base/archive.BUCKET),"muted",True)
        layout.addWidget(self.location)
        self.create=button(layout,"Sicherung erstellen",self.backup,True)
        self.list=QComboBox()
        layout.addWidget(self.list)
        self.confirm=QCheckBox("Ausgewählte Inhalte zurückspielen und heutigen Stand vorher sichern")
        layout.addWidget(self.confirm)
        self.recover=button(layout,"Wiederherstellen",self.restore)
        self.message=label("Alle anderen KM-Fenster schließen. Sicherungszeit in UTC.","muted",True)
        layout.addWidget(self.message)
        self.confirm.toggled.connect(self.recover.setEnabled)
        self.list.currentIndexChanged.connect(self.select)
        self.refresh()

    def select(self,*_):
        self.confirm.setChecked(False)
        self.confirm.setEnabled(self.list.count()>0)
        self.recover.setEnabled(False)

    def refresh(self):
        self.list.clear()
        try:self.list.addItems(archive.available(self.base))
        except ERRORS:self.message.setText("Sicherungen nicht lesbar. Lokalen Ordner prüfen.")
        self.select()

    def backup(self):
        try:
            tag=archive.backup(self.base)
            self.refresh()
            self.message.setText("Sicherung geprüft   ·   "+tag if tag else "Noch keine unterstützten Profildaten vorhanden.")
        except ERRORS:self.message.setText("Sicherung abgebrochen. Dateizugriff, Datenformat und weitere KM-Fenster prüfen.")

    def restore(self):
        if not self.confirm.isChecked() or self.list.currentIndex()<0:return
        try:
            tag=archive.restore(self.base,self.list.currentText())
            self.refresh()
            self.message.setText("Wiederherstellung geprüft. "+("Vorheriger Stand   ·   "+tag if tag else "Vorher waren keine Daten vorhanden."))
        except ERRORS:
            self.message.setText("Wiederherstellung gestoppt. Sicherungsinhalt, Dateizugriff und Datenbestand prüfen.")
            self.refresh()


class CaseBook(QDialog):
    def __init__(self,parent,base=None):
        super().__init__(parent)
        self.setWindowTitle("KM · Fahrzeugakte")
        self.workshop=parent
        self.base=base if base is not None else archive.root()
        self.car=parent.car
        self.chosen=None
        self.comparison=None
        self.resize(980,670)
        self.data={}
        box=QVBoxLayout(self)
        box.setContentsMargins(22,18,22,18)
        box.addWidget(label("WERKSTATT    /    NUR AUF DIESEM PC","accent"))
        box.addWidget(label("Fahrzeugakte","title"))
        self.info=label((self.car or "Ohne Katalogbindung")+"   ·   Auswahl ungeprüft. Nur Messungen desselben Fahrzeugs zusammenführen.","muted",True)
        box.addWidget(self.info)
        row=QHBoxLayout()
        box.addLayout(row)
        self.cases=QComboBox()
        row.addWidget(self.cases,1)
        self.number=QLineEdit()
        self.number.setPlaceholderText("Akten-Nr. · 3–10 Ziffern")
        self.number.setMaxLength(10)
        row.addWidget(self.number)
        self.source=QComboBox()
        self.source.addItems([records.SOURCES[1]] if parent.direct else [records.SOURCES[0],*records.SOURCES[2:]])
        row.addWidget(self.source)
        self.add=button(row,"Messung speichern",self.store,True)
        self.add.setEnabled(bool(parent.current and parent.json.isEnabled() and not parent.current["curves"]))
        box.addWidget(label("Keine FIN oder Kundennamen. Referenztester nur bei dokumentierter Herkunft wählen. Direktmessungen werden nach ausdrücklichem Speichern übernommen.","muted",True))
        selection=QHBoxLayout()
        box.addLayout(selection)
        self.a=QComboBox()
        self.b=QComboBox()
        for title,combo in (("A",self.a),("B",self.b)):
            selection.addWidget(label(title,"accent"))
            selection.addWidget(combo,1)
        self.grid=QTableWidget(0,4)
        self.grid.setHorizontalHeaderLabels(["Kanal / Fehler","A","B","B − A"])
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.grid.verticalHeader().hide()
        self.grid.setAlternatingRowColors(True)
        self.grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        box.addWidget(self.grid,2)
        self.status=label("","muted",True)
        box.addWidget(self.status)
        actions=QHBoxLayout()
        box.addLayout(actions)
        self.open=button(actions,"A in Werkstatt öffnen",self.use)
        self.pair=button(actions,"Vergleich anzeigen",self.chart)
        actions.addStretch()
        self.pdf=button(actions,"Vergleich als PDF",lambda:self.save("pdf"))
        self.json=button(actions,"JSON",lambda:self.save("json"))
        self.cases.currentIndexChanged.connect(self.switch)
        self.a.currentIndexChanged.connect(self.compare)
        self.b.currentIndexChanged.connect(self.compare)
        self.refresh()

    def refresh(self,number=""):
        self.data={}
        try:self.data=records.read(self.base)["cases"]
        except ERRORS:
            self.status.setText("Lokale Akten sind nicht lesbar. Sicherung prüfen.")
            self.add.setEnabled(False)
            for x in (self.open,self.pair,self.json,self.pdf):x.setEnabled(False)
            return
        self.cases.blockSignals(True)
        self.cases.clear()
        self.cases.addItem("Neue Akte","")
        for code,item in sorted(self.data.items()):
            if item["car"]==self.car:self.cases.addItem("Akte "+code+"   ·   "+str(len(item["measurements"]))+" Einträge",code)
        self.cases.setCurrentIndex(max(0,self.cases.findData(number)))
        self.cases.blockSignals(False)
        self.switch()

    def switch(self,*_):
        key=self.cases.currentData() or ""
        self.number.setText(key)
        self.number.setReadOnly(bool(key))
        self.rows=self.data.get(key,{}).get("measurements",[])
        for cb in (self.a,self.b):
            cb.blockSignals(True)
            cb.clear()
            for i,rec in enumerate(self.rows):
                at=rec["report"]["at"] or ("gespeichert "+rec["saved"])
                cb.addItem(f'{i+1}   ·   {rec["source"]}   ·   {at}')
            cb.setCurrentIndex(max(0,len(self.rows)-(2 if cb is self.a else 1)))
            cb.blockSignals(False)
        self.compare()

    def store(self):
        number=self.number.text().strip()
        if not self.add.isEnabled():return
        if not self.cases.currentData() and number in self.data:
            self.status.setText("Nummer bereits vergeben. Passende Akte und Modellauswahl prüfen.")
            return
        try:
            docs=self.workshop.series or [self.workshop.current]
            records.append(self.base,number,self.car,docs,self.source.currentText())
            self.refresh(number)
            self.status.setText(f"{len(docs)} Einträge lokal gespeichert. Auswahl und Herkunft sind keine Fahrzeugfreigabe.")
        except ERRORS:
            self.status.setText("Nicht gespeichert. Nummer, gleiche Modellauswahl, mögliche Duplikate und Dateizugriff prüfen.")

    def compare(self,*_):
        self.chosen=self.comparison=None
        self.grid.setRowCount(0)
        ia,ib=self.a.currentIndex(),self.b.currentIndex()
        self.open.setEnabled(ia>=0)
        for x in (self.pair,self.pdf,self.json):x.setEnabled(False)
        if ia<0 or ib<0 or ia==ib:
            self.status.setText("Zwei unterschiedliche Einträge für den Vergleich auswählen. Die Zuordnung zum Fahrzeug bestätigst du selbst.")
            return
        a,b=self.rows[ia],self.rows[ib]
        first,second=a["report"],b["report"]
        rows=records.differences(first,second)
        self.grid.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,text in enumerate(row):self.grid.setItem(i,j,QTableWidgetItem(text))
        self.grid.resizeRowsToContents()
        shared=records.channels(first).keys() & records.channels(second).keys()
        if shared and first["at"] and second["at"]:
            from datetime import datetime
            self.pair.setEnabled(datetime.fromisoformat(first["at"])!=datetime.fromisoformat(second["at"]))
        if rows:
            self.comparison=dict(schema="km.comparison/1",vehicle_verified=False,a=a,b=b,comparison=rows)
            for x in (self.pdf,self.json):x.setEnabled(True)
        self.status.setText("Nur gleiche Messkanäle und Einheiten werden verrechnet. Quellen sind Angaben des Anwenders. Unterschiede sind keine Reparaturdiagnose.")

    def use(self):
        i=self.a.currentIndex()
        if i>=0:
            self.chosen=[self.rows[i]["report"]]
            self.accept()

    def chart(self):
        if self.pair.isEnabled():
            self.chosen=[self.rows[c.currentIndex()]["report"] for c in (self.a,self.b)]
            self.accept()

    def save(self,kind):
        if not self.comparison:return
        name=QFileDialog.getSaveFileName(self,"Neuer Vergleich","KM-Vergleich."+kind,kind.upper()+" (*."+kind+")")[0]
        if not name:return
        try:
            from .workshop import compare_pdf
            raw=(compare_pdf(self.comparison) if kind=="pdf" else
                 json.dumps(self.comparison,ensure_ascii=False,allow_nan=False,indent=2).encode())
            with open(name,"xb") as stream:stream.write(raw)
            self.status.setText("Vergleich ohne Aktennummer oder Fahrzeugidentifikation gespeichert.")
        except ERRORS:self.status.setText("Neuen Dateinamen wählen und Schreibrechte prüfen.")
