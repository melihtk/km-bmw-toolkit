"""Local ECU file inventory. No calibration parser or API client."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import tempfile

from PySide6.QtCore import QTimer, Qt, QStandardPaths
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
                               QLabel, QLineEdit, QComboBox, QFileDialog, QPlainTextEdit)

MAX_SIZE = 256 * 1024 * 1024
BLOCK = 1024 * 1024
NOTICE = "Nur Dateivergleich. Herkunft, Kalibrierung, Kompatibilität und Zulassung ungeprüft."


def local(path):
    path = Path(path)
    if not path.is_absolute() or str(path).startswith(("//", "\\\\")) or ".." in path.parts:
        raise ValueError("Bitte einen lokalen absoluten Pfad wählen.")
    if os.name == "nt":
        import ctypes
        if ":" in str(path)[2:] or ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3):
            raise ValueError("Nur lokale Laufwerke verwenden.")
    for entry in (*reversed(path.parents), path):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            if entry == path:
                continue
            raise
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Verknüpfung oder Umleitung erkannt. Reguläre Datei wählen.")
    return path


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_birthtime_ns if os.name == "nt" else info.st_ctime_ns)


def digest(path, output=None):
    path = local(path)
    start = path.stat()
    if not stat.S_ISREG(start.st_mode) or not 0 < start.st_size <= MAX_SIZE:
        raise ValueError("Reguläre Datei zwischen 1 Byte und 256 MiB wählen.")
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if stamp(opened) != stamp(start):
            raise ValueError("Datei vor dem Lesen geändert.")
        remaining = start.st_size
        while remaining:
            block = stream.read(min(BLOCK, remaining))
            if not block:
                raise ValueError("Datei beim Lesen verkürzt.")
            remaining -= len(block)
            sha.update(block)
            if output is not None:
                output.write(block)
        closed = os.fstat(stream.fileno())
        if stream.read(1) or stamp(closed) != stamp(start) or closed.st_ctime_ns != opened.st_ctime_ns:
            raise ValueError("Datei beim Lesen geändert.")
    if stamp(path.stat()) != stamp(start):
        raise ValueError("Datei wurde ersetzt.")
    return {"bytes": start.st_size, "sha256": sha.hexdigest()}, stamp(start)


def inspect(paths, manual, dbpath=None):
    if "original" not in paths or set(paths) - {"original", "comparison"}:
        raise ValueError("Zuerst Original wählen.")
    if set(manual) != {"ECU", "HW", "SW"} or any(
            len(v) > 80 or (v and not v.isprintable()) for v in manual.values()):
        raise ValueError("Manuelle Angaben prüfen.")
    files, stamps = {}, {}
    for role, path in paths.items():
        files[role], stamps[role] = digest(path)
    if len(stamps) == 2 and stamps["original"][:2] == stamps["comparison"][:2]:
        raise ValueError("Bitte eine eigenständige Vergleichsdatei wählen.")
    for role, path in paths.items():
        if stamp(local(path).stat()) != stamps[role]:
            raise ValueError("Datei zwischenzeitlich geändert.")
    same = None if len(files) == 1 else files["original"] == files["comparison"]
    from .binary_view import changes, lookup
    delta = changes(paths, files) if len(files)==2 else None
    refs = {key:lookup(dbpath,item,{k:v.strip() for k,v in manual.items()}) for key,item in files.items()}
    return {"schema": "km.ecu.files/2", "byte_comparison":delta, "local_references":refs,
            "catalog_schema":1, "map_definition_verified":False, "ecu_checksum_verified":False, "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "manual_unverified": {k: v.strip() or None for k, v in manual.items()},
            "measured": files, "size_and_sha256_match": same,
            "manufacturer_query": False, "compatibility_verified": False, "notice": NOTICE}


@contextmanager
def new_file(path):
    with local(path).open("xb") as f:
        try:
            yield f
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            path.unlink(missing_ok=True)
            raise


def save(paths, manual, previous, target, archive, dbpath=None):
    current = inspect(paths, manual, dbpath)
    if previous and previous.get("case"):
        current["case"]=previous["case"]
    if not previous or any(current[k] != previous[k] for k in current if k != "checked_utc"):
        raise ValueError("Eingaben geändert. Erneut prüfen.")
    if not archive:
        if target.suffix.lower() != ".json":
            raise ValueError("Dateinamen mit .json wählen.")
        with new_file(target) as f:
            f.write(json.dumps(current, ensure_ascii=False, indent=2).encode("utf-8"))
        return target
    folder = Path(tempfile.mkdtemp(prefix="KM-ECU-", dir=local(target)))
    created = []
    try:
        for role, path in paths.items():
            dest = folder / (role + ".bin")
            with new_file(dest) as f:
                copied, _ = digest(path, f)
            created.append(dest)
            if copied != current["measured"][role] or digest(dest)[0] != copied:
                raise ValueError("Integrität der Kopie nicht bestätigt.")
        with new_file(folder / "report.json") as f:
            f.write(json.dumps(current, ensure_ascii=False, indent=2).encode("utf-8"))
        return folder
    except BaseException:
        for file in created:
            file.unlink(missing_ok=True)
        folder.rmdir()
        raise


def describe(report):
    result = []
    for role, title in (("original", "Original"), ("comparison", "Vergleich")):
        if role in report["measured"]:
            item = report["measured"][role]
            result.extend([f"{title}   ·   {item['bytes']:,} Bytes".replace(",", "."),
                           "SHA-256   " + item["sha256"], ""])
    result.append({None: "Keine Vergleichsdatei", True: "Größe und SHA-256 stimmen überein",
                   False: "Dateien unterscheiden sich"}[report["size_and_sha256_match"]])
    for key,ref in report["local_references"].items():
        role="Original" if key=="original" else "Vergleich"
        if not ref:
            result.append(role+" · Kein lokaler Referenztreffer")
            continue
        match={True:"Eingaben exakt gleich", False:"Widerspruch zu Eingaben", None:"Eingaben unvollständig"}[ref["manual_match"]]
        result.extend([role+" · Lokaler Dateitreffer · "+match,
                       f'ECU {ref["ECU"]}   HW {ref["HW"]}   SW {ref["SW"]}',
                       "Quelle (ungeprüft) · "+ref["source"]])
    diff=report["byte_comparison"]
    if diff:
        result.extend(["", f'Gleiche Positionen {diff["equal_bytes"]}   Geändert {diff["changed_in_common"]}   Ohne Gegenstück {diff["unpaired_bytes"]}',
                       "Abweichungen bei festen Offsets · Hex, Ende inklusive"])
        for r in diff["ranges"]:
            result.append(f'{r["start"]:08X} – {r["end_exclusive"]-1:08X}   {r["end_exclusive"]-r["start"]} Bytes')
        if diff["ranges_truncated"]:result.append("Nur erste 128 Bereiche · Gesamtzählung vollständig")
        if diff["tail"]:
            tail=diff["tail"]
            role="Original" if tail["only_in"]=="original" else "Vergleich"
            result.append(f'{tail["start"]:08X} – {tail["end_exclusive"]-1:08X} nur in {role}')
    if report.get("case"):
        case=report["case"]
        result.append("Nutzerakte · "+case["controller"]+" · "+case["user_status"])
        for key,values in case["measurements"].items():
            result.append(f'{key} · {values["before"]} → {values["after"]} {values["unit"]}')
        if case["diagnosis"]:
            result.append("Diagnoseimport · keine Livewerte · "+case["diagnosis"]["source"])
            for key,row in case["diagnosis"]["readings"].items():
                result.append(f'{key} · {row["value"]} {row["unit"]}')
    result.append("Geprüft   ·   " + report["checked_utc"])
    return "\n".join(result)


def view_data(paths,manual,report,key,offset,text,mode):
    from .binary_view import pattern,inspect_page
    needle=pattern(text,mode) if text else None
    if not re.fullmatch(r"(?:0[xX])?[0-9A-Fa-f]{1,8}",offset):
        raise ValueError("Hex-Offset eingeben, z. B. 0x100.")
    start=int(offset,16)
    content,hits,more=inspect_page(paths[key],report["measured"][key],start,needle)
    label="Original" if key=="original" else "Vergleich"
    output=[label+"   /   Offset     Hex                                              ASCII",content]
    if needle:
        output.append("Treffer ab Dateianfang"+(" · erste 64" if more else ""))
        output.append("  ".join(f"{hit:08X}" for hit in hits) or "Keine Treffer")
    return "\n".join(output)


def add_entry(paths,manual,report,key,source,dbpath):
    from .binary_view import register
    current=inspect(paths,manual,dbpath)
    if current["measured"]!=report["measured"]:
        raise ValueError("Dateien geändert. Erneut prüfen.")
    dbpath.parent.mkdir(parents=True,exist_ok=True)
    register(dbpath,current["measured"][key],manual,source)
    return inspect(paths,manual,dbpath)


class EcuFiles(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("KM · ECU-Dateien")
        self.resize(960, 670)
        self.dbpath=Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation))/"KM"/"BMW-Toolkit"/"ecu-references-v1.sqlite3"
        self.paths, self.fields, self.buttons = {}, {}, {}
        self.task = self.report = None
        box = QVBoxLayout(self)
        box.setSpacing(8)
        title = QLabel("ECU-DATEIEN    /    LOKALE PRÜFUNG")
        title.setStyleSheet("font-size:18px;font-weight:bold;")
        box.addWidget(title)
        box.addWidget(QLabel("Nur autorisierte Dateien aus lokalen, nicht synchronisierten Ordnern verwenden."))
        for role, name in (("original", "Original wählen"), ("comparison", "Vergleich wählen")):
            row = QHBoxLayout()
            box.addLayout(row)
            btn = QPushButton(name)
            btn.setMinimumWidth(170)
            btn.clicked.connect(lambda _, key=role: self.pick(key))
            row.addWidget(btn)
            self.buttons[role] = btn
            label = QLabel()
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            row.addWidget(label, 1)
            self.fields[role] = label
        box.addWidget(QLabel("Manuelle Angaben   ·   optional, ungeprüft und im Bericht sichtbar"))
        row = QHBoxLayout()
        box.addLayout(row)
        self.manual = {}
        for key in ("ECU", "HW", "SW"):
            field = QLineEdit()
            field.setPlaceholderText(key)
            field.setAccessibleName(key)
            field.setMaxLength(80)
            field.textChanged.connect(self.invalidate)
            row.addWidget(field)
            self.manual[key] = field
        row=QHBoxLayout()
        box.addLayout(row)
        self.which=QComboBox()
        self.which.addItems(["Original","Vergleich"])
        self.offset=QLineEdit("0")
        self.offset.setPlaceholderText("Hex-Offset")
        self.offset.setMaximumWidth(120)
        self.mode=QComboBox()
        self.mode.addItems(["Hex","ASCII"])
        self.query=QLineEdit()
        self.query.setPlaceholderText("Suche optional · bis 64 Bytes")
        self.query.setMaxLength(192)
        self.show_page=QPushButton("Hex / Suche")
        self.show_page.clicked.connect(self.page)
        self.summary=QPushButton("Ergebnis")
        self.summary.clicked.connect(lambda:self.output.setPlainText(describe(self.report)))
        for widget in (self.which,QLabel("Offset 0x"),self.offset,self.mode,self.query,self.show_page,self.summary):
            row.addWidget(widget)
        row=QHBoxLayout()
        box.addLayout(row)
        self.source=QLineEdit()
        self.source.setPlaceholderText("Nachweisquelle der gewählten Datei · nur lokale Referenz, keine FIN")
        self.source.setMaxLength(120)
        self.add=QPushButton("Als Referenz speichern")
        self.add.clicked.connect(self.register)
        self.which.currentIndexChanged.connect(self.switch)
        row.addWidget(self.source,1)
        row.addWidget(self.add)
        self.output = QPlainTextEdit()
        self.output.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.output.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.output.setStyleSheet("font-family: Consolas, monospace; font-size: 13px;")
        self.output.setReadOnly(True)
        box.addWidget(self.output)
        row = QHBoxLayout()
        box.addLayout(row)
        for key, caption, callback in (
                ("check", "Dateien prüfen", self.check),
                ("case", "Akte anlegen", self.case_dialog),
                ("copy", "Kopien lokal sichern", lambda: self.write(True)),
                ("export", "JSON exportieren", lambda: self.write(False)),
                ("clear", "Leeren", self.clear)):
            btn = QPushButton(caption)
            btn.clicked.connect(callback)
            self.buttons[key] = btn
            row.addWidget(btn)
        box.addWidget(QLabel(NOTICE))
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.finish)
        self.clear()

    def case_dialog(self):
        from .case_file import Case
        dialog=Case(self)
        if dialog.exec()==QDialog.Accepted:
            self.report["case"]=dialog.record
            self.output.setPlainText(describe(self.report)+"\nAkte im Speicher. Jetzt exportieren. Neue Prüfung verwirft die Akte.")
            self.controls()

    def switch(self):
        self.source.clear()
        self.offset.setText("0")
        if self.report:self.output.setPlainText(describe(self.report))
        self.controls()

    def role(self):
        return "comparison" if self.which.currentIndex() else "original"

    def page(self):
        self.submit(view_data,self.report,self.role(),self.offset.text(),self.query.text(),self.mode.currentText())

    def register(self):
        self.submit(add_entry,self.report,self.role(),self.source.text(),self.dbpath)

    def clear(self):
        self.source.clear()
        self.query.clear()
        self.offset.setText("0")
        self.which.setCurrentIndex(0)
        self.paths.clear()
        for field in self.fields.values():
            field.setText("Nicht gewählt")
        for field in self.manual.values():
            field.clear()
        self.invalidate()

    def invalidate(self):
        self.report = None
        self.output.setPlainText("Dateien prüfen, um Größe und SHA-256 zu ermitteln.\nFür eine Akte beide Dateien und ECU, HW, SW angeben.")
        self.controls()

    def controls(self):
        for widget in [*self.manual.values(), *self.buttons.values(), self.which,self.offset,self.mode,self.query,self.source]:

            widget.setEnabled(self.task is None)
        ready=not self.task and bool(self.report)
        self.summary.setEnabled(ready)
        self.buttons["case"].setEnabled(ready and "comparison" in self.paths and all(w.text().strip() for w in self.manual.values()))
        self.add.setEnabled(ready and self.role() in self.paths and not self.report.get("case"))
        self.show_page.setEnabled(ready and self.role() in self.paths)
        self.buttons["check"].setEnabled(not self.task and "original" in self.paths)
        for key in ("copy", "export"):
            self.buttons[key].setEnabled(not self.task and bool(self.report))

    def pick(self, key):
        path = QFileDialog.getOpenFileName(self, "Lokale Datei wählen")[0]
        if path:
            self.source.clear()
            self.paths[key] = Path(path)
            self.fields[key].setText(Path(path).name[:90])
            self.invalidate()

    def submit(self, func, *args):
        self.output.setPlainText("Dateien werden lokal gelesen …")
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.task = self.pool.submit(func, self.paths.copy(),
                                     {k: w.text() for k, w in self.manual.items()}, *args)
        self.controls()
        self.timer.start()

    def check(self):
        self.submit(inspect,self.dbpath)

    def write(self, archive):
        if not self.report:
            return
        target = (QFileDialog.getExistingDirectory(self, "Lokaler Zielordner für unveränderte Kopien")
                  if archive else QFileDialog.getSaveFileName(self, "Neuer Prüfbericht", "KM-ECU.json", "JSON (*.json)")[0])
        if target:
            self.submit(save, self.report, Path(target), archive,self.dbpath)

    def finish(self):
        if not self.task.done():
            return
        self.timer.stop()
        try:
            result = self.task.result()
            if isinstance(result,str):
                self.output.setPlainText(result)
            elif isinstance(result, dict):
                self.report = result
                self.output.setPlainText(describe(result))
            else:
                self.output.setPlainText(describe(self.report) + "\nGespeichert · " + str(result))
        except Exception as exc:
            self.report = None
            message = ("Ziel existiert. Neuen Namen wählen." if isinstance(exc, FileExistsError)
                       else str(exc) if isinstance(exc, ValueError) else "Lokale Datei oder Zielordner nicht verfügbar.")
            self.output.setPlainText("Prüfung abgebrochen · " + message)
        finally:
            self.pool.shutdown(wait=False)
            self.task = None
            self.controls()

    def reject(self):
        if self.task is None:
            super().reject()

    def closeEvent(self, event):
        if self.task is None:
            super().closeEvent(event)
        else:
            event.ignore()
