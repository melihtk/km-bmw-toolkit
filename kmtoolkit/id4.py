# SPDX-License-Identifier: GPL-3.0-only
"""Validate the KM menu's own references. Never infer a host application ID."""
from dataclasses import dataclass
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from . import layout, panels


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


@dataclass(frozen=True)
class Menu:
    title: str
    tabs: tuple[str, ...]
    actions: tuple[int, ...]
    state: int


def inspect(folder):
    """Check resources produced by id4-layout before using them in the lab."""
    root = ET.parse(folder / (layout.NAME + ".xml")).getroot()

    def one(parent, path):
        matches = parent.findall(path)
        require(len(matches) == 1, f"Verweis fehlt oder ist mehrdeutig ({path})")
        return matches[0]

    app = one(root, "pluginApp")
    require(app.get("applicationType") == "VehicleInformation", "Falsche Kategorie")
    entry = one(app, "entryButton")
    start = one(app, "actions/hmiAction")
    state = one(app, "hmiStates/hmiState")
    focus = one(app, "events/focusEvent")
    require(entry.get("action") == start.get("id") == "2", "Menüaktion fehlt")
    require(start.get("target") == focus.get("target") == state.get("id") == "10",
            "Start und Fokus müssen auf die KM-Ansicht zeigen")
    target = one(app, "models/raIntModel")
    require(start.get("targetModel") == target.get("id") == "5" and
            target.get("value") == state.get("id"), "Falsches Startmodell")
    require(state.get("textModel") == app.get("textModel") == "4" and entry.get("model") == "3",
            "Falsches Titelmodell")
    require(all(node.get("text") == layout.TITLE for node in (app, entry, state)),
            "Fehlender oder abweichender Menütitel")
    model_ids = [m.get("id") for m in one(app, "models")]
    require(len(model_ids) == len(set(model_ids)) and None not in model_ids,
            "Doppelte oder fehlende Modellnummer")
    for number in (3, 4):
        model = one(app, f"models/textIdModel[@id='{number}']")
        require(model.get("textId") == str(number-2), "Falsche Titelnummer")
    buttons = state.findall("components/button")
    tabs = tuple(b.get("text") for b in buttons)
    require(tabs == layout.TABS, "Unvollständige KM-Reiter")
    require([b.get("model") for b in buttons] == ["50", "51", "52", "66"],
            "Reiter und Anzeigemodelle passen nicht zusammen")
    components = one(state, "components")
    ids = [w.get("id") for w in components]
    require(all(ids) and len(ids) == len(set(ids)), "Fehlende oder doppelte Komponenten-ID")
    for widget in components:
        require(widget.get("model") in model_ids, "Fehlendes Anzeigemodell")
    actions = [str(n) for n in range(21, 25)]
    require([b.get("action") for b in buttons] == actions and
            [a.get("id") for a in app.findall("actions/raAction")] == actions,
            "Reiter und Aktionen passen nicht zusammen")
    with ZipFile(folder / (layout.NAME + "_ALL_Texts.zip")) as texts:
        for language in layout.LANGUAGES:
            path = language + ".txt"
            require(texts.namelist().count(path) == 1, f"Textdatei prüfen ({path})")
            info = texts.getinfo(path)
            require(info.file_size <= 65536 and not info.flag_bits & 1, "KM-Titeldatei nicht lesbar")
            table = {}
            for line in texts.read(info).decode("utf-8-sig").splitlines():
                key, sep, title = line.partition("=")
                require(sep and key.isdigit() and key not in table, f"Textnummer prüfen ({path})")
                table[key] = title
            require(table.get("1") == table.get("2") == layout.TITLE, f"Titel prüfen ({path})")
    panels.validate(folder, app, state)
    return Menu(layout.TITLE, tabs, tuple(map(int, actions)), int(state.get("id")))


def replay(menu, commands):
    """Play simulated inputs. No command here sends controller events to a car."""
    cursor = 0
    selected = 0
    focused = False
    for cmd in commands:
        if cmd == "open":
            focused = True
            cursor = selected
        elif cmd in ("back", "menu", "lose"):
            focused = False
        elif cmd in ("left", "right", "press"):
            if not focused:
                yield "Ohne Fokus · Eingabe beim System"
                continue
            if cmd == "press":
                selected = cursor
            else:
                cursor = min(len(menu.tabs) - 1, max(0, cursor + (1 if cmd == "right" else -1)))
        else:
            raise ValueError("Unbekannte Eingabe " + cmd)
        if focused:
            yield (f"Fokus {menu.tabs[cursor]} · Ansicht {menu.tabs[selected]}"
                   f" · Aktion {menu.actions[selected]}")
        else:
            yield "Zurück im System"
