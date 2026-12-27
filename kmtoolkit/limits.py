from xml.etree import ElementTree as ET
from threading import local
from html import escape
import os
from pathlib import Path

DEPTH=64
NODES=100000
REFERENCES=4096
ROOT_ENTRIES=512
CLASS_ENTRIES=60000
TOTAL_ENTRIES=120000
state=local()

class Cancelled(RuntimeError): pass

def checkpoint():
    stop=getattr(state,"cancel",None)
    if stop and stop.is_set():
        raise Cancelled()

def tooltip(text):
    return "<qt>"+escape(str(text)[:2048],quote=True).replace("\n","<br>")+"</qt>"

class Bounded(ET.TreeBuilder):
    def __init__(self):
        super().__init__()
        self.depth=self.nodes=self.refs=self.attributes=0
    def start(self,tag,attrs):
        checkpoint()
        self.depth+=1
        self.nodes+=1
        self.attributes+=len(attrs)
        name=tag.rsplit("}",1)[-1]
        if self.depth>DEPTH:
            raise ValueError(f"XML zu tief · höchstens {DEPTH} Ebenen.")
        if self.nodes>NODES or self.attributes>200000 or len(attrs)>64:
            raise ValueError("XML enthält zu viele Elemente oder Attribute.")
        if len(tag)>512 or len(name)>96 or any(len(k)>512 or len(v)>1024 for k,v in attrs.items()):
            raise ValueError("XML-Name oder Attribut zu lang.")
        if name.casefold()=="processclass":
            self.refs+=1
            if self.refs>REFERENCES:
                raise ValueError(f"Zu viele Referenzen · höchstens {REFERENCES}.")
        return super().start(tag,attrs)
    def end(self,tag):
        self.depth-=1
        return super().end(tag)
    def doctype(self,*args):
        raise ValueError("DOCTYPE/DTD wird nicht verarbeitet.")

def entries(folder,limit,budget):
    with os.scandir(folder) as objects:
        for i,obj in enumerate(objects,1):
            checkpoint()
            budget[0]+=1
            if i>limit or budget[0]>TOTAL_ENTRIES:
                raise ValueError("SWE-Grenze überschritten. Auswahl eingrenzen und erneut prüfen.")
            yield Path(obj.path)
