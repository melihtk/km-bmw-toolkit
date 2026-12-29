"""Strict, headerless ISO 15765-4 ELM replies. SAE J1979 services 09 and 03."""
import re
from datetime import datetime,timezone

INFO={"0904":("CALID",16),"0906":("CVN",4),"090A":("ECU-Name",20),"0902":("FIN",17)}

def payload(raw,cmd):
    if not isinstance(raw,str) or not raw.isascii() or len(raw)>300:
        raise ValueError("Format")
    rows=re.split(r"[\r\n]+",raw.upper().strip(" \r\n"))
    if rows and rows[0].strip()==cmd:rows.pop(0)
    def block(s):
        s=s.replace(" ","")
        if not re.fullmatch(r"(?:[0-9A-F]{2})+",s):raise ValueError("Hex")
        return bytes.fromhex(s)
    if len(rows)==1:
        data=block(rows[0])
        if len(data)>7:raise ValueError("CAN length")
        return data
    if not rows or not re.fullmatch("[0-9A-F]{3}",rows[0]):raise ValueError("Multiple replies")
    length=int(rows[0],16)
    if not 8<=length<=64:raise ValueError("Length")
    data=b""
    for i,line in enumerate(rows[1:]):
        prefix=f"{i:X}:"
        if not line.startswith(prefix):raise ValueError("Sequence")
        part=block(line[len(prefix):])
        if len(part)!=min(length-len(data),7 if i else 6):raise ValueError("Segment")
        data+=part
    if len(data)!=length:raise ValueError("Incomplete")
    return data

def report(reply,cmd,adapter):
    if not re.fullmatch(r"(?:ATDPN\s+)?A?[6789]",reply.get("protocol",""),re.ASCII|re.I):
        raise ValueError("Protocol")
    info=cmd in INFO
    if not info and cmd!="03":raise ValueError("Service")
    mask=payload(reply["mask"],"0900" if info else "0100")
    pid=int(cmd[2:],16) if info else 1
    if len(mask)!=6 or mask[:2]!=(b"\x49\0" if info else b"\x41\0"):
        raise ValueError("Support")
    if not int.from_bytes(mask[2:],"big") & (1<<(32-pid)):raise ValueError("Unsupported")
    data=payload(reply["answer"],cmd)
    if info:
        title,width=INFO[cmd]
        if len(data)<3 or data[:2]!=bytes([0x49,pid]) or not 1<=data[2]<=8 or len(data)!=3+width*data[2]:
            raise ValueError("Count")
        if cmd in ("0902","090A") and data[2]!=1:raise ValueError("Count")
        values=[]
        for j in range(3,len(data),width):
            raw=data[j:j+width]
            if cmd=="0906":v=raw.hex().upper()
            else:
                v=raw.rstrip(b"\0 ").decode("ascii")
                if not v.strip() or not v.isprintable():raise ValueError("Text")
                if cmd=="0902" and not re.fullmatch("[A-HJ-NPR-Z0-9]{17}",v):raise ValueError("FIN")
            values.append(v)
    else:
        state=payload(reply["state"],"0101")
        if len(state)!=6 or state[:2]!=b"\x41\x01" or len(data)<2 or data[0]!=0x43 or data[1]!=(state[2]&127) or len(data)!=2+2*data[1]:
            raise ValueError("DTC count")
        title="Gespeicherte OBD-Fehler"
        values=[]
        for a,b in zip(data[2::2],data[3::2]):
            if not (a or b):raise ValueError("Empty DTC")
            values.append("PCBU"[a>>6]+f"{a&63:02X}{b:02X}")
        if len(set(values))!=len(values):raise ValueError("Duplicate DTC")
    return dict(schema="km.obd.read/1",adapter_response=adapter,source="OBD-II CAN",request=cmd,
                measured_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                vehicle_identified=False,label=title,values=values)
