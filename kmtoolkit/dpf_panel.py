"""KM DPF journal dialog: record head-unit DPF readings and view their trend.

Qt UI only; all validation and serialization live in dpf_log.py. Record and
view only — no vehicle access. Every value here is a manual observation a person
read off the car's own display, never presented as a live ECU read.
"""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
                               QLineEdit, QPushButton, QPlainTextEdit, QFileDialog)
from PySide6.QtGui import QDoubleValidator

from . import dpf_log, dpf_dashboard, brand


class Journal(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("KM · DPF-Beobachtungen")
        self.setStyleSheet(brand.STYLE)
        self.setMinimumWidth(520)
        self.entries = []
        self.path = None

        root = QVBoxLayout(self)
        root.addWidget(brand.label("DPF-Beobachtungen", "title"))
        root.addWidget(brand.label("VON DER HEAD-UNIT ABGELESEN · NUR LESEN", "accent"))
        root.addWidget(brand.label(
            "Motor warm, im Stand ablesen. Leere Felder werden weggelassen — "
            "nichts wird erfunden.", "muted", True))

        form = QFormLayout()
        self.inputs = {}
        for key, (label, unit, lo, hi) in dpf_log.FIELDS.items():
            edit = QLineEdit()
            edit.setPlaceholderText("leer, wenn nicht angezeigt")
            validator = QDoubleValidator(lo, hi, 2, edit)
            validator.setNotation(QDoubleValidator.StandardNotation)
            edit.setValidator(validator)
            self.inputs[key] = edit
            form.addRow("%s (%s)" % (label, unit) if unit else label, edit)
        root.addLayout(form)

        self.note = QLineEdit()
        self.note.setPlaceholderText("Notiz, optional (z. B. nach Autobahnfahrt)")
        root.addWidget(self.note)

        row = QHBoxLayout()
        self.add = QPushButton("Hinzufügen")
        self.add.setObjectName("main")
        self.add.clicked.connect(self.record)
        self.openf = QPushButton("DPF-Log öffnen")
        self.openf.clicked.connect(self.load)
        self.savef = QPushButton("DPF-Log speichern")
        self.savef.setEnabled(False)
        self.savef.clicked.connect(self.save)
        for b in (self.add, self.openf, self.savef):
            row.addWidget(b)
        root.addLayout(row)

        self.html = QPushButton("Als Head-Unit-Seite exportieren (HTML)")
        self.html.setEnabled(False)
        self.html.clicked.connect(self.export_page)
        root.addWidget(self.html)

        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        root.addWidget(self.view)

    def _values(self):
        out = {}
        for key, edit in self.inputs.items():
            text = edit.text().strip().replace(",", ".")
            if text:
                out[key] = float(text)
        return out

    def record(self):
        try:
            obs = dpf_log.observation(self._values(), note=self.note.text().strip())
        except ValueError as error:
            self.view.setPlainText(
                "Eingabe ungültig: %s\nMindestens ein Wert, Zahlen im plausiblen Bereich." % error)
            return
        self.entries.append(obs)
        self.savef.setEnabled(True)
        self.html.setEnabled(True)
        self._render()
        for edit in self.inputs.values():
            edit.clear()
        self.note.clear()

    def _render(self):
        lines = ["%d Beobachtung(en)" % len(self.entries), ""]
        for obs in self.entries:
            lines += dpf_log.observation_lines(obs) + [""]
        soot = dpf_log.trend(self.entries, "soot_g")
        if len(soot) >= 2:
            lines.append("Rußmasse-Verlauf: " + " → ".join("%g g" % value for _, value in soot))
        self.view.setPlainText("\n".join(lines).rstrip())

    def load(self):
        path = QFileDialog.getOpenFileName(self, "KM DPF-Log öffnen", "", "JSON (*.json)")[0]
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                self.entries = dpf_log.loads(handle.read(1048576))
        except (OSError, ValueError, UnicodeDecodeError):
            self.view.setPlainText("Datei ist kein gültiger KM-DPF-Log.")
            return
        self.path = path
        self.savef.setEnabled(True)
        self.html.setEnabled(True)
        self._render()

    def save(self):
        start = self.path or "km-dpf-log.json"
        path = QFileDialog.getSaveFileName(self, "KM DPF-Log speichern", start, "JSON (*.json)")[0]
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(dpf_log.dumps(self.entries))
        except OSError:
            self.view.setPlainText("Speichern fehlgeschlagen.")
            return
        self.path = path
        self.view.appendPlainText("\nGespeichert: " + path)

    def export_page(self):
        if not self.entries:
            self.view.setPlainText("Noch keine Beobachtungen. Erst Werte hinzufügen oder ein DPF-Log öffnen.")
            return
        path = QFileDialog.getSaveFileName(
            self, "KM DPF-Head-Unit-Seite speichern", "KM-DPF-Headunit.html", "HTML (*.html)")[0]
        if not path:
            return
        try:
            dpf_dashboard.export_entries(path, self.entries)
        except FileExistsError:
            self.view.appendPlainText("\nDatei existiert. Neuen Namen wählen.")
            return
        except (OSError, ValueError) as error:
            self.view.appendPlainText("\nExport fehlgeschlagen: %s" % error)
            return
        self.view.appendPlainText("\nHead-Unit-Seite gespeichert: " + path)
