"""One Tor-only release channel, shared by the GitHub packager and the phone."""
import hashlib
import json
import os
import plistlib
import re
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from urllib.request import Request

REPO = "v0id-sys/null-browser"
ASSET = "NULL-unsigned.ipa"
BUNDLE = "personal.nullbrowser.app"
TAG = re.compile(r"null-ios-build-([0-9]{1,12})-([0-9]{1,8})")
MAX_BYTES = 512 * 1024 * 1024
_guard = threading.Lock()

class Invalid(ValueError): pass

def rank(tag):
    match = TAG.fullmatch(tag) if isinstance(tag,str) else None
    return tuple(map(int,match.groups())) if match else (0,0)

def newest(releases):
    if not isinstance(releases,list):
        raise Invalid("Invalid GitHub release list.")
    candidate = max((r for r in releases if isinstance(r,dict) and not r.get("draft")
                     and not r.get("prerelease") and rank(r.get("tag_name"))[0] >= 10),
                    key=lambda r:rank(r["tag_name"]),default=None)
    if not candidate:
        raise Invalid("Waiting for a published NULL Tor build.")
    assets = [a for a in candidate.get("assets",[]) if isinstance(a,dict) and a.get("name")==ASSET
              and a.get("state")=="uploaded"]
    if len(assets)!=1:
        raise Invalid("The newest Tor build is missing its unsigned IPA.")
    size,digest=assets[0].get("size"),assets[0].get("digest")
    if type(size) is not int or not 0<size<=MAX_BYTES or not re.fullmatch(r"sha256:[0-9a-f]{64}",str(digest)):
        raise Invalid("Missing or invalid NULL size or checksum.")
    return candidate["tag_name"],size,digest[7:]

def inspect(path,tag,inspector):
    info=inspector(path,BUNDLE)
    number,attempt=rank(tag)
    with zipfile.ZipFile(path) as z:
        p=plistlib.loads(z.read("Payload/NULL.app/Info.plist"))
    # Run 10 predates the transport field. Accept only its known Tor version.
    legacy=number==10 and info["version"]=="0.3.2" and info["build"]=="7"
    if not legacy and not (number>=11 and p.get("NULLTransport")=="Tor"
                           and info["build"]==f"{number}.{attempt}"):
        raise Invalid("NULL must be a Tor build matching the published release.")
    if info["bundle"]!=BUNDLE or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}",info["version"]):
        raise Invalid("Unexpected NULL app identity.")
    return info

def checksum(path):
    with path.open("rb") as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(256*1024),b""): h.update(b)
    return h.hexdigest()

def current(dirs):
    choices=[]
    for root in dirs:
        marker=root/"NULL.json"
        if not marker.is_file(): continue
        try:
            r=json.loads(marker.read_text())
            tag=r["tag"]
            if rank(tag)[0]<10 or r["bundle"]!=BUNDLE or r["transport"]!="Tor": raise ValueError()
            if not re.fullmatch("[a-f0-9]{64}",r["sha256"]): raise ValueError()
            if r["file"] not in (ASSET,r["sha256"]+".ipa"): raise ValueError()
            path=root/r["file"]
            if path.is_symlink() or not path.is_file() or path.stat().st_size!=r["bytes"]: raise ValueError()
            choices.append((r,path))
        except (KeyError,OSError,TypeError,ValueError):
            raise Invalid("NULL package needs a verified refresh.") from None
    return max(choices,key=lambda pair:rank(pair[0]["tag"]),default=None)

def refresh(gh,inspector,root,seed=None,app=None,*,releases=None):
    """Commit metadata only after a complete download. Never stage or sign in background."""
    with _guard:
        if app: app.step("Checking NULL Tor release")
        if releases is None:
            releases=gh.json("/repos/"+REPO+"/releases?per_page=100")
        tag,size,digest=newest(releases)
        roots=[root]+([seed] if seed else [])
        try: saved=current(roots)
        except Invalid: saved=None
        if saved:
            rec,path=saved
            if rank(rec["tag"])>rank(tag):
                raise Invalid("GitHub returned an older NULL release. Downgrade blocked.")
            if rec["tag"]==tag:
                if rec["sha256"]!=digest: raise Invalid("Published checksum changed. Update blocked.")
                if checksum(path)==digest:
                    inspect(path,tag,inspector)
                    return saved
        root.mkdir(parents=True,exist_ok=True)
        if app: app.step("Updating NULL Tor")
        show=app.downloading() if app else None
        req=Request(f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}",headers={"User-Agent":"V0ID-ONLINE"})
        total=0
        h=hashlib.sha256()
        deadline=time.monotonic()+600
        fd,tmp=tempfile.mkstemp(prefix=".null-",suffix=".partial",dir=root)
        partial=Path(tmp)
        try:
            with os.fdopen(fd,"wb") as out, gh.opener.open(req,timeout=30) as src:
                while True:
                    if app: app.check_cancel()
                    if time.monotonic()>deadline: raise Invalid("NULL download timed out.")
                    data=src.read(128*1024)
                    if not data: break
                    total+=len(data)
                    if total>size: raise Invalid("NULL download exceeds published size.")
                    out.write(data)
                    h.update(data)
                    if show: show(total,size)
            if total!=size or h.hexdigest()!=digest:
                raise Invalid("NULL download incomplete or checksum mismatch.")
            info=inspect(partial,tag,inspector)
            if app: app.check_cancel()
            name=digest+".ipa"
            rec=dict(info,id="null-ios",name="NULL",transport="Tor",tag=tag,bytes=size,
                     sha256=digest,file=name,description="Tor browser for iPhone")
            target=root/name
            os.replace(partial,target)
            partial.write_text(json.dumps(rec,indent=2)+"\n")
            os.replace(partial,root/"NULL.json")
            for old in root.glob("*.ipa"):
                if old!=target and re.fullmatch("[0-9a-f]{64}.ipa",old.name):
                    try: old.unlink()
                    except OSError: pass
            return rec,target
        finally:
            partial.unlink(missing_ok=True)
