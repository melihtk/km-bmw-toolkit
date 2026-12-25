# SPDX-License-Identifier: GPL-3.0-only
"""Build original KM ID4 resources for the HMI. No instructions for vehicle installation."""
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
NAME = "KMInstrumente"
RES = ROOT/"build"/"id4"
LANGUAGES = "de en-UK en-US es-ES es-US fr-CA fr-FR it pt pl ru".split()
LANGUAGE_NAMES = dict(zip(LANGUAGES, ("Deutsch","English (UK)","English (US)",
    "Español (España)","Español (EE. UU.)","Français (Canada)","Français (France)",
    "Italiano","Português","Polski","Русский"),strict=True))
TITLE = "KM Instrumente"
TABS = ("Motor","Reise","Signale","Sport")
WIDTHS = (1024,690)
HEIGHT = 374


def centers(width):
    return [width*(1+2*i)//6 for i in range(3)]


def plate(width):
    """RGB panel surface with no lettering. All values and buttons are native HMI models."""
    data = bytearray()
    cols = centers(width)
    for y in range(HEIGHT):
        data.append(0)
        line = bytearray(b"\x0d\x11\x17"*width)
        for cx in cols:
            for top in [69,202]:
                row = y-top
                if 0<=row<122:
                    half = width//6-10
                    if row==0 or row==121:
                        shade = (41,50,62)
                    else:
                        v=28-row//20
                        shade = (v,v+6,v+14)
                    line[(cx-half)*3:(cx+half)*3]=bytes(shade)*(2*half)
                    if row<3:
                        line[(cx-16)*3:(cx+16)*3]=b"\xe3\x36\x4d"*32
        if y==335:
            line[36:-36]=b"\x37\x41\x50"*(width-24)
        if 348<=y<=359:
            for i in range(3):
                x=width//2-118+(y-348)//3+i*8
                line[3*x:3*x+15]=b"\xe3\x36\x4d"*5
        data.extend(line)
    def chunk(name,body):
        return struct.pack(">I",len(body))+name+body+struct.pack(">I",zlib.crc32(name+body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">2I5B",width,HEIGHT,8,2,0,0,0))
            + chunk(b"IDAT",zlib.compress(data,9))+chunk(b"IEND",b""))


def serial(root):
    ET.indent(root,space="  ")
    return ET.tostring(root, encoding="utf-8",xml_declaration=True)+b"\n"


def make_xml():
    sub=ET.SubElement
    root=ET.Element("pluginApps")
    app=sub(root,"pluginApp",applicationType="VehicleInformation", applicationWeight="209",
            text=TITLE,textModel="4")
    sub(app,"entryButton",id="1",action="2",model="3",text=TITLE)
    actions=sub(app,"actions")
    sub(actions,"hmiAction",id="2",target="10",targetModel="5")
    for i in range(4):
        sub(actions,"raAction",id=str(21+i))
    models=sub(app,"models")
    for k in (3,4):
        sub(models,"textIdModel",id=str(k),textId=str(k-2),preinst="false")
    sub(models,"raIntModel",id="5",value="10")
    for i in range(2):
        sub(models,"imageIdModel",id=str(30+i),imageId=str(55000+i),preinst="false")
    for i in range(50,67):
        sub(models,"raDataModel",id=str(i))
    sub(sub(app,"events"),"focusEvent",id="20",target="10")
    state=sub(sub(app,"hmiStates"),"hmiState",id="10",textModel="4",text=TITLE)
    sub(sub(state,"properties"),"property",id="24",value="3")
    components=sub(state,"components")
    def widget(kind,model,x,sx,y,w,h,**attrs):
        comp=sub(components,kind,id=str(100+model),model=str(model),**attrs)
        props=sub(comp,"properties")
        for num,val in [(1,"true"),(2,"true" if kind=="button" else "false"),(3,"true"),
                        (39,0),(9,w),(10,h),(20,x),(21,y)]:
            prop=sub(props,"property",id=str(num),value=str(val))
            if num==20 and x!=sx:
                assigns=sub(sub(prop,"condition",conditionType="LAYOUTBAG"),"assignments")
                for i,pos in enumerate((x,sx,x)):
                    sub(assigns,"assignment",conditionValue=str(i),value=str(pos))
    widget("image",30,0,2000,0,1024,HEIGHT)
    widget("image",31,2000,0,0,690,HEIGHT)
    for i,model in enumerate((50,51,52,66)):
        widget("button",model,(2*i+1)*1024//8-81,(2*i+1)*690//8-81,6,162,53,action=str(21+i),text=TABS[i])
    for i in range(6):
        left=centers(1024)[i%3]-103
        narrow=centers(690)[i%3]-103
        top=69+133*(i//3)
        widget("label",53+i*2,left,narrow,top+11,206,43)
        widget("label",54+i*2,left,narrow,top+55,206,54)
    widget("label",65,412,245,337,200,36)
    return serial(root)


def archive(path,content):
    with zipfile.ZipFile(path,"w") as z:
        for name,body in content:
            z.writestr(zipfile.ZipInfo(name),body,compress_type=zipfile.ZIP_DEFLATED)


def build(destination=RES):
    destination = Path(destination)
    destination.mkdir(parents=True,exist_ok=False)
    (destination/(NAME+".xml")).write_bytes(make_xml())
    archive(destination/(NAME+"_ALL_Texts.zip"),
            [(lang+".txt",f"100000={LANGUAGE_NAMES[lang]}\n1={TITLE}\n2={TITLE}\n".encode("utf-8")) for lang in LANGUAGES])
    archive(destination/(NAME+"_ALL_Images.zip"), [(f"{55000+i}.png",plate(width)) for i,width in enumerate(WIDTHS)])


if __name__=="__main__":
    build()
