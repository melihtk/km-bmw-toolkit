"""Manual release discovery only. Staging requires a pinned publisher."""
import hashlib
import json
import re
import urllib.request
from pathlib import Path

VERSION = "2.3.0-rc2"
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
        return candidate(json.loads(raw))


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
        dest=folder/info["name"]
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
        return dest
    except Exception:
        shutil.rmtree(folder,ignore_errors=True)
        raise
