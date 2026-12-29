"""Small reference index. An entry never selects an address or a transport."""
from dataclasses import dataclass
import json

@dataclass(frozen=True)
class Unit:
    vehicle_class:str
    brand:str
    series:str
    model:str
    engine:str
    category:str
    supplier:str
    kind:str
    source:str
    note:str
    imported:bool=False
    part:str="—"
    since:str=""
    until:str=""
    variant:str="—"

    def in_year(self,year):
        if not year:return True
        return bool(self.since and self.since[:4]<=year and (not self.until or self.until[:4]>=year))

    @property
    def period(self):
        if not self.since:return "Zeitraum offen"
        return self.since+" – "+(self.until or "Ende offen")

    def matches(self,query):
        fields=(self.vehicle_class,self.brand,self.series,self.model,self.engine,
                self.category,self.supplier,self.kind,self.note,self.part,self.variant,self.period)
        text=" ".join(fields).casefold()
        query=query.casefold().strip()
        if query.replace(" ","").isdecimal() and len(query.replace(" ",""))>=8:
            return query.replace(" ","") in self.part.replace(" ","")
        return all(token in text for token in query.split())

    @property
    def function(self):
        if self.imported:return "Bericht"
        if self.category=="Infotainment" and self.kind=="HU_NBT2" and self.brand=="BMW":return "SVT / TAL"
        return "Dateiprüfung"

def bosch(series,model,engine,kw,family,part,start,end="",brand="BMW"):
    return Unit("Pkw",brand,series,model,engine,"Motor","Bosch",family,
                "Bosch Electronic Service · "+family.lower()+"-"+part+"001",
                "Mögliche Variante · Teilenummer und HW/SW prüfen.",False,part,start,end,str(kw)+" kW")


REFERENCE=(
    bosch("F22","220d xDrive","B47",140,"EDC17C50","0281032209","2015-03"),
    Unit("Pkw","BMW","F22","220d xDrive","B47","Infotainment","—","HU_NBT2",
         "KM-Projektprofil F22 · historische Angabe","NBT Evo ID4 · Ausstattung heute ungeprüft. Aktuelle SVT separat prüfen."),
    bosch("F22","220d xDrive","B47",140,"EDC17C50","0281019963","2015-03"),
    bosch("E92","335d","M57",210,"EDC16CP35","0281016640","2006-09","2013-03"),
    Unit("Pkw","BMW","E92","335d","M57","Getriebe","—","EGS",
         "KM-Fahrzeugprofil E92 · 2007","Funktionsgruppe für Getriebedateien. Genaue TCU und Softwareversion unbekannt."),
    bosch("E92","335d","M57",210,"EDC16CP35","0281015241","2006-09","2013-03"),
    bosch("E92","320d","Diesel",130,"EDC17CP02","0281016924","2007-03","2010-02"),
    bosch("E90","335d","Diesel",210,"EDC16CP35","0281016640","2006-09","2011-10"),
    bosch("E91","335d Touring","Diesel",210,"EDC16CP35","0281016640","2006-09","2012-05"),
    bosch("E46","320d","Diesel",110,"EDC16C1","0281011122","2001-09","2005-03"),
    bosch("F30","320d","Diesel",140,"EDC17C50","0281032209","2015-07","2018-10"),
    bosch("F20","120d","Diesel",135,"EDC17C50","0281018796","2011-09","2015-02"),
    bosch("E64","635d Cabrio","Diesel",210,"EDC16CP35","0281015241","2007-09","2010-07"),
    bosch("5K1","Golf VI 2.0 TDI","Diesel",125,"EDC17C46","0281016406","2009-11","2012-11","Volkswagen"),
    bosch("8P1","A3 2.0 TDI","Diesel",103,"EDC16U34","0281013154","2005-01","2008-06","Audi"),
    bosch("203","C 220 CDI","Diesel",110,"EDC16C2","0281011936","2003-03","2007-02","Mercedes-Benz"),
)

def from_report(raw):
    from .diagnosis import inventory
    inventory(raw)  # Same limits, duplicate checks and identity validation as the report viewer.
    data=json.loads(raw)
    def opt(row,k):
        text=row.get(k,"—")
        if not isinstance(text,str) or not 1<=len(text)<=60 or text.strip()!=text or not text.isprintable():
            raise ValueError("Metadaten prüfen")
        return text
    rows=[]
    for u in data["units"]:
        category=opt(u,"category")
        if category=="—" and u.get("domain")=="comfort_alarm":category="Komfort"
        rows.append(Unit(opt(data,"vehicle_class"),opt(data,"brand"),data["series"],
                    opt(data,"model"),opt(data,"engine"),category,opt(u,"supplier"),u["ecu"],
                    u["source"],f'Adresse {u["address"]}   /   HW {u["hardware"]}   /   SW {u["software"]}',True))
    return rows
