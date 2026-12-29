from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QLineEdit,
    QTableWidget,QTableWidgetItem,QHeaderView,QPushButton,QFileDialog,QPlainTextEdit,QAbstractItemView)
from .brand import label,STYLE
from .hu_package import HEADS,MODULES,SIGNALS,evidence,review,measurements

class Apps(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setStyleSheet(STYLE+"QTableWidget {alternate-background-color:#202531; background-color:#151921; color:#f1f4fa; gridline-color:#333947;}")
        self.setWindowTitle("KM BMW Toolkit · iDrive")
        self.resize(1010,735)
        v=QVBoxLayout(self)
        v.setContentsMargins(24,18,24,18)
        v.setSpacing(10)
        v.addWidget(label("iDRIVE   /   LOKALE PRÜFUNG                                      KEIN FAHRZEUGZUGRIFF","accent"))
        v.addWidget(label("Headunit & native Apps","title"))
        row=QHBoxLayout()
        v.addLayout(row)
        self.hu=QComboBox()
        for k,name in HEADS.items():self.hu.addItem(name,k)
        self.fw=QLineEdit()
        self.fw.setPlaceholderText("Firmware manuell eingeben")
        self.fw.setMaxLength(64)
        self.module=QComboBox()
        for k,name in MODULES.items():self.module.addItem(name,k)
        for w in (self.hu,self.fw,self.module):row.addWidget(w,1)
        self.hint=label("","muted",True)
        v.addWidget(self.hint)
        v.addWidget(label("Für die Prüfung reicht eine lokale Datei. Kein freigegebener Installationsadapter. ENET-FIN und ELM327 liefern keinen Installationsnachweis.","muted",True))
        self.table=QTableWidget(0,3)
        self.table.setHorizontalHeaderLabels(["Funktion / Signal","Einheit","Befund"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(27)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v.addWidget(self.table,1)
        self.origin=label("","muted",True)
        v.addWidget(self.origin)
        row=QHBoxLayout()
        v.addLayout(row)
        self.read=QPushButton("Messbericht laden")
        self.read.clicked.connect(self.load)
        row.addWidget(self.read)
        self.back=QPushButton("Backup auswählen")
        self.back.clicked.connect(self.backup)
        row.addWidget(self.back)
        self.check=QPushButton("KM-Paket prüfen")
        self.check.setObjectName("main")
        self.check.clicked.connect(self.inspect)
        row.addWidget(self.check)
        row.addStretch()
        close=QPushButton("Schließen")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        self.output=QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(122)
        v.addWidget(self.output)
        self.hu.currentIndexChanged.connect(self.reset)
        self.fw.textChanged.connect(self.reset)
        self.module.currentIndexChanged.connect(self.refresh)
        self.reset()

    def reset(self):
        self.data={}
        self.source=""
        self.refresh()

    def refresh(self):
        self.backfile=None
        self.back.setText("Backup auswählen")
        key=self.module.currentData()
        self.hint.setText(evidence(self.hu.currentData(),self.fw.text().strip(),key))
        self.check.setEnabled(bool(self.hu.currentData() and self.fw.text().strip()))
        self.read.setVisible(key!="carplay")
        rows=[(name,unit,self.data.get(k,"Nicht verfügbar")) for k,name,unit in SIGNALS[key]]
        if key=="carplay":
            rows=[("CarPlay im Fahrzeug","—","Nicht geprüft"),("USB / WLAN-Ausstattung","—","Nicht geprüft"),
                  ("Headunit und Firmware","—","Manuelle Auswahl"),
                  ("Lizenz / Nutzungsrechte","—","Unbestätigt"),("Einbau und Rückweg","—","Keine KM-Freigabe")]
        self.table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row):self.table.setItem(i,j,QTableWidgetItem(value))
        self.origin.setText("Messbericht · keine Livewerte · "+(self.source or "Keine Daten geladen") if key!="carplay" else "Keine Aktivierung oder Änderung am Fahrzeug.")
        self.output.setPlainText("Installation gesperrt · Original und getestete Wiederherstellung erforderlich.\nKM-HU-ZIP und optional passende Sicherung lokal abgleichen. Keine Fremdinstaller öffnen.")

    def backup(self):
        self.refresh()
        self.backfile=QFileDialog.getOpenFileName(self,"Originalsicherung bis 32 MiB")[0] or None
        if self.backfile:self.back.setText("Backup gewählt · ungeprüft")

    def inspect(self):
        self.output.clear()
        path=QFileDialog.getOpenFileName(self,"KM-HU-Paket","","KM-HU (*.zip)")[0]
        if not path:return
        try:
            self.output.setPlainText(review(path,self.hu.currentData(),self.fw.text().strip(),self.module.currentData(),self.backfile))
        except Exception as err:
            reason=str(err) if type(err)==ValueError else "Paketstruktur, Datei oder Signatur nicht lesbar."
            self.output.setPlainText("Abgelehnt · "+reason[:160])

    def load(self):
        self.reset()
        path=QFileDialog.getOpenFileName(self,"KM-Messbericht","","JSON (*.json)")[0]
        if not path:return
        try:
            self.data,self.source=measurements(path)
            self.refresh()
        except Exception as err:
            self.origin.setText("Abgelehnt · "+(str(err)[:120] if type(err)==ValueError else "Format oder Datei ungültig."))
