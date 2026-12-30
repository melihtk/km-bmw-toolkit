"""F22 cable assistant. No vehicle requests on entry, no background monitoring."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from .link_ui import Probe, publish, connect_read
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout,
    QPlainTextEdit, QPushButton, QVBoxLayout)
from . import bmw, f22
from .brand import STYLE, icon, label


class F22(QDialog):
    channel = "ENET · F22"
    active_text = "I-Stufe und gewählte WLAN-Angaben lesen …"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowIcon(icon())
        self.setWindowTitle("KM   /   BMW F22 · ENET")
        self.setStyleSheet(STYLE)
        self.resize(790, 610)
        self.pending = self.gateway = self.cable = None
        self.tracking = False
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.cancel = Probe()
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
        self.banner = label("Offline · keine Verbindung", "accent", True)
        self.banner.setStyleSheet("background:#1b222e;color:#b9c9e6;padding:8px;border-radius:6px")
        layout.addWidget(self.banner)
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
        self.abort = QPushButton("Abbrechen")
        self.abort.clicked.connect(self.abort_read)
        actions.addWidget(self.abort)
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
        self.evo.setChecked(False)
        self.consent.setChecked(False)
        self.reset()

    def abort_read(self):
        self.change_card()
        self.status.setText("Abgebrochen")
        self.result.setPlainText("Abfrage gestoppt. Vor einer neuen Prüfung Anschluss bestätigen.")

    def announce(self, phase, detail="", body=""):
        self.tracking = phase in ("search", "found", "reading", "verified")
        message = {"search":"1 / 3    Gateway suchen", "found":"2 / 3    Gateway antwortet · FIN vergleichen",
                   "reading":"3 / 3    Verbindung und FIN prüfen", "verified":"3 / 3    Verbunden · FIN bestätigt",
                   "fail":"Getrennt · keine Messung", "lost":"Verbindung verloren", "done":"Messung beendet · getrennt",
                   "partial":"Teilweise gelesen · getrennt"}[phase]
        self.banner.setText(message)
        self.banner.setStyleSheet("background:#1b222e;padding:8px;border-radius:6px;color:" +
            ("#62e3ac" if phase=="verified" else "#ffb482" if phase in ("partial","lost","fail") else "#92d6ff"))
        publish(self, phase, self.channel, detail, self.cable, body)

    def reset(self):
        if self.tracking:
            self.announce("fail", "Vorgang wurde abgebrochen.")
        self.banner.setText("Offline · keine Verbindung")
        self.banner.setStyleSheet("background:#1b222e;color:#b9c9e6;padding:8px;border-radius:6px")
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
        self.abort.setVisible(value or self.gateway is not None)
        self.go.setEnabled(bool(self.card.currentData()) and self.consent.isChecked() and not value)
        self.go.setText("Bitte warten …" if value else
                        ("FIN stimmt · Jetzt lesen" if self.gateway else "Gateway finden"))

    def start(self):
        if self.pending or not self.consent.isChecked() or not self.card.currentData():
            return
        self.cable = self.card.currentData()
        if self.cable not in bmw.cards() or (self.gateway and time.monotonic() - self.gateway.seen > 60):
            self.poll()
            return
        self.cancel = Probe()
        self.busy(True)
        self.result.clear()
        if self.gateway is None:
            self.announce("search", "Warte auf eine eindeutige Antwort am Direktkabel.")
            self.status.setText("Gateway am gewählten Anschluss suchen …")
            self.pending = self.pool.submit(f22.discover, self.cable, bmw.cards,
                                            self.cancel, bmw.reply, self.consent.isChecked())
        else:
            self.announce("reading", "FIN am Gateway erneut abgleichen.")
            self.status.setText("FIN und I-Stufe prüfen …")
            self.pending = self.pool.submit(connect_read, f22.snapshot, self.cancel, self.gateway, bmw.cards,
                                            self.cancel, self.consent.isChecked(), self.evo.isChecked())
            self.gateway = None
        self.timer.start(100)

    def poll(self):
        if self.cable is None:
            return
        if self.cable not in bmw.cards():
            self.change_card()
            self.announce("lost", "Direktanschluss getrennt. Bitte neu erkennen.")
            self.result.setPlainText("Verbindung verloren. Kabel prüfen und neu erkennen.")
            return
        if self.gateway and time.monotonic() - self.gateway.seen > 60:
            self.reset()
            self.announce("fail", "FIN-Bestätigung abgelaufen.")
            self.result.setPlainText("Bestätigung abgelaufen. Gateway erneut suchen.")
            return
        if self.pending is None:
            return
        if not self.pending.done():
            if self.cancel.verified.is_set():
                self.announce("verified", self.active_text)
                if not getattr(self, "step", ""):
                    self.status.setText(self.active_text)
            return
        task, self.pending = self.pending, None
        try:
            answer = task.result()
        except (ValueError, OSError) as exc:
            self.reset()
            self.announce("fail", "Zeitüberschreitung." if isinstance(exc, TimeoutError) else "Prüfung nicht abgeschlossen.")
            self.status.setText("Prüfung beendet · keine aktuelle Messung")
            self.result.setPlainText("Zeitüberschreitung. Zündung und Verbindung prüfen."
                if isinstance(exc, TimeoutError) else "ENET-Verbindung fehlgeschlagen oder getrennt."
                if isinstance(exc, OSError) else str(exc))
            return
        except Exception:
            self.reset()
            self.announce("fail", "Prüfung nicht abgeschlossen.")
            self.result.setPlainText("Prüfung nicht möglich. Kein bestätigtes Ergebnis.")
            return
        if isinstance(answer, f22.Gateway):
            self.gateway = answer
            self.announce("found", "Kurz-FIN im Dialog prüfen. Noch keine Diagnosesitzung.")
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
        body = f22.describe(answer)
        self.result.setPlainText(body)
        coded, (active,), modes = answer.flags
        conflict = True in modes and (active is False or coded[0] is False)
        partial = self.evo.isChecked() and (conflict or bool(answer.notes) or any(
            flag is None for group in answer.flags for flag in group))
        info = "WLAN offen" if partial else ("WLAN-Antwort erhalten" if self.evo.isChecked() else "nur Gateway")
        self.announce("partial" if partial else "done",
                      "Letzte Messung · " + answer.levels[0] + " (vorläufig) · " + info, body)

    def done(self, value):
        self.reset()
        self.pool.shutdown(wait=False, cancel_futures=True)
        super().done(value)
