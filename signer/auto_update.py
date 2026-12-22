"""Owner-approved private-release updater, run before starting the signing UI."""
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from .github_catalog import SafeRedirect

REPO = "v0id-sys/void-vault"
TOKEN_NAME = "github-update-token"
TAG = re.compile(r"void-online-preview-(\d+)\Z")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
MAX_ZIP = 20 * 1024 * 1024
MAX_UNPACKED = 80 * 1024 * 1024

def read_token(home):
    try:
        path = Path(home)/TOKEN_NAME
        if path.is_symlink() or path.stat().st_size > 512: return ""
        token = path.read_text().strip()
        return token if token and not any(c.isspace() for c in token) else ""
    except OSError: return ""

def select_release(releases, current):
    candidates=[]
    for release in releases:
        tag=TAG.fullmatch(str(release.get("tag_name","")))
        if not tag or release.get("draft") or release.get("prerelease"): continue
        number=int(tag.group(1))
        if number<=current: continue
        for a in release.get("assets",[]):
            if a.get("name")!="V0ID.ONLINE.zip" or a.get("state")!="uploaded": continue
            size=a.get("size")
            if not isinstance(size,int) or not 0<size<=MAX_ZIP or not DIGEST.fullmatch(str(a.get("digest",""))): continue
            asset_id=a.get("id")
            if isinstance(asset_id,int) and asset_id>0: candidates.append((number,a))
    return max(candidates,key=lambda x:x[0]) if candidates else None

def remove_tree(path):
    if not path.exists(): return
    for root,dirs,files in os.walk(path,topdown=False):
        for name in files: (Path(root)/name).unlink()
        for name in dirs:
            p=Path(root)/name
            if p.is_symlink(): p.unlink()
            else: p.rmdir()
    path.rmdir()

def unpack_app(archive, stage, number):
    """Never extract arbitrary paths, symlinks or application data."""
    seen=set(); total=0
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            name=info.filename
            parts=PurePosixPath(name).parts
            if not name.startswith("V0ID.ONLINE/app/"): continue
            if len(parts)<3 or "\\" in name or ".." in parts or name.startswith("/") or stat.S_ISLNK(info.external_attr>>16):
                raise ValueError("Unsafe update ZIP.")
            relative=Path(*parts[2:])
            if relative in seen: raise ValueError("Duplicate update path.")
            seen.add(relative)
            dest=stage/relative
            if info.is_dir(): dest.mkdir(parents=True,exist_ok=True); continue
            total+=info.file_size
            if total>MAX_UNPACKED: raise ValueError("Update too large.")
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as i, dest.open("xb") as o: shutil.copyfileobj(i,o)
        for file in ("baristore/launcher.py","baristore/main.py","baristore/private_library.py","baristore/auto_update.py","build-number"):
            if not (stage/file).is_file(): raise ValueError("Incomplete update.")
        if int((stage/"build-number").read_text())!=number: raise ValueError("Update version mismatch.")
        for file in stage.rglob("*.py"):
            compile(file.read_bytes(),str(file),"exec")
        # Keep the installed bootstrap usable across updates; no arbitrary files outside app/ are taken.

def running(home):
    try:
        port,key=(home/"running").read_text().split()
        if not re.fullmatch(r"[0-9a-f]{32}",key): return False
        port=int(port)
        if not 1<=port<=65535: return False
        req=urllib.request.Request(f"http://127.0.0.1:{port}/{key}/api/ping")
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=1.2) as r:
            return r.status==200
    except Exception: return False

def check(home):
    home=Path(home)
    token=read_token(home)
    if not token or running(home): return
    current=home/"app"
    old=home/"app.old"
    stage=home/"app.new"
    if not current.exists() and old.exists(): old.rename(current)
    try: number=int((current/"build-number").read_text())
    except (OSError, ValueError): number=0
    opener=urllib.request.build_opener(SafeRedirect())
    def req(path, accept):
        return opener.open(urllib.request.Request("https://api.github.com"+path,headers={
          "Authorization":"Bearer "+token,"Accept":accept,
          "User-Agent":"V0ID-ONLINE-Updater","X-GitHub-Api-Version":"2022-11-28"
        }),timeout=12)
    archive=None
    try:
        with req(f"/repos/{REPO}/releases?per_page=50","application/vnd.github+json") as r:
            data=r.read(2*1024*1024+1)
        if len(data)>2*1024*1024: raise ValueError()
        candidate=select_release(json.loads(data),number)
        if not candidate:return
        new_number,asset=candidate
        print(f"V0ID.ONLINE: downloading build {new_number}…")
        fd,p=tempfile.mkstemp(prefix="update-",suffix=".zip",dir=home);archive=Path(p)
        h=hashlib.sha256();count=0;end=time.monotonic()+45
        with os.fdopen(fd,"wb") as out, req(f"/repos/{REPO}/releases/assets/{asset['id']}","application/octet-stream") as r:
            while True:
                data=r.read(128*1024)
                if not data: break
                count+=len(data)
                if count>asset["size"] or time.monotonic()>end: raise ValueError()
                h.update(data);out.write(data)
        if count!=asset["size"] or "sha256:"+h.hexdigest()!=asset["digest"]: raise ValueError()
        remove_tree(stage);stage.mkdir(mode=0o700)
        unpack_app(archive,stage,new_number)
        if running(home): raise ValueError()
        remove_tree(old);current.rename(old)
        try: stage.rename(current)
        except BaseException:
            old.rename(current);raise
        # Retain previous build until next successful update. Only code, not credentials.
        print(f"V0ID.ONLINE: updated to build {new_number}.")
    except Exception:
        print("V0ID.ONLINE: update unavailable; opening installed build.")
    finally:
        if archive is not None and archive.exists():archive.unlink()
        remove_tree(stage)
