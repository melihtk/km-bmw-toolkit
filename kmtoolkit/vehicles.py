"""Vehicle context only. A model never selects a transport or an ECU."""
from dataclasses import dataclass, field
from datetime import date
import re
import unicodedata

from .catalog import REFERENCE
from .model_data import DATA


def normalize(value):
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


ALIASES = {"vw": "volkswagen", "mb": "mercedes-benz", "benz": "mercedes-benz",
           "2er": "series 2", "3er": "series 3", "1er": "series 1", "6er": "series 6"}


def tokens(query):
    return tuple(ALIASES.get(word, word) for word in normalize(query).split())


@dataclass(frozen=True)
class Vehicle:
    brand: str
    model: str
    series: str
    since: str
    until: str
    engine: str = ""
    manual: bool = False
    search: str = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "search", normalize(" ".join(
            (self.brand, self.model, self.series, self.engine, self.since, self.until))))

    @property
    def period(self):
        if not self.since:
            return "Jahr offen"
        if self.since == self.until:
            return self.since
        return self.since + " – " + (self.until or "offen")

    @property
    def source(self):
        return "Eigene Angabe · aktuelle Sitzung" if self.manual else "lifeofcapo/car-api · 0a7092f9 · MIT"

    def in_year(self, year):
        return not year or bool(self.since and self.since <= year <= (self.until or str(date.today().year)))

    def context(self):
        return dict(brand=self.brand, series=self.series, model=self.model, engine=self.engine,
                    period=self.period, source=self.source, verified=False,
                    selection="manual" if self.manual else "model", type=None, part=None)


MODELS = tuple(Vehicle(*row.split("|")) for row in DATA.splitlines())
MAKES = len({v.brand for v in MODELS})
NAMES = len({(v.brand, v.model) for v in MODELS})

# Exact navigation links to EXISTING catalogue entries. No code prefix matching.
# The list includes different body styles / engines and cannot identify the user's unit.
FAMILIES = {
    ("BMW", "Series 1", "F20/F21"): ("F20",),
    ("BMW", "Series 2", "F22/F23"): ("F22",),
    ("BMW", "Series 3", "E46"): ("E46",),
    ("BMW", "Series 3", "E90/E91/E92/E93"): ("E90", "E91", "E92"),
    ("BMW", "Series 3", "F30/F31/F34/F35"): ("F30",),
    ("BMW", "Series 6", "E63/E64"): ("E64",),
    ("Volkswagen", "Golf", "Mk6 (Type 5K)"): ("5K1",),
    ("Audi", "A3", "8P (Second Gen)"): ("8P1",),
    ("Mercedes-Benz", "C-Class", "W203"): ("203",),
}


def candidates(vehicle, year=""):
    if vehicle.manual or not vehicle.in_year(year):
        return ()
    family = FAMILIES.get((vehicle.brand, vehicle.model, vehicle.series), ())
    return tuple(r for r in REFERENCE if r.brand == vehicle.brand and r.series in family
                 and r.in_year(year))


def manual(brand, model, series="", year="", engine=""):
    fields = [brand, model, series, year, engine]
    if any(not isinstance(s, str) or not s.isprintable() or len(s) > 48 for s in fields):
        raise ValueError("Bitte kurze, einzeilige Angaben verwenden.")
    brand, model, series, year, engine = (value.strip() for value in fields)
    if not brand or not model:
        raise ValueError("Marke und Modell sind erforderlich.")
    if year and (not re.fullmatch("[0-9]{4}", year) or not 1886 <= int(year) <= date.today().year + 1):
        raise ValueError("Baujahr vierstellig angeben oder leer lassen.")
    for value in (brand, model, series, engine):
        if (value and (value[0] in "=+@-" or not all(c.isalnum() or c in " .-/()+&,_#'" for c in value))
                or re.search(r"(?<![A-Z0-9])[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])", value.upper())):
            raise ValueError("Nur Fahrzeugbezeichnungen eingeben. Keine FIN oder privaten Daten.")
    return Vehicle(brand, model, series, year, year, engine, True)
