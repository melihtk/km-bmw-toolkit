"""Independent, local decoder for one ECU's headerless Mode 01 responses."""
import re

# PID, German label, unit, byte count, scale numerator/denominator and offset.
PIDS = (
    (0x04, "Motorlast", "%", 1, 100, 255, 0),
    (0x05, "Kühlmittel", "°C", 1, 1, 1, -40),
    (0x0B, "Saugrohrdruck absolut", "kPa", 1, 1, 1, 0),
    (0x0C, "Drehzahl", "U/min", 2, 1, 4, 0),
    (0x0D, "Geschwindigkeit", "km/h", 1, 1, 1, 0),
    (0x0F, "Ansaugluft", "°C", 1, 1, 1, -40),
    (0x10, "Luftmasse", "g/s", 2, 1, 100, 0),
    (0x11, "Drosselklappe", "%", 1, 100, 255, 0),
)
WIDTH = {0: 4, **{pid: width for pid, _, _, width, *_ in PIDS}}


def parse(text):
    if not isinstance(text, str) or not text.isascii() or len(text) > 1024:
        raise ValueError("Bis 1.024 ASCII-Zeichen aus genau einer Quelle einfügen.")
    frames = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        if not re.fullmatch(r"[ \t]*41(?:[ \t]*[a-fA-F0-9]{2}){2,5}[ \t]*", line):
            raise ValueError("Nur vollständige 41-Antworten ohne Header, Echo oder Zeitstempel eingeben.")
        packet = bytes.fromhex(line)
        pid = packet[1]
        if pid not in WIDTH or len(packet) != WIDTH[pid]+2:
            raise ValueError("Unbekannte PID oder falsche Antwortlänge.")
        if pid in frames:
            raise ValueError("Doppelte PID. Nur einen Zeitpunkt und ein Steuergerät verwenden.")
        frames[pid] = int.from_bytes(packet[2:], "big")
    if 0 not in frames:
        raise ValueError("Die Antwort 41 00 mit vier Bytes für die Unterstützung fehlt.")
    rows = []
    for pid, name, unit, _, mul, div, offset in PIDS:
        supported = bool(frames[0] & (1 << (32-pid)))
        if not supported and pid in frames:
            raise ValueError(f"01 {pid:02X} widerspricht der angegebenen Unterstützungsmaske.")
        value = frames[pid]*mul/div+offset if pid in frames else None
        rows.append(dict(pid=f"01 {pid:02X}", name=name, unit=unit, value=value,
                         supported=supported))
    return rows


def show(parent):
    from PySide6.QtWidgets import (QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem,
        QHeaderView, QAbstractItemView, QPlainTextEdit, QPushButton)
    from .brand import STYLE, label

    dialog = QDialog(parent)
    dialog.setWindowTitle("OBD-II   /   Lokale Auswertung")
    dialog.setStyleSheet(STYLE + """
        QHeaderView::section {background:#232832;color:#fff;padding:6px;border:0}
        QTableWidget {gridline-color:#343b49;background:#191d26}
    """)
    dialog.resize(780, 644)
    layout = QVBoxLayout(dialog)
    layout.addWidget(label("OBD-II   /   Mode 01", "heading"))
    layout.addWidget(label("Eingefügte Antworten · keine Livewerte oder Fahrzeugzuordnung", "accent", True))
    layout.addWidget(label("Ein Steuergerät, ein Zeitpunkt. Eine Antwort je Zeile, ohne Header. "
                           "Erforderlich ist 41 00 mit vier Datenbytes. Optional folgen Antworten für "
                           "04, 05, 0B, 0C, 0D, 0F, 10 und 11. Keine FIN oder Kundendaten.", "muted", True))
    raw = QPlainTextEdit()
    raw.setPlaceholderText("Antworten hier einfügen")
    raw.setAccessibleName("OBD-Antworten")
    raw.setMaximumHeight(150)
    layout.addWidget(raw)
    check = QPushButton("Antworten auswerten")
    check.setObjectName("main")
    layout.addWidget(check)
    status = label("", "muted", True)
    layout.addWidget(status)
    table = QTableWidget(0, 4)
    table.setHorizontalHeaderLabels(["PID", "Messgröße", "Wert", "Status laut Eingabe"])
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.verticalHeader().hide()
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
    table.setColumnWidth(0, 80)
    layout.addWidget(table)

    def clear():
        table.setRowCount(0)
        status.setText("Keine Auswertung")
        check.setEnabled(not raw.document().isEmpty())

    def evaluate():
        clear()
        try:
            if raw.document().characterCount() > 1025:
                raise ValueError("Maximal 1.024 Zeichen einfügen.")
            rows = parse(raw.toPlainText())
        except ValueError as exc:
            status.setText(str(exc))
            return
        table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            value = row["value"]
            reading = "—" if value is None else f'{value:.2f}'.rstrip("0").rstrip(".").replace(".", ",") + " " + row["unit"]
            state = "Wert vorhanden" if value is not None else "Antwort fehlt" if row["supported"] else "Nicht unterstützt"
            for j, text in enumerate((row["pid"], row["name"], reading, state)):
                table.setItem(i, j, QTableWidgetItem(text))
        status.setText(f'{sum(r["value"] is not None for r in rows)} von {len(rows)} Messwerten vorhanden · Quelle ungeprüft')

    check.clicked.connect(evaluate)
    raw.textChanged.connect(clear)
    clear()
    dialog.exec()
    dialog.deleteLater()
