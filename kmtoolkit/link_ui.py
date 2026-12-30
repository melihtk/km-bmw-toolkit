"""Session-only connection display. Observes local interfaces, never interrogates a car."""
from datetime import datetime
import threading
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QPlainTextEdit, QSizePolicy)
from .brand import label, STYLE


class Probe(threading.Event):
    """Cancellation plus a flag set only after the TCP FIN comparison succeeded."""
    def __init__(self):
        super().__init__()
        self.verified = threading.Event()


def connect_read(operation, cancel, *args):
    try:
        return operation(*args)
    finally:
        cancel.verified.clear()


def publish(widget, phase, channel, detail="", card=None, body=""):
    """UI thread only. No raw messages or personal identifiers in the status bar."""
    parent = widget.parentWidget()
    while parent is not None:
        handler = getattr(parent, "on_link", None)
        if handler:
            handler(phase, channel, detail, card, body)
        parent = parent.parentWidget()


class Status(QFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("linkbar")
        self.setStyleSheet("""
            QFrame#linkbar {background:#191f29;border:1px solid #354050;border-radius:10px}
            QFrame#linkbar QLabel { background:transparent }
            QFrame#linkbar QPushButton {padding:7px 12px}
        """)
        row = QHBoxLayout(self)
        row.setContentsMargins(15, 10, 12, 10)
        row.setSpacing(14)
        lines = QVBoxLayout()
        lines.setSpacing(3)
        row.addLayout(lines, 1)
        self.head = label("", "heading", True)
        self.hint = label("", "muted", True)
        self.hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lines.addWidget(self.head)
        lines.addWidget(self.hint)
        self.last = QPushButton("Ergebnis öffnen")
        self.last.clicked.connect(self.open_result)
        self.last.setEnabled(False)
        row.addWidget(self.last)
        self.clear = QPushButton("Zurücksetzen")
        self.clear.clicked.connect(self.reset_status)
        row.addWidget(self.clear)
        self.compact = False
        self.links = ()
        self.watch = QTimer(self)
        self.watch.timeout.connect(self.refresh)
        self.reset_status()
        self.refresh()
        self.watch.start(2000)

    def reset_status(self):
        self.update_status("idle", "", "", None, "")

    def refresh(self):
        from . import bmw
        try:
            self.links = tuple(bmw.cards())
        except (RuntimeError, OSError):
            self.links = None
        if self.card is not None and self.card not in (self.links or ()):
            if self.phase not in ("search", "found", "reading", "verified"):
                self.update_status("lost", "ENET", "Anschluss nicht mehr verfügbar.")
                return
        self.render()

    def update_status(self, phase, channel, detail="", card=None, body=""):
        self.phase, self.channel, self.detail, self.card = phase, channel, detail, card
        self.stamp = datetime.now().strftime("%H:%M:%S") if phase in ("done","partial","adapter","fail","lost") else ""
        self.body = body if phase in ("done", "partial") else ""
        self.last.setEnabled(bool(self.body))
        self.clear.setEnabled(phase in ("done","partial","adapter","fail","lost"))
        self.render()

    def render(self):
        idle = "Offline" if self.compact else "Nicht verbunden"
        if self.links is None:
            hint = "Ethernet-Status unbekannt."
        elif self.links:
            hint = f"Ethernet bereit ({len(self.links)}) · Fahrzeug ungeprüft."
        else:
            hint = "Kein passender Ethernet-Anschluss."
        title, color = {
            "idle": (idle, "#c8d3e2"),
            "search": ("Gateway wird gesucht", "#74cef7"),
            "found": ("Gateway antwortet · FIN vergleichen", "#ffcb79"),
            "reading": ("Verbindung wird geprüft", "#74cef7"),
            "verified": ("Verbunden · FIN bestätigt", "#66dfb1"),
            "adapter": ("Adapter geprüft · Port geschlossen", "#ffcb79"),
            "done": ("Gelesen · Verbindung beendet", "#77d5fa"),
            "partial": ("Teilweise gelesen · Verbindung beendet", "#ffcb79"),
            "fail": ("Keine Messung · getrennt", "#ff909b"),
            "lost": ("Anschluss verloren · getrennt", "#ff909b"),
        }[self.phase]
        self.head.setStyleSheet("font-weight:600;font-size:16px;color:"+color)
        self.head.setText("●  " + title + ("    /    " + self.channel if self.channel else ""))
        self.hint.setText((hint + " Wähle eine Aktion zum Starten." if self.phase == "idle" else
            (self.stamp + "    ·    " if self.stamp else "") + self.detail))

    def open_result(self):
        if not self.body:
            return
        d = QDialog(self)
        d.setWindowTitle("KM   /   Letzte Messung")
        d.setStyleSheet(STYLE)
        d.resize(740, 510)
        layout = QVBoxLayout(d)
        layout.addWidget(label(self.channel + "    /    " + self.stamp + "    ·    Gespeicherte Ansicht, keine Live-Daten", "accent", True))
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(self.body)
        layout.addWidget(text)
        back = QPushButton("Schließen")
        back.clicked.connect(d.accept)
        layout.addWidget(back)
        d.exec()
        d.deleteLater()
