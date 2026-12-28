"""User evidence only. No controller interface."""
import json
import hashlib
import math
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QFormLayout,QLineEdit,
    QPushButton,QComboBox,QLabel,QFileDialog,QPlainTextEdit,QDialogButtonBox)

UNITS={"dpf_pressure":"mbar","exhaust_temperature":"°C","regeneration":"status",
       "dpf_faults":"codes","egr_faults":"codes","scr_faults":"codes"}


def text(v):
    if not isinstance(v,str) or not v.strip() or len(v)>160 or not v.isprintable():
        raise ValueError("Quelle und Angaben prüfen.")
    return v.strip()


def unique(pairs):
    if len(dict(pairs))!=len(pairs):
        raise ValueError("Doppeltes Feld.")
    return dict(pairs)


def diagnostics(path):
    from .ecu_files import local
    p=local(Path(path))
    if not p.is_file() or p.stat().st_size>65536:
        raise ValueError("Nur JSON-Dateien bis 64 KiB.")
    with p.open("rb") as f:
        raw=f.read(65537)
    if len(raw)>65536:raise ValueError("Datei zu groß.")
    doc=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique)
    if not isinstance(doc,dict) or set(doc)!={"schema","source","measured_at","readings"} or doc["schema"]!="km.diagnostics/1":
        raise ValueError("Format km.diagnostics/1 erwartet.")
    rows=doc["readings"]
    if not isinstance(rows,dict) or not rows or set(rows)-UNITS.keys():
        raise ValueError("Unbekannte oder fehlende Kanäle.")
    for name,row in rows.items():
        if not isinstance(row,dict) or set(row)!={"unit","value"} or row["unit"]!=UNITS[name]:
            raise ValueError("Einheit oder Struktur ungültig.")
        val=row["value"]
        if row["unit"]=="codes":
            if not isinstance(val,list) or len(val)>64:raise ValueError("Fehlerliste ungültig.")
            for code in val:text(code)
        elif row["unit"]=="status":text(val)
        elif type(val) not in (float,int) or abs(val)>1e9 or not math.isfinite(val):
            raise ValueError("Ungültige Zahl.")
    return dict(source=text(doc["source"]),measured_at=text(doc["measured_at"]),readings=rows,
                report_sha256=hashlib.sha256(raw).hexdigest(),origin="import_unverified_not_live")


def build(manual,fields,kind,state,diagnosis):
    for key in ("ECU","HW","SW"):text(manual[key])
    if kind not in ("Motor","Getriebe / TCU") or state not in STATES:raise ValueError("Status prüfen.")
    result=dict(controller=kind,identification={k:text(v) for k,v in manual.items()},
        original_source=text(fields["original_source"]),comparison_source=text(fields["comparison_source"]),
        user_status=state,approval_reference=fields["approval"].strip() or None,
        diagnosis=diagnosis,provenance="user_supplied_unverified",release_verified=False)
    if state==STATES[-1] and not result["approval_reference"]:
        raise ValueError("Gutachten- oder Abnahmereferenz fehlt.")
    if result["approval_reference"]:text(result["approval_reference"])
    result["measurements"]={}
    for label,unit in (("power","kW"),("torque","Nm")):
        pair=[fields[label+"_"+key].strip() for key in ("before","after")]
        if any(pair):
            if not all(pair):raise ValueError("Vorher und Nachher paarweise angeben.")
            try:a,b=[float(v.replace(",",".")) for v in pair]
            except ValueError:raise ValueError("Messwerte als Zahl angeben.") from None
            if not all(math.isfinite(x) and 0<=x<=1e7 for x in (a,b)):
                raise ValueError("Ungültiger Messwert.")
            result["measurements"][label]=dict(before=a,after=b,unit=unit,source=text(fields["measurement_source"]))
    return result


STATES=["Offen","Prüfung ausstehend","Abgelehnt","Abnahme laut Beleg"]
FIELDS={"original_source":"Herkunft Original","comparison_source":"Herkunft Vergleich",
        "power_before":"Leistung vorher · kW","power_after":"Leistung nachher · kW",
        "torque_before":"Drehmoment vorher · Nm","torque_after":"Drehmoment nachher · Nm",
        "measurement_source":"Messprotokoll / Quelle","approval":"Gutachten / Abnahme"}


class Case(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("KM · Kalibrierungsakte")
        self.resize(710,620)
        self.record=None
        self.diag=None
        self.manual={k:v.text() for k,v in parent.manual.items()}
        box=QVBoxLayout(self)
        box.addWidget(QLabel("Manuelle Angaben · keine technische oder rechtliche Freigabe"))
        form=QFormLayout()
        box.addLayout(form)
        self.kind=QComboBox()
        self.kind.addItems(["Motor","Getriebe / TCU"])
        form.addRow("Steuergerät",self.kind)
        self.state=QComboBox()
        self.state.addItems(STATES)
        form.addRow("Status laut Nutzer",self.state)
        self.fields={}
        for key,label in FIELDS.items():
            f=QLineEdit()
            f.setMaxLength(160)
            self.fields[key]=f
            form.addRow(label,f)
        self.load=QPushButton("Diagnosebericht laden · KM JSON · keine Livewerte")
        self.load.clicked.connect(self.read)
        box.addWidget(self.load)
        self.view=QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setPlainText("Ohne Diagnoseimport. Keine Sensorwerte verfügbar.")
        box.addWidget(self.view)
        self.status=QLabel("Zum Speichern anschließend im Hauptdialog JSON exportieren.")
        box.addWidget(self.status)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.commit)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

    def read(self):
        path=QFileDialog.getOpenFileName(self,"Autorisierter Bericht","","JSON (*.json)")[0]
        if not path:return
        self.diag=None
        try:
            self.diag=diagnostics(path)
            d=self.diag
            rows=["Import · "+d["source"]+" · "+d["measured_at"]]
            for k,v in d["readings"].items():
                rows.append(f'{k} · {v["value"]} {v["unit"]}')
            self.view.setPlainText("\n".join(rows))
        except (OSError,ValueError,TypeError,RecursionError,OverflowError):
            self.view.setPlainText("Ungültiger Bericht. Kein Import übernommen.")

    def commit(self):
        try:
            self.record=build(self.manual,{k:v.text() for k,v in self.fields.items()},
                              self.kind.currentText(),self.state.currentText(),self.diag)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.accept()

