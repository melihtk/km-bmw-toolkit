"""Controller list dialog. Same two-step vehicle confirmation as the F22 check."""
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QPushButton

from . import bmw, ecu_scan, f22
from .f22_ui import F22
from .link_ui import Probe, connect_read
from .brand import label


class EcuScan(F22):
    channel = "ENET · BMW F-Reihe"
    active_text = "Steuergeräte und Fehler lesen …"

    def __init__(self, parent=None):
        self.doc = None
        super().__init__(parent)
        self.setWindowTitle("KM   /   BMW F-Reihe · Steuergeräte")
        self.resize(895, 665)
        self.evo.hide()
        self.consent.setText("Mein BMW der F-Reihe steht sicher und ist allein am ausgewählten Direktkabel.")
        texts = self.layout()
        texts.itemAt(0).widget().setText("BMW F-REIHE    /    ENET    •    NUR LESEN    /    EXPERIMENTELL")
        texts.itemAt(1).widget().setText("Steuergeräte & Fehlerspeicher")
        texts.itemAt(2).widget().setText("Liest Steuergeräteliste, Softwarestände und Fehlerspeicher. Zündung einschalten und "
                                         "andere Diagnoseprogramme schließen. Es wird nichts gelöscht, codiert oder geflasht.")
        self.save = QPushButton("JSON sichern")
        self.compare = QPushButton("Vergleichen")
        actions = texts.itemAt(texts.count() - 1).layout()
        actions.insertWidget(1, self.save)
        actions.insertWidget(2, self.compare)
        self.save.clicked.connect(self.export)
        self.compare.clicked.connect(self.diff)
        self.reset()

    def reset(self):
        self.doc = None
        self.step = ""
        super().reset()

    def busy(self, value):
        super().busy(value)
        if hasattr(self, "compare"):
            self.save.setEnabled(bool(self.doc) and not value)
            self.compare.setEnabled(bool(self.doc) and not value)

    def start(self):
        if self.pending or not self.consent.isChecked() or not self.card.currentData():
            return
        self.doc = None
        if self.gateway is None:
            super().start()
            return
        self.cable = self.card.currentData()
        if self.cable not in bmw.cards():
            self.poll()
            return
        self.cancel = Probe()
        gateway, self.gateway = self.gateway, None
        self.busy(True)
        self.result.clear()
        self.announce("reading", "FIN und Steuergeräteliste prüfen.")
        self.status.setText("Steuergeräteliste lesen …")
        token = self.cancel
        self.pending = self.pool.submit(connect_read, ecu_scan.scan, token, gateway, bmw.cards, token,
                                        self.consent.isChecked(), lambda *args: self.report(token, *args))
        self.timer.start(100)

    def report(self, token, done, total, text):
        # A cancelled worker can only update its own probe.
        token.progress = f"{done + 1} / {total}    ·    {text}"

    def poll(self):
        self.step = getattr(self.cancel, "progress", "")
        if self.pending and not self.pending.done() and self.step and self.cable in bmw.cards():
            self.status.setText(self.step)
        super().poll()

    def show_answer(self, answer):
        self.doc = answer
        self.step = ""
        body = ecu_scan.describe(answer)
        self.result.setPlainText(body)
        total = len(answer["ecus"])
        read = sum(r["faults"] is not None for r in answer["ecus"])
        self.announce("done" if answer["complete"] else "partial",
                      f"Letzter Scan · {total} Einträge · {read}/{total} Fehlerspeicher lesbar", body)

    def export(self):
        target = QFileDialog.getSaveFileName(self, "Steuergeräte-Stand sichern", "KM-Steuergeraete.json", "JSON (*.json)")[0]
        if not target:
            return
        from .ecu_files import new_file
        try:
            with new_file(Path(target)) as f:
                f.write(ecu_scan.dumps(self.doc))
        except FileExistsError:
            self.status.setText("Datei existiert bereits. Bitte einen neuen Namen wählen.")
        except (OSError, ValueError):
            self.status.setText("Speichern nicht möglich. Lokalen Ordner wählen.")
        else:
            self.status.setText("Gesichert    ·    " + Path(target).name)

    def diff(self):
        source = QFileDialog.getOpenFileName(self, "Früheren Stand öffnen", "", "JSON (*.json)")[0]
        if not source:
            return
        from .archive import bounded
        try:
            rows = ecu_scan.differences(ecu_scan.loads(bounded(Path(source), ecu_scan.LIMIT)), self.doc)
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc) if isinstance(exc, ValueError) else "Datei nicht lesbar.")
            return
        self.result.setPlainText("Vergleich    früher  →  jetzt    (− entfallen, + neu)\n"
            "Ob beide Dateien vom selben Fahrzeug stammen, bitte selbst prüfen.\n\n" +
            ("\n".join(rows) or "Keine Unterschiede.") + "\n\n" + ecu_scan.describe(self.doc))
