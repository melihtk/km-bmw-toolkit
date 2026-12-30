"""KM desktop, read-only inputs. No vehicle transport or installer."""
import hashlib
from dataclasses import asdict
from datetime import datetime, timezone
import json
import re
from pathlib import Path
import sys
from xml.etree.ElementTree import ParseError

from PySide6.QtCore import Qt, QUrl, QProcess
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QLineEdit, QComboBox, QFileDialog, QHBoxLayout,
    QLabel, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from . import swe_evidence, cic_reference
from . import headunit_evidence as ev, tal_inventory as tal

FAMILIES = {
    "HU_NBT": ("NBT", "Klassisches NBT. ID4 allein unterscheidet NBT und NBT EVO nicht."),
    "HU_NBT2": ("NBT EVO", ev.V125["scope"]),
    "HU_ENTRYNAV2": ("EntryNav2", "Eigene Plattform. Ein Nachweis für EntryNav2 gilt nicht für NBT EVO."),
    "HU_MGU": ("iDrive 7 / 8", "MGU erkannt nur bei HU_MGU. Die Generation bleibt ohne weitere Daten offen."),
    "HU_CIC": ("CIC", "CIC-Variante und Ausstattung separat prüfen. Keine Übernahme von NBT-Einstellungen."),
    "HU_ENTRYNAV": ("EntryNav", "Ältere Plattform. EntryNav2-Pakete sind nicht zugeordnet."),
    "HU_ENTRY": ("Entry", "Eigene Plattform. Kein Nachweis für EntryNav2."),
}
from .cockpit import STYLE, COLORS, Source, Coupe, FileModel, icon, ProfileList
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (QFrame,QCheckBox,QListWidgetItem,QScrollArea,QTabWidget,
    QTableView,QHeaderView,QAbstractItemView,QSizePolicy)


def identify(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 256), b""):
            sha.update(chunk)
    digest = sha.hexdigest()
    if digest == "f267722dce1ec2a11910a79d4f2901853eb9137333ff1fdf7b01ed762ecd327f":
        return "GitHub-Quellarchiv wie hochgeladen · README entspricht v1.2.5 · SHA-256 " + digest
    name = next((n for n, v in ev.V125["sha256"].items() if v == digest), None)
    return (f"v1.2.5 · {name} identisch" if name else "Kein Treffer für v1.2.5") + " · SHA-256 " + digest


def button(layout, label, callback, primary=False):
    b = QPushButton(label)
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(lambda: callback())
    layout.addWidget(b)
    return b


def label(layout, value, style="hint"):
    item = QLabel(value)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setObjectName(style)
    item.setWordWrap(style not in ("caption","badge","counter","heading"))
    layout.addWidget(item)
    return item


from . import limits
from .limits import tooltip
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from PySide6.QtCore import QTimer,QEventLoop
from PySide6.QtWidgets import QProgressDialog

class Scan:
    def snapshot(self, key):
        path = self.paths[key]
        if not path.is_file():
            raise ValueError("Keine reguläre Datei.")
        with path.open("rb") as stream:
            raw = stream.read(ev.MAX_XML_BYTES + 1)
        if len(raw) > ev.MAX_XML_BYTES:
            raise ValueError("Datei größer als 16 MiB.")
        self.sources[key].update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        return raw

    def scan(self,paths,stop):
        limits.state.cancel=stop
        self.paths=paths
        self.checked=datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.sources={k:{"name":p.name} for k,p in paths.items()}
        self.tal_data=self.hu=self.comparison=None
        self.error=self.inventory=""
        parsed=raw_log=None
        cache,issues={},[]
        try:
            if "Log" in self.paths:
                try:
                    raw_log = self.snapshot("Log")
                except (OSError, ValueError) as e:
                    issues.append(f"Log nicht lesbar · {e}")
            if "SVT" in self.paths:
                try:
                    self.hu = ev.parse_svt_bytes(self.snapshot("SVT"))
                except (OSError, ValueError, ParseError, LookupError) as e:
                    self.error = f"SVT nicht auswertbar · {e}"
            if "TAL" in self.paths:
                try:
                    parsed = tal.parse_tal_bytes(self.snapshot("TAL"))
                    if "SWE" in self.paths:
                        result = tal.inspect_parsed(parsed, self.paths["SWE"], cache=cache)
                        self.tal_data = result.json_data()
                        self.tal_data["missing_names"] = [f.filename for row in result.rows
                                                          for f in row.files if f.status == "FEHLT"]
                        variants = {r.base_variant.upper() for row in result.rows for r in row.references}
                        summary = result.summary()["file_status"]
                        self.inventory = "   •   ".join(f"{k} {v}" for k,v in summary.items()) + "\n" + tal.format_report(result)
                    else:
                        n, refs, skipped = parsed
                        self.tal_data = {"lines": n, "file_status": None, "skipped": skipped,
                                         "references": {i.name:[asdict(r) for r in rows] for i,rows in refs.items()}}
                        variants = {r.base_variant.upper() for rows in refs.values() for r in rows}
                        self.inventory = f"{n} TAL-Zeilen · SWE-Ordner fehlt · Dateistatus offen\n"
                        self.inventory += "\n".join(f"{i.name}   {r.base_variant} {r.diag_address}   {r.kind}"
                                                    for i in refs for r in refs[i])
                        if skipped:
                            self.inventory += f"\nNicht geprüft: {skipped}"
                    if self.hu:
                        variant = self.hu.base_variant
                        message = ("in TAL-Referenzen genannt" if variant in variants else
                                   "NICHT eindeutig in TAL-Referenzen genannt")
                        self.inventory = f"{variant} {message} · nur Textvergleich\n" + self.inventory
                except (OSError, ValueError, ParseError, LookupError) as e:
                    self.inventory = f"TAL/SWE nicht auswertbar · {e}"
                    self.tal_data = {"error": self.inventory}
            if self.error:
                issues.append(self.error)
            if self.inventory and self.tal_data and "error" in self.tal_data:
                issues.append(self.inventory)
            self.comparison = swe_evidence.compare(
                self.hu, parsed, raw_log, self.paths.get("SWE"), cache, issues
            ) if any(k in self.paths for k in ("Log","SWE")) else None
            limits.checkpoint()
            if len(self.inventory)>2000000:
                raise ValueError("Bericht zu groß. Eingabe eingrenzen.")
        finally:
            del limits.state.cancel
        return self

class Manager(QWidget):
    def __init__(self, *, internal=False):
        super().__init__()
        self.setObjectName("root")
        self.internal=internal
        self.setWindowTitle("KM BMW Toolkit 2.3.0-rc19.1   /   Dateien und Diagnose")
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1260,screen.width()-24) if screen.width()>980 else 1210,
                    min(850,screen.height()-64) if screen.height()>700 else 800)
        self.setStyleSheet(STYLE)
        self.paths = {}
        self.sources = {}
        self.comparison = self.tal_data = self.checked = None
        self.hu = self.exported = None
        self.inventory = self.hash_note = self.error = ""
        self.last_result = None
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(204)
        outer.addWidget(rail)
        side = QVBoxLayout(rail)
        side.setContentsMargins(15,22,15,17)
        side.setSpacing(5)
        brand=label(side,"","brand")
        brand.setTextFormat(Qt.TextFormat.RichText)
        brand.setText('<i><span style="color:#ff3949">///</span> KM</i>  Toolkit')
        label(side,"BMW   /   RC19.1","caption")
        side.addSpacing(25)
        label(side,"HEADUNITS","caption")
        self.nav = ProfileList()
        self.nav.setSpacing(1)
        for name,_ in FAMILIES.values():
            self.nav.addItem(QListWidgetItem(icon("screen"),"  "+name))
        self.nav.setCurrentRow(1)
        self.nav.setAccessibleName("Ansichtsprofil")
        side.addWidget(self.nav,1)
        label(side,"WERKZEUGE","caption")
        for title,cb in [("SHA-256 prüfen",self.verify),("CarPlay-Quelle  ↗",self.source),("TXT im Editor  ↗",self.view)]:
            b=button(side,title,cb)
            b.setObjectName("quiet")
        self.viewer=b
        self.lab=button(side,"Instrumentenlabor ↗",self.open_lab)
        self.lab.setObjectName("quiet")
        self.lab.setVisible(internal)
        self.ecu_files=button(side,"ECU-Dateien",self.open_ecu_files)
        self.ecu_files.setObjectName("quiet")
        self.diagnosis=button(side,"Diagnose lesen",self.open_diagnosis)
        self.diagnosis.setObjectName("quiet")
        self.update_check=button(side,"Updates prüfen",self.check_release)
        self.update_check.setObjectName("quiet")
        side.addSpacing(8)
        self.reduce=QCheckBox("Bewegung reduzieren")
        self.prefs=QSettings("KM","BMW Toolkit RC3")
        self.reduce.setChecked(self.prefs.value("reduceMotion",False,type=bool))
        side.addWidget(self.reduce)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll,1)
        canvas=QWidget()
        canvas.setObjectName("canvas")
        canvas.setMinimumWidth(760)
        scroll.setWidget(canvas)
        main=QVBoxLayout(canvas)
        main.setContentsMargins(24,17,24,14)
        main.setSpacing(10)
        bar=QHBoxLayout()
        main.addLayout(bar)
        label(bar,"ARBEITSBEREICH    /    DATEIPRÜFUNG","caption")
        bar.addStretch()
        label(bar,"●   OFFLINE    ·    NICHT VERBUNDEN","badge")
        panel=QFrame()
        panel.setObjectName("panel")
        hero=QHBoxLayout(panel)
        hero.setContentsMargins(18,8,10,8)
        details=QVBoxLayout()
        details.setSpacing(4)
        hero.addLayout(details,6)
        self.title=label(details,"","title")
        self.code=label(details,"","code")
        self.info=label(details,"")
        self.car=Coupe()
        hero.addWidget(self.car,5)
        main.addWidget(panel)
        self.status=label(main,"","status")
        actions=QHBoxLayout()
        main.addLayout(actions)
        label(actions,"Datenquellen","heading")
        self.total=label(actions,"")
        actions.addStretch()
        self.reset=button(actions,"Zurücksetzen",self.clear)
        self.check=button(actions,"Erneut prüfen",self.reload,True)
        row=QHBoxLayout()
        main.addLayout(row)
        self.inputs={}
        for key,caption,hint in [("SVT","SVT","Ist-Stand · XML"),("TAL","TAL","Referenzen · XML"),
                                 ("Log","Log / SGBMID","Log oder Suchliste"),("SWE","SWE","Lokaler Ordner")]:
            b=Source(key,caption,hint)
            self.inputs[key]=b
            b.clicked.connect(lambda checked=False,k=key:self.choose(k))
            row.addWidget(b,1)
        self.files=QLabel(self)
        self.files.setTextFormat(Qt.PlainText)
        self.files.hide()
        self.observed=QWidget()
        row=QHBoxLayout(self.observed)
        row.setContentsMargins(0,0,0,0)
        main.addWidget(self.observed)
        label(row,"Manuell abgelesen")
        self.hmi=QComboBox()
        self.hmi.addItems(["offen","ID4","ID5","ID6"])
        self.hmi.setAccessibleName("iDrive-Version")
        row.addWidget(self.hmi)
        self.istep=QLineEdit()
        self.istep.setPlaceholderText("I-Step · F020-JJ-MM-NNN")
        self.software=QLineEdit()
        self.software.setPlaceholderText("NBTevo-Software")
        for field in (self.istep,self.software):
            row.addWidget(field,1)
            field.textChanged.connect(self.render)
        self.cic_variant = QComboBox()
        self.cic_version = QComboBox()
        for field, items in ((self.cic_variant, cic_reference.VARIANTS),
                             (self.cic_version, cic_reference.VERSIONS)):
            field.addItems(items)
            field.setAccessibleName(items[0].replace(" offen", "") + " (manuell)")
            row.addWidget(field)
            field.currentIndexChanged.connect(self.render)
        self.tabs=QTabWidget()
        self.tabs.setMinimumHeight(235)
        main.addWidget(self.tabs,1)
        results=QWidget()
        self.tabs.addTab(results,"Dateiabgleich")
        self.body=QPlainTextEdit()
        self.body.setReadOnly(True)
        self.tabs.addTab(self.body,"Vollständiger Bericht")
        area=QVBoxLayout(results)
        area.setContentsMargins(13,10,13,10)
        area.setSpacing(7)
        self.summary=QHBoxLayout()
        area.addLayout(self.summary)
        self.numbers={}
        for state,color in COLORS.items():
            item=label(self.summary,"","counter")
            item.setStyleSheet("color:"+color)
            self.numbers[state]=item
        self.search=QLineEdit()
        self.search.setPlaceholderText("Dateiname suchen")
        self.search.setAccessibleName("Dateiname suchen")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(190)
        self.summary.addWidget(self.search)
        self.filter=QComboBox()
        self.filter.setAccessibleName("Statusfilter")
        self.filter.addItems(["Alle Befunde"]+[s.capitalize() for s in COLORS])
        self.summary.addWidget(self.filter)
        self.filter.setMinimumWidth(145)
        self.note=label(area,"")
        self.note.setStyleSheet("color:#efbc65")
        self.empty=QLabel()
        self.empty.setTextFormat(Qt.PlainText)
        self.empty.setObjectName("heading")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        self.welcome=QWidget()
        box=QVBoxLayout(self.welcome)
        box.addStretch()
        self.empty.setParent(self.welcome)
        box.addWidget(self.empty)
        self.instruction=label(box,"Eine Quelle genügt zum Start. Für den Dateiabgleich den lokalen SWE-Ordner ergänzen.")
        self.instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.example=button(box,"Testliste öffnen",self.open_list)
        box.setAlignment(self.example,Qt.AlignmentFlag.AlignHCenter)
        self.list_path=Path(__file__).resolve().parents[1]/"tests"/"fixtures"/"demo.txt"
        self.example.setToolTip("15 Suchnamen · keine bestätigte TAL oder Fehlermeldung")
        box.addStretch()
        area.addWidget(self.welcome,1)
        self.table=QTableView()
        self.model=FileModel(self.table)
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(33)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1,134)
        self.table.setColumnWidth(2,126)
        self.table.setColumnWidth(3,177)
        area.addWidget(self.table,1)
        self.detail=label(area,"")
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.table.selectionModel().currentRowChanged.connect(self.show_detail)
        self.search.textChanged.connect(self.filter_rows)
        self.filter.currentIndexChanged.connect(self.filter_rows)
        foot=QHBoxLayout()
        main.addLayout(foot)
        self.notice=label(foot,"Gesamten Bericht exportieren")
        foot.setStretch(0,1)
        self.save=button(foot,"TXT exportieren",self.export)
        self.json_save=button(foot,"JSON exportieren",lambda:self.export(True))
        self.nav.currentRowChanged.connect(self.render)
        self.nav.currentRowChanged.connect(lambda *_:self.car.play(self.reduce.isChecked()))
        self.hmi.currentIndexChanged.connect(self.render)
        self.reduce.toggled.connect(self.motion_settings)
        self.motion_settings(self.reduce.isChecked(),False)
        self.render()

    def open_list(self):
        self.paths["Log"]=self.list_path
        self.reload()
        self.tabs.setCurrentIndex(0)

    def motion_settings(self,checked,persist=True):
        if persist:
            self.prefs.setValue("reduceMotion",checked)
        self.nav.reduced=checked
        if checked:
            self.nav.position_marker(instant=True)
            self.car.play(True)
        for b in self.inputs.values():
            b.reduced=checked
            if checked:
                b.anim.stop()
                b.set_amount(0.)

    def show_detail(self,current,*_):
        if not current.isValid() or current.row()>=len(self.model.rows):
            return
        row=self.model.rows[current.row()]
        origins=[]
        for o in row["origins"]:
            origins.append({"Log":"Log Z. "+str(o.get("line","")), "SVT":"SVT "+o.get("variant",""),
                            "TAL":"TAL "+o.get("tal_line","")+" "+o.get("kind","")}[o["source"]])
        parts=[row["id"],", ".join(dict.fromkeys(origins)),row["note"]]
        if row["other_versions"]:
            parts.append("Kein Ersatz · "+", ".join(row["other_versions"]))
        text="   /   ".join(filter(None,parts))
        self.detail.setText(text[:200]+(" …" if len(text)>200 else ""))
        self.detail.setToolTip(tooltip(text))

    def filter_rows(self,*_):
        rows=(self.comparison or {}).get("files",[])
        term=self.search.text().strip().casefold()
        status=self.filter.currentText().upper() if self.filter.currentIndex() else ""
        visible=[r for r in rows if (not status or r["status"]==status) and term in r["filename"].casefold()]
        self.model.select(visible)
        self.table.setVisible(bool(visible))
        self.welcome.setVisible(not visible)
        self.example.setVisible(self.internal and not self.paths and self.list_path.is_file())
        self.instruction.setVisible(not self.paths)
        self.detail.setVisible(bool(visible))
        if visible:
            self.table.selectRow(0)
        else:
            self.empty.setText("Kein Treffer für diesen Filter." if rows else
                "SVT, TAL oder eine Suchliste auswählen" if not self.paths else
                "Quellen prüfen · Details im vollständigen Bericht")
        if visible and not self.table.currentIndex().isValid():
            self.show_detail(self.model.index(0,0))

    def refresh_panel(self):
        self.total.setText(f"  {len(self.paths)} ausgewählt")
        for key,b in self.inputs.items():
            b.bind(self.paths.get(key))
        self.observed.setVisible(bool(self.hu))
        data=self.comparison or {}
        rows=data.get("files",[])
        for s,item in self.numbers.items():
            item.setText((str(data["counts"].get(s,0)) if rows and (s=="OFFEN" or data["missing_names"] is not None) else "—")+"  "+s.capitalize())
        for field in (self.search,self.filter):
            field.setEnabled(bool(rows))
        notes=data.get("notes",[])
        msg=""
        if notes:
            msg=notes[0][:125]+(f"   ·   +{len(notes)-1} im Bericht" if len(notes)>1 else "")
        elif rows:
            msg="Nur Dateinamen geprüft. Andere Versionen sind kein Ersatz."
        elif not self.paths:
            msg=""
        if self.sources.get("Log",{}).get("sha256")=="d5642101ed45d5e398c20ef66c9f3cf9085070198e96a536e91962ebada595eb":
            msg="Testliste · kein bestätigter Bedarf. "+msg
        self.note.setText(msg)
        self.note.setStyleSheet("color:#efbc65" if notes else "color:#aeb5c1")
        self.note.setVisible(bool(msg))
        self.notice.setText("Gesamter Bericht · unabhängig vom Filter" if self.save.isEnabled() else "Fahrzeugprüfung offen")
        if self.comparison is not self.last_result:
            self.search.clear()
            self.filter.setCurrentIndex(0)
            self.last_result=self.comparison
            self.filter_rows()
        elif not rows:
            self.filter_rows()

    def clear(self):
        self.tabs.setCurrentIndex(0)
        self.paths.clear()
        self.hash_note = ""
        self.reload()

    def choose(self, key):
        path = (QFileDialog.getExistingDirectory(self, "PSdZData / swe") if key == "SWE"
                else QFileDialog.getOpenFileName(self, key + " importieren", "", "Log oder Liste (*.log *.txt *.csv *.trc);;Alle Dateien (*)" if key == "Log" else "XML (*.xml *.XML)")[0])
        if path:
            if key == "SVT":
                self.reset_observations()
            self.paths[key] = Path(path)
            self.reload()
            self.tabs.setCurrentIndex(0 if (self.comparison or {}).get("files") else 1)

    def reset_observations(self):
        for item in (self.hmi, self.istep, self.software, self.cic_variant, self.cic_version):
            item.blockSignals(True)
            if isinstance(item, QComboBox):
                item.setCurrentIndex(0)
            else:
                item.clear()
            item.blockSignals(False)

    def reload(self):
        if getattr(self,"_scanning",False):return
        self._scanning=True
        self._failed_scan=False
        old=self.hu
        previous=self.sources.get("SVT",{}).get("sha256")
        stop=Event()
        bar=QProgressDialog("Lokale Dateien werden geprüft","Abbrechen",0,0,self)
        bar.setWindowModality(Qt.ApplicationModal)
        bar.setMinimumDuration(0)
        bar.canceled.connect(stop.set)
        loop=QEventLoop()
        timer=QTimer()
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                task=pool.submit(Scan().scan,dict(self.paths),stop)
                timer.timeout.connect(lambda: loop.quit() if task.done() else None)
                timer.start(20)
                bar.setValue(0)
                if not task.done():loop.exec()
                timer.stop()
                result=task.result()
                if stop.is_set():raise limits.Cancelled()
                for key in ("sources","checked","hu","error","inventory","comparison","tal_data"):
                    setattr(self,key,getattr(result,key))
        except (limits.Cancelled,ValueError,OSError,RuntimeError) as err:
            self._failed_scan=True
            self.sources={}
            self.checked=""
            self.hu=self.tal_data=self.comparison=None
            self.error="Prüfung abgebrochen." if isinstance(err,limits.Cancelled) else "Prüfung beendet · "+str(err)[:250]
            self.inventory=self.error
        finally:
            timer.stop()
            bar.blockSignals(True)
            bar.close()
            bar.deleteLater()
            self._scanning=False
        if self.hu!=old or not self.hu or previous!=self.sources.get("SVT",{}).get("sha256"):
            self.reset_observations()
        if self.hu:self.nav.setCurrentRow(list(FAMILIES).index(self.hu.base_variant))
        self.render()
        if stop.is_set():
            self.save.setEnabled(False)
            self.json_save.setEnabled(False)

    def render(self, *_):
        self.exported = None
        self.viewer.setEnabled(False)
        self.viewer.setToolTip("Nach TXT-Export unter Windows verfügbar")
        self.save.setText("TXT exportieren")
        self.json_save.setText("JSON exportieren")
        self.json_save.setToolTip("Strukturierten Prüfbericht speichern")
        key = list(FAMILIES)[self.nav.currentRow()]
        title, hint = FAMILIES[key]
        self.title.setText(title)
        self.code.setText("ANSICHT    /    "+key)
        self.info.setText(hint)
        matched = self.hu and key == self.hu.base_variant
        cic = bool(matched and key == "HU_CIC")
        for field in (self.cic_variant, self.cic_version):
            field.setVisible(cic)
        self.hmi.setVisible(not cic)
        self.software.setVisible(not cic)
        self.hmi.setEnabled(bool(matched and key == "HU_NBT2"))
        self.istep.setEnabled(bool(matched))
        self.software.setEnabled(self.hmi.isEnabled())
        self.files.setText("    |    ".join(k + " · " + (self.paths[k].name if k in self.paths else "—")
                                            for k in self.inputs))
        self.files.setToolTip(tooltip("\n".join(str(p) for p in self.paths.values())))
        self.check.setEnabled(bool(self.paths))
        state = self.error or "Keine SVT geladen · Profilansicht"
        report = []
        step = self.istep.text().strip().upper()
        software = self.software.text().strip().upper()
        issues = []
        if step and not re.fullmatch(r"[A-Z0-9]{4}-[0-9]{2}-(?:0[1-9]|1[0-2])-[0-9]{3}", step):
            issues.append("I-Step-Format prüfen, z. B. F020-JJ-MM-NNN")
        if software and not re.fullmatch(r"NBTEVO_[A-Z][0-9]{5}[A-Z]", software):
            issues.append("NBTevo-Version prüfen, Format NBTevo_A12345B")
            software = ""
        data = None
        if self.hu:
            state = "SVT · " + self.hu.base_variant + "    /    Adresse " + ", ".join(self.hu.diagnostic_addresses)
            if not matched:
                state += "    /    Abweichendes Ansichtsprofil"
            hmi = self.hmi.currentText() if self.hmi.currentIndex() else ""
            data = ev.report(self.hu, hmi, software)
            if matched:
                state += "    /    v1.2.5 · " + ev.release_status(key, hmi)
            report.append(ev.format_report(data))
        self.status.setText(" · ".join(issues) if issues else state)
        self.status.setStyleSheet("color:#ffc081" if issues or self.error or "NICHT PASSEND" in state else "")
        self.record = {"schema":"km.desktop/2.1", "version":"2.3.0-rc19.1", "swe_comparison":self.comparison, "checked_utc": self.checked,
                       "sources": self.sources, "svt": data, "svt_error": self.error or None,
                       "tal": self.tal_data, "istep_manual": step or None,
                       "reference_comparison": self.hash_note or None,
                       "live_check": None, "compatibility_verified": False,
                       "vehicle_assignment_verified": False}
        if set(self.paths) == {"SWE"}:
            report.append("SWE ausgewählt · SVT, TAL oder Log laden.")
        if self.inventory:
            report.insert(0, "TAL   /   Separater Dateibefund, Fahrzeugzuordnung offen\n" + self.inventory)
        if self.comparison and set(self.paths) != {"SWE"}:
            report.insert(0, swe_evidence.format_report(self.comparison))
        if self.hash_note:
            report.insert(0, self.hash_note + "\nNur Dateivergleich. Keine Ausführung.")
        if not report:
            report.append("01   SVT-Ist auswählen, um die Headunit zu bestimmen.\n\n"
                          "02   TAL, E-Sys-Log oder SGBMID-Liste und lokalen swe-Ordner auswählen.\n\n"
                          "03   Mit Prüfen die Dateien erneut einlesen.\n\n"
                          "Die Profilliste ändert keine Zuordnung. "
                          "Der aktuelle Stand bleibt offen.")
        if self.paths:
            report.append("Prüfzeit UTC · " + self.checked + "\nI-Step (manuell) · " + (step or "offen") +
                          "\n" + "\n".join(k + " SHA-256 · " + v["sha256"] for k,v in self.sources.items() if "sha256" in v))
        if self.sources.get("Log",{}).get("sha256")=="d5642101ed45d5e398c20ef66c9f3cf9085070198e96a536e91962ebada595eb":
            self.record["list_provenance"]="Testliste · kein bestätigter Bedarf"
            report.insert(0,self.record["list_provenance"])
        if self.hu and self.hu.base_variant == "HU_CIC":
            result = cic_reference.assess(self.cic_variant.currentText(), self.cic_version.currentText())
            self.record["cic_reference"] = result
            report.insert(0, cic_reference.describe(result))
        self.body.setPlainText("\n\n".join(report))
        self.save.setEnabled(bool(self.paths or self.hash_note) and not issues and not getattr(self,"_failed_scan",False))
        self.json_save.setEnabled(self.save.isEnabled())
        self.refresh_panel()

    def verify(self):
        path = QFileDialog.getOpenFileName(self, "Nur SHA-256 vergleichen", "", "Referenz (*.exe *.zip)")[0]
        if path:
            try:
                self.hash_note = Path(path).name + " · " + identify(Path(path))
            except OSError as e:
                self.hash_note = str(e)
            self.render()
            self.tabs.setCurrentIndex(1)

    def export(self, structured=False):
        ext = ".json" if structured else ".txt"
        name = QFileDialog.getSaveFileName(self, "Neuer Bericht", "KM-Befund"+ext, "Bericht (*"+ext+")")[0]
        if not name:
            return
        try:
            path = Path(name).with_suffix(ext).absolute()
            if "SWE" in self.paths and path.resolve().is_relative_to(self.paths["SWE"].resolve()):
                raise ValueError("Außerhalb des SWE-Ordners speichern.")
            if structured:
                with path.open("x", encoding="utf-8") as f:
                    json.dump(self.record, f, indent=2, ensure_ascii=False)
                self.json_save.setToolTip(tooltip(path))
                self.notice.setText("JSON gespeichert · "+path.name[:38])
                return
            with path.open("x", encoding="utf-8-sig") as f:
                f.write("KM BMW Toolkit · Offline · Fahrzeugprüfung offen\n" + self.files.text() +
                        "\n" + self.status.text() + "\n\n" + self.body.toPlainText())
            self.exported = path
            self.viewer.setEnabled(self.editor() is not None)
            self.viewer.setToolTip(tooltip(path))
            self.notice.setText("TXT gespeichert · "+path.name[:38])
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Speichern fehlgeschlagen", tooltip(e))

    @staticmethod
    def editor():
        if sys.platform == "win32":
            import ctypes
            buf = ctypes.create_unicode_buffer(32768)
            if ctypes.windll.kernel32.GetSystemDirectoryW(buf, len(buf)):
                path = Path(buf.value) / "notepad.exe"
                if path.is_file():
                    return path
        return None

    def view(self):
        editor = self.editor()
        if editor and self.exported and self.exported.is_file():
            ok, _ = QProcess.startDetached(str(editor), [str(self.exported)])
            if ok:
                return
        QMessageBox.warning(self, "Editor", "Windows-Editor oder Bericht nicht verfügbar.")

    def check_release(self):
        from . import releases
        from urllib.error import HTTPError
        if getattr(self,"_scanning",False) or QApplication.overrideCursor() is not None or self.paths:
            QMessageBox.information(self,"Update","Zuerst die Dateiprüfung abschließen und Auswahl leeren.")
            return
        if QMessageBox.question(self,"KM "+releases.VERSION,
            "Fahrzeug getrennt und alle Arbeiten beendet? Nur öffentliche KM-Versionsdaten von GitHub abrufen.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)!=QMessageBox.Yes:
            return
        self.update_check.setEnabled(False)
        try:
            try:
                info=releases.latest()
            except HTTPError as err:
                message="Keine öffentliche Version abrufbar." if err.code==404 else "GitHub nicht verfügbar."
                return QMessageBox.information(self,"Update",message)
            except (OSError,ValueError,RecursionError):
                return QMessageBox.warning(self,"Update","Offline oder kein verifizierbares KM-Paket. Keine Änderung.")
            if not info:
                return QMessageBox.information(self,"Update","Keine neuere stabile Version.")
            from PySide6.QtWidgets import QProgressDialog
            import os, subprocess, tempfile
            details=QMessageBox(self)
            details.setTextFormat(Qt.PlainText)
            details.setWindowTitle("KM "+info["version"])
            details.setText(info["page"]+"\n"+info["notes"]+"\n\nSHA-256 "+info["sha"])
            allowed=bool(releases.TRUSTED_SIGNERS and os.name=="nt" and getattr(sys,"frozen",False))
            if allowed:
                details.setInformativeText("Signiertes KM-Setup herunterladen und prüfen?")
                details.setStandardButtons(QMessageBox.Yes|QMessageBox.No)
                details.setDefaultButton(QMessageBox.No)
                if details.exec()!=QMessageBox.Yes:
                    return
                bar=QProgressDialog("KM-Download","Abbrechen",0,100,self)
                bar.setWindowModality(Qt.ApplicationModal)
                bar.setAutoClose(False)
                bar.setAutoReset(False)
                bar.show()
                def progress(done,total):
                    bar.setValue(int(done*100/total))
                    if bar.wasCanceled():
                        raise ValueError("Abbruch")
                try:
                    path=releases.stage(info,Path(os.environ["LOCALAPPDATA"])/"KM-Updates",progress)
                except Exception:
                    QMessageBox.warning(self,"Update","Abgebrochen oder Prüfung fehlgeschlagen. Installation unverändert.")
                    return
                finally:
                    bar.close()
                if self.paths or getattr(self,"_scanning",False) or QMessageBox.question(self,"Geprüftes KM-Setup",
                    "Fahrzeug weiterhin getrennt und alle Arbeiten beendet? KM schließen und Setup starten?",
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                    return
                try:
                    releases.launch(path,info)
                    self.close()
                except (OSError,ValueError,subprocess.SubprocessError):
                    QMessageBox.warning(self,"Update","Setup nicht gestartet. Vorversion bleibt erhalten.")
                return
            details.setInformativeText("Automatische Installation gesperrt. Windows-Build mit freigegebenem Signaturzertifikat erforderlich.")
            details.exec()
            if QMessageBox.question(self,"KM "+info["version"],
                info["page"]+"\nSHA-256 "+info["sha"]+"\nBereits lokal gespeichertes Setup prüfen?",
                QMessageBox.Yes | QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                return
            file=QFileDialog.getOpenFileName(self,"KM-Setup prüfen","","Windows (*.exe)")[0]
            if file:
                try:
                    ok=releases.verify(file,info)
                except OSError:
                    ok=False
                if ok:
                    QMessageBox.information(self,"Datei stimmt überein","SHA-256 entspricht dem GitHub-Release. Herausgebersignatur separat prüfen. Kein automatischer Start.")
                else:
                    QMessageBox.warning(self,"Abbruch","Paket oder Prüfsumme abweichend. Nicht installieren.")
        finally:
            self.update_check.setEnabled(True)

    def open_ecu_files(self):
        from .ecu_files import EcuFiles
        EcuFiles(self).exec()

    def open_diagnosis(self):
        from .diagnosis import Reader
        Reader(self).exec()

    def open_lab(self):
        if not self.internal:return
        from . import dashboard
        import tempfile
        try:
            path = Path(tempfile.mkdtemp(prefix="km-lab-")) / "Instrumentenlabor.html"
            dashboard.export("evo4", path)
            url = QUrl.fromLocalFile(str(path))
            url.setFragment("e92")
            if not QDesktopServices.openUrl(url):
                raise OSError("Lokalen Browser öffnen und diese Datei auswählen · " + str(path))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Instrumentenlabor", tooltip(exc))

    def source(self):
        if not QDesktopServices.openUrl(QUrl(ev.RELEASE)):
            QMessageBox.warning(self, "Externe Quelle", ev.RELEASE)


def run(smoke=False):
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    from .home import Home
    window = Home(Manager())
    window.show()
    if smoke:
        from PySide6.QtCore import QTimer
        def probe():
            ok = window.isVisible() and window.manager.nav.count() == len(FAMILIES) and not window.manager.hu and window.currentIndex()==0
            ok = ok and window.link.phase == "idle" and not window.link.last.isEnabled()
            ok = ok and all(b.isVisible() and b.isEnabled() for b in (window.f22, window.scan, window.obd))
            try:
                from .workshop import Workshop
                d=Workshop(window)
                from .casebook import CaseBook,Snapshots
                from . import records,archive
                ok=ok and d.book.isEnabled() and not d.current and not d.json.isEnabled() and not d.pdf.isEnabled()
                from .drive_ui import Drive
                host=Drive(d)
                host.show()
                host.tabs.button(2).click()
                ok=ok and host.frame is None and host.active==2 and host.dial.reading.number is None
                host.grab()
                host.close()
                from .f22_ui import F22
                enet=F22(d)
                enet.show()
                enet.grab()
                ok=ok and not enet.go.isEnabled() and enet.pending is None and enet.gateway is None
                enet.close()
                from .ecu_scan_ui import EcuScan
                scan=EcuScan(d)
                scan.show()
                scan.grab()
                ok=ok and not scan.go.isEnabled() and scan.pending is None and not scan.save.isEnabled()
                scan.close()
                d.close()
            except Exception:
                ok=False
            print("GUI smoke:", "OK" if ok else "FEHLER", window.manager.nav.count(), "Profile")
            app.exit(0 if ok else 5)
        QTimer.singleShot(200, probe)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
