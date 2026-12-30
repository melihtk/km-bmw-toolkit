"""F22 cable assistant. No vehicle requests on entry, no background monitoring."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import threading
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout,
    QPlainTextEdit, QPushButton, QVBoxLayout)
from . import bmw, f22
from .brand import STYLE, icon, label


class F22(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowIcon(icon())
        self.setWindowTitle("KM   /   BMW F22 · ENET")
        self.setStyleSheet(STYLE)
        self.resize(790, 610)
        self.pending = self.gateway = self.cable = None
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.cancel = threading.Event()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(10)
        layout.addWidget(label("BMW F22    /    ENET    •    LESEPRÜFUNG    /    BETA", "accent"))
        layout.addWidget(label("I-Stufe & WLAN", "title"))
        layout.addWidget(label("Direktes ENET-Kabel anschließen. Zündung einschalten und andere "
                               "Diagnoseprogramme schließen. Es wird nichts codiert.", "muted", True))
        row = QHBoxLayout()
        self.card = QComboBox()
        self.refresh = QPushButton("Neu erkennen")
        row.addWidget(self.card, 1)
        row.addWidget(self.refresh)
        layout.addLayout(row)
        self.consent = QCheckBox("Mein F22 steht sicher und ist allein am ausgewählten Direktkabel.")
        self.evo = QCheckBox("NBT Evo ist bestätigt. Auch WLAN lesen (kein NBT Classic).")
        layout.addWidget(self.consent)
        layout.addWidget(self.evo)
        self.status = label("", "heading", True)
        layout.addWidget(self.status)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setMinimumHeight(138)
        layout.addWidget(self.result, 1)
        layout.addWidget(label("Einmalige Abfrage · FIN nur im Arbeitsspeicher · Hardwaretest offen",
                               "muted", True))
        actions = QHBoxLayout()
        close = QPushButton("Schließen")
        close.clicked.connect(self.reject)
        actions.addWidget(close)
        actions.addStretch()
        self.go = QPushButton("Gateway finden")
        self.go.setObjectName("main")
        self.go.setAutoDefault(False)
        actions.addWidget(self.go)
        layout.addLayout(actions)
        self.go.clicked.connect(self.start)
        self.refresh.clicked.connect(self.reload)
        self.card.currentIndexChanged.connect(self.change_card)
        self.consent.toggled.connect(self.reset)
        self.evo.toggled.connect(self.reset)
        self.reload()

    def reload(self):
        self.card.clear()
        self.card.addItem("ENET-Anschluss auswählen", None)
        for key, name in bmw.cards().items():
            self.card.addItem(name, key)
        if self.card.count() == 2:
            self.card.setCurrentIndex(1)
        self.change_card()

    def change_card(self):
        self.consent.setChecked(False)
        self.reset()

    def reset(self):
        self.cancel.set()
        self.timer.stop()
        self.gateway = self.pending = self.cable = None
        self.busy(False)
        self.status.setText("Nicht verbunden")
        self.result.setPlainText("Noch kein Ethernet mit 169.254.x.x/16. Nach dem Anschließen kurz "
            "warten und „Neu erkennen“ wählen." if self.card.count() <= 1 else
            "1    Direktanschluss bestätigen und Gateway suchen.\n"
            "2    Die angezeigte Kurz-FIN mit dem Fahrzeug vergleichen.\n"
            "3    Erst bei Übereinstimmung die Messung starten.")

    def busy(self, value):
        for w in (self.card, self.refresh, self.consent, self.evo):
            w.setEnabled(not value)
        self.go.setEnabled(bool(self.card.currentData()) and self.consent.isChecked() and not value)
        self.go.setText("Bitte warten …" if value else
                        ("FIN stimmt · Jetzt lesen" if self.gateway else "Gateway finden"))

    def start(self):
        if self.pending or not self.consent.isChecked() or not self.card.currentData():
            return
        self.cable = self.card.currentData()
        self.cancel = threading.Event()
        self.busy(True)
        self.result.clear()
        if self.gateway is None:
            self.status.setText("Gateway am gewählten Anschluss suchen …")
            self.pending = self.pool.submit(f22.discover, self.cable, bmw.cards,
                                            self.cancel, bmw.reply, self.consent.isChecked())
        else:
            self.status.setText("FIN und I-Stufe prüfen …")
            self.pending = self.pool.submit(f22.snapshot, self.gateway, bmw.cards,
                                            self.cancel, self.consent.isChecked(), self.evo.isChecked())
            self.gateway = None
        self.timer.start(100)

    def poll(self):
        if self.cable not in bmw.cards():
            self.change_card()
            self.result.setPlainText("Verbindung verloren. Kabel prüfen und neu erkennen.")
            return
        if self.gateway and time.monotonic() - self.gateway.seen > 60:
            self.reset()
            self.result.setPlainText("Bestätigung abgelaufen. Gateway erneut suchen.")
            return
        if self.pending is None or not self.pending.done():
            return
        task, self.pending = self.pending, None
        try:
            answer = task.result()
        except (ValueError, OSError) as exc:
            self.reset()
            self.status.setText("Prüfung beendet · keine aktuelle Messung")
            self.result.setPlainText("Zeitüberschreitung. Zündung und Verbindung prüfen."
                if isinstance(exc, TimeoutError) else "ENET-Verbindung fehlgeschlagen oder getrennt."
                if isinstance(exc, OSError) else str(exc))
            return
        except Exception:
            self.reset()
            self.result.setPlainText("Prüfung nicht möglich. Kein bestätigtes Ergebnis.")
            return
        if isinstance(answer, f22.Gateway):
            self.gateway = answer
            self.status.setText("Kurz-FIN abgleichen    /    …" + answer.fin[-7:])
            self.result.setPlainText("Stimmen die letzten sieben Stellen am eigenen Fahrzeug überein?\n"
                "Nur dann innerhalb einer Minute bestätigen. Bei Abweichung schließen.")
        else:
            self.status.setText("Einzelmessung   ·   " + datetime.now().strftime("%H:%M:%S") +
                                "    /    Verbindung beendet")
            self.show_answer(answer)
            self.timer.setInterval(850)
        self.busy(False)

    def show_answer(self, answer):
        self.result.setPlainText(f22.describe(answer))

    def done(self, value):
        self.reset()
        self.pool.shutdown(wait=False, cancel_futures=True)
        super().done(value)
