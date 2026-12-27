"""Offline documentation filter for wdijahah/bmw-cic-mmi only."""
ROOT = "https://github.com/wdijahah/bmw-cic-mmi/blob/0c9c3b160d7c8b5ddc32083ad2b8d2b08844048f/"
VARIANTS = ("CIC offen", "HIGH", "MID")
VERSIONS = ("Software offen", "C1A", "C16A", "Andere")


def assess(variant, version):
    links = [ROOT + "FAQ.md"]
    if variant == "MID":
        aa = cp = "Ausgeschlossen · CIC MID ohne erforderlichen Videodecoder"
    elif variant == "HIGH":
        links += [ROOT + "aa/README.md", ROOT + "cpl/README.md#supported-hmimain-builds"]
        cp = "Offen · HmiMain-Build und DSP-Image mit Teststatus der CarPlay-Tabelle vergleichen"
        if version in ("C1A", "C16A"):
            aa = "Versionsbereich dokumentiert · genauer HmiMain-Build und DSP offen"
        elif version == "Andere":
            aa = "Außerhalb des dokumentierten Versionsbereichs C1A/C16A"
        else:
            aa = "Offen · Softwarestand C1A oder C16A prüfen"
    else:
        aa = cp = "Offen · HIGH oder MID anhand vorhandener Unterlagen bestimmen"
    return dict(project="wdijahah/bmw-cic-mmi", variant_manual=variant,
                software_manual=version, android_auto=aa, carplay=cp, references=links,
                suite_origin_verified=False, compatibility_verified=False)


def describe(d):
    return "\n".join(["CIC   /   " + d["project"] + " · keine Installationsfreigabe",
                      "Manuell · " + d["variant_manual"] + " · " + d["software_manual"],
                      "Android Auto · " + d["android_auto"], "CarPlay · " + d["carplay"],
                      "CIC Suite · Herkunft und Kompatibilität ungeklärt", *d["references"]])
