"""Local Windows discovery. Never open a serial handle during enumeration."""
from dataclasses import dataclass
import os
import re
import subprocess
import threading
import time
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    group: str
    transport: str
    capability: str


PROFILES = {
    "file": Profile("Datei", "local", "ECU-Datei und EdiabasTest"),
    "elm": Profile("Direkt", "serial", "ELM327 / vLinker im ELM-Modus · OBD-II lesen"),
    "enet": Profile("Direkt", "ethernet", "BMW F-Reihe · Steuergeräte und Fehler lesen / F22 · I-Stufe und WLAN (Beta)"),
    "kcan": Profile("Import", "inventory", "K+DCAN · COM-Liste und EdiabasTest"),
    "icom": Profile("Hinweis", "inventory", "ICOM · lokale Netzwerkkarten"),
    "j2534": Profile("Hinweis", "inventory", "Pass-Thru · registrierte Treiber"),
    "carly": Profile("Import", "codes", "Carly · standardisierte Fehlercodes"),
    "opcom": Profile("Import", "codes", "OP-COM · Textbericht"),
    "vag": Profile("Import", "codes", "VCDS · Auto-Scan als Text"),
    "ble": Profile("Import", "codes", "BLE / WLAN ohne COM · Textbericht"),
    "external": Profile("Datei", "local", "Autorisierte ECU- oder TCU-Datei"),
}


def usb_id(name):
    pair = re.search(r"(?:^|[\\+&])VID_([0-9A-F]{4})[+&]PID_([0-9A-F]{4})(?:[\\+&]|$)",name.upper())
    return ":".join(pair.groups()) if pair else None


def devices():
    """Only present Windows PnP nodes, bounded wait. Discard serial numbers in the child."""
    if os.name!="nt":
        return {}
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    code=r"""
$ErrorActionPreference='Stop'
Get-PnpDevice -Class Ports -PresentOnly | Select-Object -First 128 | ForEach-Object {
  if ($_.Status -eq 'OK' -and $_.FriendlyName -match '\((COM[1-9][0-9]{0,2})\)$') {
    $port=$Matches[1]
    if ($_.InstanceId -match '(?:^|[\\+&])VID_([0-9A-F]{4})[+&]PID_([0-9A-F]{4})(?:[\\+&]|$)') {
      Write-Output ($port+' VID_'+$Matches[1]+'&PID_'+$Matches[2])
    }
  }
}
"""
    result=subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",code],
                          capture_output=True,timeout=5,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    found={}
    for line in result.stdout.decode("ascii").splitlines():
        p,_,raw=line.partition(" ")
        if re.fullmatch("COM[1-9][0-9]{0,2}",p) and usb_id(raw):
            found[p] = usb_id(raw) if p not in found else "mehrdeutig"
    return found


def describe(ports, detected):
    return [port+"   ·   "+("USB "+detected[port] if port in detected else "USB-Kennung offen")
            for port in ports]


_local=threading.local()


def cancellable(stop, action, *args):
    _local.stop=stop
    try:
        return action(*args)
    finally:
        del _local.stop


class Cancelled(Exception):
    pass


def invoke(script, env, timeout=19):
    """Bounded PowerShell transport. A canceled operation cannot publish a stale result."""
    stop=getattr(_local,"stop",None)
    if stop and stop.is_set():
        raise Cancelled()
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    with subprocess.Popen([str(ps),"-NoProfile","-NonInteractive","-Command",script],
                          env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW) as child:
        deadline=time.monotonic()+timeout
        try:
            while time.monotonic()<deadline:
                if stop and stop.is_set():
                    raise Cancelled()
                try:
                    output,_=child.communicate(timeout=.12)
                except subprocess.TimeoutExpired:
                    continue
                if child.returncode or len(output)>16000:
                    raise ValueError("Transport")
                return output
            raise subprocess.TimeoutExpired("OBD",timeout)
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate()
