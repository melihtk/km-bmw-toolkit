# SPDX-License-Identifier: GPL-3.0-only
"""Validate KM's two local RGB surfaces and their XML component positions."""
from dataclasses import dataclass
from struct import unpack
from zipfile import ZipFile
import zlib
from . import layout


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _rgb(data, width):
    """Check KM-generated PNGs with a bounded, single, non-interlaced RGB stream."""
    _check(data[:8] == b"\x89PNG\r\n\x1a\n", "Ungültige PNG-Signatur")
    offset = 8
    stream = bytearray()
    last = None
    while offset + 12 <= len(data):
        size, tag = unpack(">I4s", data[offset:offset+8])
        end = offset + 8 + size
        _check(end+4 <= len(data), "PNG abgeschnitten")
        block = data[offset+8:end]
        _check(zlib.crc32(tag+block) == int.from_bytes(data[end:end+4], "big"),
               "PNG-Prüfsumme falsch")
        if last is None:
            _check(tag == b"IHDR" and size == 13 and
                   unpack(">IIBBBBB", block) == (width, layout.HEIGHT, 8, 2, 0, 0, 0),
                   "Falsches KM-Bildformat oder Bildgröße")
        elif tag == b"IDAT":
            _check(not stream or last == tag, "Getrennte PNG-Bildblöcke")
            stream.extend(block)
        elif tag == b"IEND":
            _check(size == 0 and end+4 == len(data), "Ungültiges PNG-Ende")
            last = tag
            break
        else:
            _check(tag[0] & 32, "Unbekannter PNG-Hauptblock")
        last = tag
        offset = end + 4
    _check(stream and last == b"IEND", "Unvollständiges PNG")
    stride = 3*width+1
    limit = stride*layout.HEIGHT
    decoder = zlib.decompressobj()
    try:
        pixels = decoder.decompress(stream, limit+1)
    except zlib.error as exc:
        raise ValueError("Defekter Bilddatenstrom") from exc
    _check(len(pixels) == limit and decoder.eof and not decoder.unused_data
           and all(k <= 4 for k in pixels[::stride]), "Ungültige PNG-Zeilen")


@dataclass(frozen=True)
class Field:
    kind: str
    model: int
    x: int
    y: int
    width: int
    height: int

    def overlaps(self, other):
        return (self.x < other.x+other.width and other.x < self.x+self.width
                and self.y < other.y+other.height and other.y < self.y+self.height)


def fields(state, compact):
    """Resolve the KM layout condition for one display width."""
    index = int(bool(compact))
    width = layout.WIDTHS[index]
    items = []
    images = []
    for node in state.findall("components/*"):
        props = node.findall("properties/property")
        by_id = {p.get("id"): p for p in props}
        _check(len(props) == len(by_id) and {"9","10","20","21"} <= by_id.keys(),
               "Fehlende oder doppelte Koordinaten")
        for key in ("1","2","3"):
            expected = "false" if key == "2" and node.tag != "button" else "true"
            _check(key in by_id and not len(by_id[key]) and by_id[key].get("value") == expected,
                   f"Unerwartete KM-Feldeigenschaft {key}")
        x = by_id["20"]
        for key in ("9","10","21"):
            _check(not len(by_id[key]), "Unerwartete bedingte KM-Abmessung")
        positions = x.findall("condition/assignments/assignment")
        if len(x):
            resolved = {p.get("conditionValue"): p.get("value", "") for p in positions}
            _check(len(x) == 1 and x[0].get("conditionType") == "LAYOUTBAG"
                   and len(positions) == 3 and set(resolved) == {"0","1","2"}
                   and resolved["0"] == resolved["2"] == x.get("value"),
                   "Unvollständige KM-Layoutbedingung")
            left = resolved[str(index)]
        else:
            left = x.get("value", "")
        field = Field(node.tag, int(node.get("model", "")), int(left),
                      *(int(by_id[k].get("value", "")) for k in ("21","9","10")))
        if node.tag == "image":
            images.append(field)
            continue
        _check(0 <= field.x < field.x+field.width <= width
               and 0 <= field.y < field.y+field.height <= layout.HEIGHT,
               f"Feld {field.model} außerhalb der KM-Anzeige")
        _check(not any(field.overlaps(old) for old in items), f"Feld {field.model} überlappt")
        items.append(field)
    _check(images == [Field("image", 30+i, 0 if i == index else 2000, 0, w, layout.HEIGHT)
                      for i,w in enumerate(layout.WIDTHS)], "Falsche Auswahl der KM-Bildfläche")
    _check(sorted((f.kind, f.model) for f in items) ==
           [("button", i) for i in (50,51,52,66)]+[("label", i) for i in range(53,66)],
           "Unvollständige KM-Bedienfelder")
    return tuple(items)


def validate(folder, app, state):
    models = app.findall("models/imageIdModel")
    _check([(n.get("id"), n.get("imageId")) for n in models] == [("30","55000"),("31","55001")],
           "KM-Bildzuordnung fehlt")
    with ZipFile(folder / (layout.NAME+"_ALL_Images.zip")) as files:
        _check(sorted(files.namelist()) == ["55000.png","55001.png"], "KM-Bildarchiv prüfen")
        for i,width in enumerate(layout.WIDTHS):
            entry = files.getinfo(f"{55000+i}.png")
            _check(entry.file_size <= 2_000_000 and not entry.flag_bits & 1, "KM-Bild nicht lesbar")
            _rgb(files.read(entry), width)
            fields(state, i)
