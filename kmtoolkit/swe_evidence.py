"""Join exact names from selected inputs. Only filename metadata is inspected."""
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
import re
from . import tal_inventory as inv

# Consume the complete candidate, including malformed suffixes. Never match
# a prefix of a four-component version or a renamed backup.
TOKEN = re.compile(r"(?<![\w.-])(?:[a-z]{4}(?=[_-][0-9a-f]{8})|BTLD|IBAD|CAFD|SWFL|SWFK|HWEL)[_-][\w.-]+", re.I | re.ASCII)
PART = re.compile(r"([a-z]{4})[_-]([0-9a-f]{8})(?:\.(bin|xml|caf)\.|[_-])"
                  r"([0-9]{1,3})([_.-])([0-9]{1,3})\5([0-9]{1,3})", re.I | re.ASCII)
LIMIT = 10000


def parse_token(token):
    m = PART.fullmatch(token)
    if not m:
        raise ValueError("Unvollständige oder abweichende Kennung")
    kind, number, ext, major, _, minor, patch = m.groups()
    kind = kind.upper()
    if kind not in inv.PARTS:
        raise ValueError(kind + " ohne unterstützte Dateiregel")
    ident = inv.Identifier(kind, number.upper(), *(x.zfill(3) for x in (major, minor, patch)))
    names = ident.filenames()
    if ext:
        if token.lower() not in names:
            raise ValueError("Dateiformat oder Endung abweichend")
        names = (token.lower(),)
    return ident, names


def parse_log(raw: bytes):
    if len(raw) > inv.MAX_XML_BYTES:
        raise ValueError("Log größer als 16 MiB")
    encoding = "utf-16" if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else (
        "utf-8-sig" if raw.startswith(b'\xef\xbb\xbf') else "utf-8")
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError:
        if encoding == "utf-16" or raw.startswith(b'\xef\xbb\xbf'):
            raise
        encoding = "cp1252"
        text = raw.decode(encoding)
    if "\x00" in text:
        raise ValueError("Binärdaten oder UTF-16 ohne BOM")
    if text.count("\n")+text.count("\r")>200000: raise ValueError("Log enthält zu viele Zeilen.")
    hits, notes = [], []
    for line_no, line in enumerate(text.splitlines(), 1):
        inv.limits.checkpoint()
        if len(line)>65536: raise ValueError("Logzeile zu lang.")
        for match in TOKEN.finditer(line):
            if len(hits) + len(notes) >= LIMIT:
                raise ValueError("Über 10.000 Kandidaten, Datei eingrenzen")
            token = match.group()
            if token.endswith(".") and not token.endswith(".."):
                token = token[:-1]
            try:
                ident, names = parse_token(token)
                hits.append((ident, names, {"source":"Log", "line":line_no, "token":token}))
            except ValueError as e:
                notes.append(f"Log Z. {line_no} · {str(e)}")
    if not hits:
        notes.append("Keine vollständige unterstützte Kennung aus dem Text erkannt")
    return hits, notes, encoding


def compare(hu, parsed, log, root, cache, issues=()):
    sources = defaultdict(lambda: defaultdict(list))
    notes = list(issues)
    encoding = None
    if parsed:
        for ident, refs in parsed[1].items():
            for name in ident.filenames():
                sources[ident][name].extend({"source":"TAL", **asdict(r)} for r in refs)
        for kind, count in parsed[2].items():
            notes.append(f"TAL · {kind} nicht geprüft ({count})")
    if hu:
        for token in hu.parts:
            try:
                ident, names = parse_token(token)
            except ValueError as e:
                notes.append(f"SVT · {token} · {e}")
                continue
            for name in names:
                sources[ident][name].append({"source":"SVT", "variant":hu.base_variant,
                                             "addresses":list(hu.diagnostic_addresses), "token":token})
    if log is not None:
        try:
            hits, warnings, encoding = parse_log(log)
            notes.extend(warnings)
            for ident, names, origin in hits:
                for name in names:
                    sources[ident][name].append(origin)
        except ValueError as e:
            notes.append("Log nicht auswertbar · " + str(e))
    rows, alternatives = [], defaultdict(list)
    if root and sources:
        root = Path(root)
        try:
            exact = inv.inspect_parsed((0,sources,{}),root,cache=cache)
            # Check only same process class, ID and extension. A second
            # version is never included in any exact match count.
            wanted = {name.rsplit(".",1)[0] for names in sources.values() for name in names}
            other = {}
            for cls in sorted({i.process_class for i in sources}):
                index, _, problem = cache[(root,cls)]
                if problem:
                    continue
                for key in index:
                    inv.limits.checkpoint()
                    if key.rsplit(".",1)[0] not in wanted:
                        continue
                    try:
                        ident, names = parse_token(key)
                    except ValueError:
                        continue
                    if ident.process_class == cls and len(names)==1:
                        other[ident] = ()
                        if len(other)>12000: raise ValueError("Zu viele alternative Versionen.")
            for item in inv.inspect_parsed((0,other,{}),root,cache=cache).rows:
                for f in item.files:
                    if f.status == "VORHANDEN":
                        alternatives[f.filename.rsplit(".",1)[0]].append(f.matches[0])
                    elif f.status == "MEHRDEUTIG" and f.filename.rsplit(".",1)[0] in wanted:
                        notes.append(f"{f.filename} · {f.note}")
            remaining=30000
            for item in exact.rows:
                inv.limits.checkpoint()
                for f in item.files:
                    if f.filename not in sources[item.identifier]:
                        continue
                    remaining-=len(alternatives[f.filename.rsplit(".",1)[0]])
                    if remaining<0: raise ValueError("Zu viele Versionsverweise.")
                    alts = [x for x in alternatives[f.filename.rsplit(".",1)[0]]
                            if x.rsplit("/",1)[-1].lower() != f.filename]
                    rows.append({**asdict(f), "id":item.identifier.name, "other_versions":alts,
                                 "origins":sources[item.identifier][f.filename]})
        except (OSError, ValueError) as e:
            rows.clear()
            notes.append("SWE nicht auswertbar · " + str(e))
    if not rows:
        if sources:
            notes.append("Kein auswertbarer SWE-Abgleich · Dateistatus offen")
        for ident,names in sorted(sources.items()):
            for name,origins in names.items():
                rows.append({"id":ident.name,"filename":name,"status":"OFFEN","origins":origins,
                             "matches":[],"other_versions":[],"note":""})
    states = Counter(row["status"] for row in rows)
    by_source = {}
    for row in rows:
        for origin in sorted({o["source"] for o in row["origins"]}):
            counts = by_source.setdefault(origin, {})
            counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {"source_counts":by_source, "scope":"Exakte Dateinamen je Quelle, keine Bedarfs- oder Kompatibilitätsprüfung",
            "encoding":encoding, "notes":notes, "files":rows, "counts":dict(states),
            "missing_names":[r["filename"] for r in rows if r["status"]=="FEHLT"]
                            if rows and not states["OFFEN"] else None}


def format_report(data):
    lines = ["SWE  /  " + data["scope"], " · ".join(f"{s} {n}" for s,n in data["counts"].items()),
             "Log = Erwähnung  |  SVT = Bestand im Export  |  TAL = Referenz"]
    for source, counts in data["source_counts"].items():
        lines.append(source + " · " + " · ".join(f"{s} {n}" for s,n in counts.items()))
    lines.extend("Hinweis · " + n for n in data["notes"])
    for row in sorted(data["files"],key=lambda r:r["status"]=="VORHANDEN"):
        lines.append(f'{row["status"]}  {row["filename"]}  {row["note"]}')
        for o in row["origins"]:
            if o["source"] == "TAL":
                lines.append(f'  TAL {o["tal_line"]} · {o["base_variant"]} {o["diag_address"]} · {o["kind"]}')
            elif o["source"] == "SVT":
                lines.append(f'  SVT {o["variant"]} · {", ".join(o["addresses"])}')
            else:
                lines.append(f'  Log Z. {o["line"]} · {o["token"]}')
        for path in row["other_versions"]:
            lines.append("  Andere Version, kein Ersatz · " + path)
    return "\n".join(lines)
