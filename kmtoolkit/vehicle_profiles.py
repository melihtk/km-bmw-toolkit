"""Offline capabilities only. Standard identifiers are candidates, never measurements."""
from .instruments import CHANNELS

MODE01 = dict(rpm="0C", speed="0D", coolant="05", oil="5C", intake="0F",
              map="0B", air="10", voltage="42")
PROFILES = {
    "e46": {
        "title":"E46 · Offline-Labor", "schema":"km.e46/1",
        "vendor":"BMW · keine Zuordnung", "specific":(),
        "pages":{
            "Übersicht":["rpm","speed","coolant","intake",None,None],
            "Motor":["rpm","map","air","intake","coolant","oil"],
            "Versorgung":["voltage","rpm",None,None,None,None],
        },
    },
    "e92": {
        "title": "E92 335d · M57 · 2007",
        "schema": "km.e92-335d-m57-2007/1",
        "vendor": "BMW · DDE/EGS · Zuordnung offen",
        "specific": ("pressure","target","air_mass","air_target","gearbox",
                     "exhaust","dpf","fuel","fuel_target"),
        "pages": {
            "Übersicht": ["rpm","speed","coolant","oil",None,None],
            "Aufladung": ["pressure","target","intake","air_mass",None,None],
            "Diesel": ["fuel","fuel_target","exhaust","dpf","gearbox","voltage"],
        },
    },
}


def vehicles():
    result = {}
    for key, spec in PROFILES.items():
        sensors = {}
        for channel in (*MODE01, *spec["specific"]):
            if channel in sensors:
                raise ValueError("Doppelte Kanalzuordnung")
            source = "OBD-II · 01 " + MODE01[channel] if channel in MODE01 else spec["vendor"]
            sensors[channel] = dict(candidate=source, unit=CHANNELS[channel].unit)
        for row in spec["pages"].values():
            keys = [k for k in row if k is not None]
            if len(row) != 6 or not keys or len(set(keys)) != len(keys) or not set(keys) <= sensors.keys():
                raise ValueError("Ungültige Seitenbelegung")
        features = {"Livewerte": "Kein aktiver Lesekanal", "OEM-LCD": "Keine dokumentierte Schnittstelle"}
        for item in sensors.values():
            item.update(vehicle=spec["title"], available=False, source=None, tested=False)
        result[key] = dict(title=spec["title"], schema=spec["schema"], pages=spec["pages"],
                           sensors=sensors, features=features)
    return result
