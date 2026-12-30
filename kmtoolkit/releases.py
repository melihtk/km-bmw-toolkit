"""Manual release discovery only. Staging requires a pinned publisher."""
import hashlib, os, subprocess, base64
import json
import re
import urllib.request
from pathlib import Path

VERSION = "2.3.0-rc19.1"
REPO = "melihtk/km-bmw-toolkit"
ROOT = "https://github.com/" + REPO + "/releases"
API = "https://api.github.com/repos/" + REPO + "/releases/latest"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def candidate(data):
    if not isinstance(data, dict):
        raise ValueError("Metadaten fehlen")
    tag = data.get("tag_name")
    if not isinstance(tag,str) or not re.fullmatch(r"v(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}", tag):
        raise ValueError("Kein stabiler Versionstag")
    if (data.get("draft") is not False or data.get("prerelease") is not False
            or not data.get("published_at") or data.get("html_url") != ROOT+"/tag/"+tag):
        raise ValueError("Keine bestätigte Veröffentlichung")
    version = tag[1:]
    current = VERSION.split("-")[0]
    if tuple(map(int,version.split("."))) < tuple(map(int,current.split("."))) or version == VERSION:
        return None
    name = f"KM-BMW-Toolkit-{version}-win-x64-Setup.exe"
    assets=data.get("assets")
    if not isinstance(assets,list):
        raise ValueError("Paketliste fehlt")
    hits=[a for a in assets if isinstance(a,dict) and a.get("name")==name]
    if len(hits)!=1:
        raise ValueError("Kein eindeutiges KM-Windows-Paket")
    a=hits[0]
    digest=a.get("digest")
    if (a.get("browser_download_url")!=ROOT+"/download/"+tag+"/"+name or a.get("state")!="uploaded"
            or type(a.get("size")) is not int or not 0<a["size"]<=1024**3
            or not isinstance(digest,str) or not re.fullmatch("sha256:[a-f0-9]{64}",digest)):
        raise ValueError("Herkunft oder SHA-256 fehlt")
    return dict(name=name,version=version,size=a["size"],sha=digest[7:],page=data["html_url"],notes=str(data.get("body") or "Keine Hinweise")[:1200])


def latest():
    req=urllib.request.Request(API,headers={"User-Agent":"KM-Desktop/"+VERSION,"Accept":"application/vnd.github+json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=6) as r:
        raw=r.read(524289)
        if r.url!=API or len(raw)>524288:
            raise ValueError("Unerwartete Antwort")
        data=json.loads(raw)
        info=candidate(data)
        if info:
            name=info["name"]+".p7m"
            proofs=[a for a in data["assets"] if isinstance(a,dict) and a.get("name")==name]
            if (len(proofs)!=1 or proofs[0].get("state")!="uploaded"
                    or proofs[0].get("browser_download_url")!=ROOT+"/download/v"+info["version"]+"/"+name
                    or type(proofs[0].get("size")) is not int or not 0<proofs[0]["size"]<=65536):
                raise ValueError("Signiertes Begleitmanifest fehlt oder ist nicht eindeutig.")
        return info


def verify(path, release):
    p=Path(path)
    if p.name!=release["name"] or not p.is_file() or p.is_symlink() or p.stat().st_size!=release["size"]:
        return False
    h=hashlib.sha256()
    with p.open("rb") as f:
        for buf in iter(lambda:f.read(1024*512),b""):
            h.update(buf)
    return h.hexdigest()==release["sha"]


# SHA-256 of DER code signing certificates approved by the project owner.
# Embedded at reviewed build time only. Never trust a pin from a remote release.
TRUSTED_SIGNERS = frozenset()


def signature_ok(path):
    import os, subprocess
    if os.name!="nt" or not TRUSTED_SIGNERS:
        return False
    shell=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    script="""$ErrorActionPreference='Stop'
$s=Get-AuthenticodeSignature -LiteralPath $env:KM_SETUP_FILE
if ($s.Status -ne 'Valid' -or $s.SignatureType -ne 'Authenticode') { exit 2 }
$bytes=[Security.Cryptography.SHA256]::Create().ComputeHash($s.SignerCertificate.RawData)
[BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()"""
    try:
        check=subprocess.run([str(shell),"-NoProfile","-NonInteractive","-Command",script],
            env=dict(os.environ,KM_SETUP_FILE=str(path)),timeout=45,capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError,subprocess.SubprocessError):
        return False
    return check.returncode==0 and check.stdout.decode("ascii","replace").strip() in TRUSTED_SIGNERS


class AssetRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        from urllib.parse import urlsplit
        u=urlsplit(newurl)
        if u.scheme!="https" or u.netloc!="release-assets.githubusercontent.com":
            raise ValueError("Unbekannter Downloadserver")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def stage(info,base,progress):
    import tempfile,shutil
    if not TRUSTED_SIGNERS:
        raise ValueError("Kein freigegebenes KM-Zertifikat")
    v=info["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",v) or info["name"]!=f"KM-BMW-Toolkit-{v}-win-x64-Setup.exe":
        raise ValueError("Ungültige Paketbezeichnung")
    url=ROOT+"/download/v"+v+"/"+info["name"]
    base.mkdir(exist_ok=True,parents=True)
    folder=Path(tempfile.mkdtemp(dir=base))
    try:
        check_floor(base,v)
        proof=folder/"signed.p7m"
        fetch_manifest(info,proof)
        check_manifest(info,proof)
        pending=folder/"pending"
        pending.mkdir()
        dest=pending/info["name"]
        n=0
        request=urllib.request.Request(url,headers={"User-Agent":"KM-Desktop/"+VERSION})
        with urllib.request.build_opener(AssetRedirect()).open(request,timeout=15) as response, dest.open("xb") as out:
            while True:
                block=response.read(512*1024)
                if not block:
                    break
                n+=len(block)
                if n>info["size"]:
                    raise ValueError("Download zu groß")
                out.write(block)
                progress(n,info["size"])
        if not verify(dest,info) or not signature_ok(dest):
            raise ValueError("Prüfsumme oder Herausgeber ungültig")
        final=folder/info["name"]
        os.replace(dest,final)
        return final
    except Exception:
        shutil.rmtree(folder,ignore_errors=True)
        raise

def payload(info):
    doc=dict(schema="km.release/1",repository=REPO,channel="stable",
             version=info["version"],name=info["name"],size=info["size"],sha256=info["sha"])
    return json.dumps(doc,sort_keys=True,separators=(",",":")).encode("ascii")


def fetch_manifest(info,path):
    url=ROOT+"/download/v"+info["version"]+"/"+info["name"]+".p7m"
    with urllib.request.build_opener(AssetRedirect()).open(url,timeout=15) as f:
        data=f.read(65537)
    if not 0<len(data)<=65536:
        raise ValueError("Manifestgröße ungültig")
    with path.open("xb") as f:
        f.write(data)


def decode_signed(path):
    if os.name!="nt" or not TRUSTED_SIGNERS or path.is_symlink() or not 0<path.stat().st_size<=65536:
        raise ValueError("Manifest nicht freigegeben")
    shell=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    script="""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Security
$m=New-Object System.Security.Cryptography.Pkcs.SignedCms
$m.Decode([IO.File]::ReadAllBytes($env:KM_CMS_FILE))
if ($m.Detached -or $m.SignerInfos.Count -ne 1) {exit 2}
$s=$m.SignerInfos[0]
if ($s.DigestAlgorithm.Value -ne '2.16.840.1.101.3.4.2.1') {exit 3}
$m.CheckSignature($false)
$h=[Security.Cryptography.SHA256]::Create().ComputeHash($s.Certificate.RawData)
[BitConverter]::ToString($h).Replace('-','').ToLowerInvariant()
[Convert]::ToBase64String($m.ContentInfo.Content)"""
    r=subprocess.run([str(shell),"-NoProfile","-NonInteractive","-Command",script],
        env=dict(os.environ,KM_CMS_FILE=str(path)),capture_output=True,timeout=45,
        creationflags=subprocess.CREATE_NO_WINDOW)
    lines=r.stdout.decode("ascii").splitlines()
    if r.returncode or len(lines)!=2 or lines[0] not in TRUSTED_SIGNERS:
        raise ValueError("Manifest-Signatur ungültig")
    return base64.b64decode(lines[1],validate=True)


def check_manifest(info,path):
    if decode_signed(path)!=payload(info):
        raise ValueError("Manifest und Paket stimmen nicht überein")


def numeric(v):
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}",v):
        raise ValueError("Versionsnummer ungültig")
    return tuple(map(int,v.split(".")))


def check_floor(base,v):
    target=numeric(v)
    floor=base/"stable.version"
    if target<numeric(VERSION.split("-")[0]) or v==VERSION:
        raise ValueError("Version zu alt")
    try:
        with floor.open("r",encoding="ascii") as f:
            if target<numeric(f.read(32)):
                raise ValueError("Rückstufung blockiert")
    except FileNotFoundError:
        if floor.is_symlink():
            raise


def remember(base,v):
    import tempfile
    check_floor(base,v)
    with tempfile.NamedTemporaryFile(dir=base,delete=False) as f:
        f.write(v.encode("ascii"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,base/"stable.version")


def launch(path,info):
    import ctypes
    from ctypes import wintypes as w
    if os.name!="nt" or not TRUSTED_SIGNERS or path.is_symlink():
        raise ValueError("Keine Freigabe")
    base=Path(os.environ["LOCALAPPDATA"])/"KM-Updates"
    if path.parent.parent!=base or path.resolve()!=path or path.name!=info["name"]:
        raise ValueError("Unzulässiger Pfad")
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    create=k.CreateFileW
    create.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE]
    create.restype=w.HANDLE
    k.CloseHandle.argtypes=[w.HANDLE]
    lock=base/"install.lock"
    mutex=lock.open("xb")
    try:
        try:
            handle=create(str(path),0x80000000,1,None,3,0,None)
            if handle==w.HANDLE(-1).value:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                check_manifest(info,path.parent/"signed.p7m")
                if not verify(path,info) or not signature_ok(path):
                    raise ValueError("Signatur oder Prüfsumme ungültig")
                # Back up before advancing the local floor. A failed launch
                # must never leave the old application behind a newer floor.
                from .archive import backup_before_update
                check_floor(base,info["version"])
                backup_before_update()
                launch_with_floor(base,path,info["version"])
            finally:
                k.CloseHandle(handle)
        finally:
            mutex.close()
    finally:
        lock.unlink()


def launch_with_floor(base,path,version):
    """Called under install.lock, after verifying the file under a Windows read lock."""
    floor=base/"stable.version"
    if floor.is_symlink():raise ValueError("Versionsdatei prüfen.")
    previous=floor.read_bytes() if floor.exists() and floor.stat().st_size<=32 else None
    if floor.exists() and previous is None:raise ValueError("Versionsdatei ungültig.")
    remember(base,version)
    try:subprocess.Popen([str(path)],cwd=path.parent)
    except OSError:
        if previous is None:floor.unlink()
        else:
            from .archive import write
            write(floor,previous)
        raise
