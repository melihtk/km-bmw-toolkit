"""Read-only TAL reference and exact local SWE filename inventory (no compatibility verdict)."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET


PARTS = {"BTLD": ("bin", "xml"), "IBAD": ("bin", "xml"), "SWFL": ("bin", "xml"), "CAFD": ("caf",)}
FIELDS = {"processClass", "id", "mainVersion", "subVersion", "patchVersion"}
FIELD_CASEFOLDS = {field.casefold() for field in FIELDS}
IDENTIFIER_TAGS = {"sgmid", "sgbmid", "sgbmidentifier", "partidentification"}
ACTIONS = {"blFlash", "swDeploy", "cdDeploy"}
MAX_XML_BYTES = 16 * 1024 * 1024
DISCLAIMER = (
    "Nur lokale Dateinamenprüfung für BTLD/IBAD/SWFL/CAFD-Referenzen. "
    "Keine Aussage zu Dateiinhalten, Signaturen, Freigaben, Hardwarekompatibilität, "
    "tatsächlichem Softwarebedarf oder Ausführbarkeit. Keine Flash-Funktion."
)


from . import limits

class _NoDTD(limits.Bounded):
    def doctype(self, name, pubid, system):
        raise ValueError("DOCTYPE/DTD wird nicht verarbeitet.")


def _local(name: str) -> str:
    return name.rsplit("}", 1)[-1]


def _clean_label(value: str) -> str:
    return " ".join(value.split())


@dataclass(frozen=True, order=True)
class Identifier:
    process_class: str
    id: str
    main: str
    sub: str
    patch: str

    @property
    def version(self) -> str:
        return "_".join((self.main, self.sub, self.patch))

    @property
    def name(self) -> str:
        return f"{self.process_class}_{self.id}_{self.version}"

    def filenames(self) -> tuple[str, ...]:
        return tuple(
            f"{self.process_class.lower()}_{self.id.lower()}.{extension}.{self.version}"
            for extension in PARTS[self.process_class]
        )


@dataclass(frozen=True)
class Reference:
    kind: str
    tal_line: str
    base_variant: str
    diag_address: str
    xml_path: str


@dataclass(frozen=True)
class FileResult:
    filename: str
    status: str
    matches: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Result:
    identifier: Identifier
    references: tuple[Reference, ...]
    files: tuple[FileResult, ...]

    @property
    def status(self) -> str:
        statuses = {file.status for file in self.files}
        if "MEHRDEUTIG" in statuses:
            return "MEHRDEUTIG"
        if "FEHLT" in statuses:
            return "FEHLT"
        return "VORHANDEN"


@dataclass(frozen=True)
class Report:
    tal_line_count: int
    skipped_classes: dict[str, int]
    rows: tuple[Result, ...]

    @property
    def complete(self) -> bool:
        return bool(self.rows) and all(row.status == "VORHANDEN" for row in self.rows)

    def summary(self) -> dict:
        states = ("VORHANDEN", "FEHLT", "MEHRDEUTIG")
        items = Counter(row.status for row in self.rows)
        files = Counter(file.status for row in self.rows for file in row.files)
        return {
            "tal_lines": self.tal_line_count,
            "references": sum(len(row.references) for row in self.rows),
            "identifiers": len(self.rows),
            "identifier_status": {state: items[state] for state in states},
            "file_status": {state: files[state] for state in states},
            "other_process_classes_not_checked": self.skipped_classes,
            "all_listed_names_found": self.complete,
            "compatibility_verified": False,
        }

    def json_data(self) -> dict:
        return {
            "scope": DISCLAIMER,
            "summary": self.summary(),
            "results": [
                {**asdict(row), "name": row.identifier.name, "status": row.status}
                for row in self.rows
            ],
        }


def _read_fields(element: ET.Element, label: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for child in element:
        key = _local(child.tag)
        if key not in FIELDS:
            if key.casefold() in FIELD_CASEFOLDS:
                raise ValueError(f"Nicht unterstützte XML-Feldschreibweise {key} in {label}.")
            continue
        if key in fields or len(child):
            raise ValueError(f"Mehrdeutiges XML-Feld {key} in {label}.")
        fields[key] = (child.text or "").strip()
    return fields


def _identifier(fields: dict[str, str], label: str) -> Identifier:
    if not FIELDS <= fields.keys():
        missing = ", ".join(sorted(FIELDS - fields.keys()))
        raise ValueError(f"Unvollständige SGBM-Referenz in {label}: {missing} fehlt.")
    ident = fields["id"]
    if not re.fullmatch(r"[0-9a-fA-F]{8}", ident):
        raise ValueError(f"Ungültige SGBM-ID in {label}; acht Hex-Zeichen erwartet.")
    versions = tuple(fields[key] for key in ("mainVersion", "subVersion", "patchVersion"))
    if not all(re.fullmatch(r"[0-9]{1,3}", part) for part in versions):
        raise ValueError(f"Ungültige oder nicht vollständige Versionsangabe in {label}.")
    return Identifier(fields["processClass"].upper(), ident.upper(),
                      *(part.zfill(3) for part in versions))


def parse_tal(tal: Path) -> tuple[int, dict[Identifier, list[Reference]], dict[str, int]]:
    """Only documented explicit same-element field tuples, never infer missing versions."""
    with Path(tal).open("rb") as source:
        raw = source.read(MAX_XML_BYTES + 1)
    return parse_tal_bytes(raw)


def parse_tal_bytes(raw: bytes):
    if len(raw) > MAX_XML_BYTES:
        raise ValueError("TAL-XML ist größer als 16 MiB; nicht verarbeitet.")
    root = ET.fromstring(raw, parser=ET.XMLParser(target=_NoDTD()))
    if _local(root.tag) != "tal":
        raise ValueError("Kein unterstütztes TAL-XML (Wurzelelement tal erwartet).")
    refs: dict[Identifier, list[Reference]] = defaultdict(list)
    skipped: Counter[str] = Counter()
    line_count = 0

    # Each entry carries the enclosing TAL line and ancestry, without assembling fields
    # from separate elements. This also keeps source/reference context after deduplication.
    stack: list[tuple[ET.Element, tuple[str, ...], tuple[str, str, str] | None]] = [(root, (), None)]
    while stack:
        limits.checkpoint()
        element, ancestors, line = stack.pop()
        tag = _local(element.tag)
        path = (*ancestors, tag)
        if tag == "talLine":
            if line is not None:
                raise ValueError("Verschachtelte talLine wird nicht unterstützt.")
            line_count += 1
            line = (
                _clean_label(element.get("id", "")) or f"#{line_count}",
                _clean_label(element.get("baseVariant", "")),
                _clean_label(element.get("diagAddress", element.get("dagAddress", ""))),
            )
            if not line[2]:
                children = [c for c in element if _local(c.tag) == "diagnosticAddress"]
                if len(children) == 1:
                    line = (*line[:2], _clean_label(children[0].get("physicalOffset", "")))
        label = "/".join(path)
        if len(label)>1024: raise ValueError("XML-Pfad zu lang.")
        if line:
            label += f" (talLine {line[0]})"
        if any(_local(attr).casefold() == "processclass" for attr in element.attrib):
            raise ValueError(f"Attribut-SGBM-Format nicht unterstützt: {label}.")
        fields = _read_fields(element, label)
        if "processClass" in fields:
            process_class = fields["processClass"].upper()
            if not process_class:
                raise ValueError(f"Leere Prozessklasse in {label}.")
            if line is None:
                raise ValueError(f"SGBM-Referenz außerhalb einer talLine: {label}.")
            if process_class in PARTS:
                ident = _identifier(fields, label)
                if any("expected" in name.casefold() for name in path):
                    kind = "ERWARTET"
                elif any(name in ACTIONS or name.removesuffix("TA") in ACTIONS for name in ancestors):
                    kind = "TRANSAKTIONSREFERENZ"
                else:
                    kind = "SONSTIGE_REFERENZ"
                refs[ident].append(Reference(kind, *line, "/".join(path)))
            else:
                skipped[process_class] += 1
        elif line is not None and (
            tag.casefold() in IDENTIFIER_TAGS
            or (tag.casefold() == "expectedsgbmids" and bool(fields))
            or any(field in fields for field in ("mainVersion", "subVersion", "patchVersion"))
        ):
            raise ValueError(f"SGBM-Referenz ohne Prozessklasse oder unbekanntes Format: {label}.")
        stack.extend((child, path, line) for child in reversed(list(element)))
    if not line_count:
        raise ValueError("Keine talLine im TAL-XML gefunden.")
    if not refs:
        raise ValueError("Keine auswertbaren BTLD-, IBAD-, SWFL- oder CAFD-Referenzen im TAL gefunden.")
    return line_count, refs, dict(sorted(skipped.items()))


def _linked_or_reparse(path: Path) -> bool:
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _files_in_class(root: Path, process_class: str, budget=None):
    """One class directory only. Never traverse nested folders or links."""
    if budget is None: budget=[0]
    paths = sorted(p for p in limits.entries(root,limits.ROOT_ENTRIES,budget) if p.name.casefold() == process_class.casefold())
    if len(paths) > 1:
        return {}, "Mehrere gleichnamige Klassenordner; nicht durchsucht.", tuple(p.name for p in paths)
    if not paths:
        return {}, "Klassenordner fehlt.", ()
    folder = paths[0]
    if _linked_or_reparse(folder) or not folder.is_dir():
        return {}, "Klassenordner ist ein Link, Umleitung oder kein regulärer Ordner; nicht durchsucht.", (folder.name,)
    index = defaultdict(list)
    for entry in limits.entries(folder,limits.CLASS_ENTRIES,budget):
        index[entry.name.casefold()].append(entry)
    return index, "", ()


def inspect(tal: Path, swe_root: Path) -> Report:
    """Check only filename presence in the caller's explicit SWE folder."""
    return inspect_parsed(parse_tal(tal), swe_root)


def inspect_parsed(parsed, swe_root: Path, *, cache=None) -> Report:
    count, references, skipped = parsed
    root = Path(swe_root)
    if root.name.casefold() != "swe" or not root.is_dir() or _linked_or_reparse(root):
        raise ValueError("Bitte den tatsächlichen, regulären PSdZData/swe-Ordner auswählen (kein Link).")
    budget=[0]
    indexes = {}
    if cache is None:
        cache = {}
    for cls in sorted({ident.process_class for ident in references}):
        key = (root, cls)
        if key not in cache:
            cache[key] = _files_in_class(root, cls,budget)
        indexes[cls] = cache[key]
    rows = []
    for ident, refs in sorted(references.items()):
        limits.checkpoint()
        index, class_note, class_problem = indexes[ident.process_class]
        files = []
        for name in ident.filenames():
            candidates = sorted(index.get(name.casefold(), []))
            matches = tuple(path.relative_to(root).as_posix() for path in candidates)
            if class_problem:
                result = FileResult(name, "MEHRDEUTIG", class_problem, class_note)
            elif not candidates:
                result = FileResult(name, "FEHLT", (), class_note)
            elif len(candidates) != 1:
                result = FileResult(name, "MEHRDEUTIG", matches, "Mehrere exakte Namen (Groß-/Kleinschreibung).")
            elif _linked_or_reparse(candidates[0]) or not candidates[0].is_file():
                result = FileResult(name, "MEHRDEUTIG", matches, "Keine reguläre Datei; Link oder Ordner.")
            elif candidates[0].stat().st_size == 0:
                result = FileResult(name, "MEHRDEUTIG", matches, "Dateiname vorhanden, Datei leer.")
            else:
                result = FileResult(name, "VORHANDEN", matches)
            files.append(result)
        rows.append(Result(ident, tuple(refs), tuple(files)))
    return Report(count, skipped, tuple(rows))


def format_report(report: Report) -> str:
    lines = ["KM BMW TOOLKIT | TAL/SWE-Dateinamenprüfung", DISCLAIMER, ""]
    for row in report.rows:
        lines.append(f"{row.status:<12} {row.identifier.name}")
        for ref in row.references:
            lines.append(f"  {ref.kind}: talLine {ref.tal_line} {ref.base_variant} {ref.diag_address} | {ref.xml_path}")
        for file in row.files:
            suffix = " | " + ", ".join(file.matches) if file.matches else ""
            suffix += " | " + file.note if file.note else ""
            lines.append(f"  {file.status:<12} {file.filename}{suffix}")
    summary = report.summary()
    lines += ["", f"TAL-Zeilen: {summary['tal_lines']} | Referenzen: {summary['references']} | Eindeutige versionierte IDs: {summary['identifiers']}"]
    for key, label in (("identifier_status", "IDs"), ("file_status", "Dateinamen")):
        lines.append(label + ": " + " | ".join(f"{status} {count}" for status, count in summary[key].items()))
    if report.skipped_classes:
        lines.append("Andere Prozessklassen (nicht geprüft): " + ", ".join(f"{key} ({value})" for key, value in report.skipped_classes.items()))
    lines.append("Ergebnis ist keine Programmier- oder Kompatibilitätsfreigabe.")
    return "\n".join(lines)


def _prompt_path(label: str) -> Path:
    raw = input(label).strip()
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        raw = raw[1:-1]
    if not raw:
        raise ValueError("Pfad fehlt.")
    return Path(raw)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=DISCLAIMER)
    parser.add_argument("tal", nargs="?", type=Path, help="Vorhandene TAL-XML-Datei")
    parser.add_argument("swe", nargs="?", type=Path, help="Vorhandener PSdZData/swe-Ordner")
    parser.add_argument("--json", action="store_true", help="Strukturiertes Ergebnis statt Text (stdout)")
    parser.add_argument("--interactive", action="store_true", help="Zwei Pfade abfragen und neuen lokalen Textbericht schreiben")
    parser.add_argument("--report", type=Path, help="Optionaler neuer Bericht, nie überschreiben")
    args = parser.parse_args(argv)
    if args.interactive and (args.tal is not None or args.swe is not None or args.json or args.report):
        parser.error("--interactive ohne weitere Optionen verwenden.")
    if not args.interactive and (args.tal is None or args.swe is None):
        parser.error("TAL-XML und PSdZData/swe angeben oder --interactive nutzen.")
    try:
        if args.interactive:
            print("KM BMW TOOLKIT | TAL/SWE-Dateinamenprüfung (keine Fahrzeugverbindung)")
            args.tal = _prompt_path("Vorhandene TAL-XML (Pfad eingeben oder Datei hineinziehen): ")
            args.swe = _prompt_path("Vorhandener PSdZData/swe-Ordner (Pfad): ")
        report = inspect(args.tal, args.swe)
    except (OSError, ValueError, ET.ParseError, EOFError) as exc:
        parser.error(str(exc))
    output = json.dumps(report.json_data(), ensure_ascii=True, indent=2) if args.json else format_report(report)
    print(output)
    if args.interactive:
        args.report = Path.cwd() / (datetime.now().strftime("TAL-INVENTAR_%Y-%m-%d_%H%M%S_%f") + ".txt")
    if args.report:
        try:
            # Never write an existing path, and never write inside the selected SWE directory.
            if args.report.resolve().is_relative_to(args.swe.resolve()):
                raise ValueError("Bericht muss außerhalb des SWE-Ordners liegen.")
            with args.report.open("x", encoding="utf-8") as destination:
                destination.write(output + "\n")
        except (OSError, ValueError) as exc:
            parser.error(f"Bericht nicht gespeichert: {exc}.")
        print(f"Neuer Bericht gespeichert: {args.report}", file=sys.stderr)
    return 0 if report.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
