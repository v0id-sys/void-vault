#!/usr/bin/env python3
"""Public or authenticated V0ID.ONLINE bootstrap; standard library only."""
import getpass
import hashlib
import json
import os
import re
import runpy
import shutil
import stat
import tempfile
import urllib.request
import urllib.error
import warnings
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

REPO = "v0id-sys/void-vault"
TAG = re.compile(r"void-online-preview-(\d+)\Z")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}\Z")
MAX_ZIP = 20 * 1024 * 1024
MAX_UNPACKED = 80 * 1024 * 1024

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        host = target.hostname or ""
        if target.scheme != "https" or target.username or target.password or not (
            host == "api.github.com" or host.endswith(".githubusercontent.com")
            or host.endswith(".blob.core.windows.net") or host.endswith(".amazonaws.com")
            or host.endswith(".actions.githubusercontent.com")):
            raise ValueError("Unexpected GitHub download redirect.")
        result = super().redirect_request(req,fp,code,msg,headers,newurl)
        if result and host != "api.github.com":
            for key in list(result.headers)+list(result.unredirected_hdrs):
                if key.lower() == "authorization": result.remove_header(key)
        return result

def request(opener, token, path, accept="application/vnd.github+json"):
    headers={"Accept":accept,"User-Agent":"V0ID-ONLINE-Bootstrap","X-GitHub-Api-Version":"2022-11-28"}
    if token: headers["Authorization"]="Bearer "+token
    return opener.open(urllib.request.Request("https://api.github.com"+path,headers=headers),timeout=30)

def select(releases):
    found=[]
    for r in releases:
        tag=TAG.fullmatch(str(r.get("tag_name","")))
        if not tag or r.get("draft") or r.get("prerelease"): continue
        for a in r.get("assets",[]):
            if a.get("name")=="V0ID.ONLINE.zip" and a.get("state")=="uploaded" and isinstance(a.get("id"),int) and a["id"]>0 and isinstance(a.get("size"),int) and 0<a["size"]<=MAX_ZIP and DIGEST.fullmatch(str(a.get("digest",""))):
                found.append((int(tag.group(1)),a))
    if not found: raise ValueError("No verified release is available yet.")
    return max(found,key=lambda x:x[0])

def unpack(archive, destination, number):
    seen=set();total=0
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            name=info.filename
            parts=PurePosixPath(name).parts
            mode=info.external_attr>>16
            if not parts or parts[0]!="V0ID.ONLINE" or len(parts)<2 or name.startswith("/") or "\\" in name or ".." in parts or stat.S_ISLNK(mode):
                raise ValueError("Unsafe release path.")
            relative=Path(*parts[1:])
            if relative in seen: raise ValueError("Duplicate release path.")
            seen.add(relative)
            dest=destination/relative
            if info.is_dir(): dest.mkdir(parents=True,exist_ok=True); continue
            total+=info.file_size
            if total>MAX_UNPACKED: raise ValueError("Release is too large.")
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as src,dest.open("xb") as out: shutil.copyfileobj(src,out)
    needed=("install.py","voidonline","app/build-number","app/baristore/launcher.py","app/baristore/discovery.py","app/baristore/auto_update.py",
            "V0ID-Loopback.yaml","V0ID-Icon.png","V0ID-Home.mobileconfig")
    if not all((destination/i).is_file() for i in needed): raise ValueError("Redesigned release isn't available yet. Wait for the GitHub build.")
    if int((destination/"app/build-number").read_text())!=number:raise ValueError("Release version mismatch.")
    if "def discover_public(" not in (destination/"app/baristore/discovery.py").read_text():raise ValueError("Wait for the public-mode build to finish publishing.")
    for p in destination.rglob("*.py"):
        compile(p.read_bytes(),str(p),"exec")

def token_prompt():
    # Do not fall back to echoed input. In terminals that cannot mask input, stop safely.
    with warnings.catch_warnings():
        warnings.simplefilter("error",getpass.GetPassWarning)
        return getpass.getpass("GitHub read-only token (hidden): ").strip()

def save_token(home, token):
    fd,name=tempfile.mkstemp(prefix=".github-",dir=home)
    try:
        os.chmod(name,0o600)
        with os.fdopen(fd,"w") as out: out.write(token+"\n")
        os.replace(name,home/"github-update-token")
    finally:
        if os.path.exists(name):os.unlink(name)

def install(token, docs=None, opener=None):
    docs=Path(docs or Path.home()/"Documents")
    if not docs.is_dir():raise ValueError("Open a-Shell or a-Shell mini and run the command there.")
    if not isinstance(token,str) or len(token)>512 or any(c.isspace() for c in token):raise ValueError("Enter a valid GitHub token.")
    opener=opener or urllib.request.build_opener(Redirect())
    home=docs/".void-online"
    if home.is_symlink():raise ValueError("Unexpected install directory.")
    home.mkdir(exist_ok=True,mode=0o700)
    # Avoid replacing files used by an active local session.
    if (home/"running").is_file():
        try:
            port,key=(home/"running").read_text().split()
            if not re.fullmatch(r"[a-f0-9]{32}",key) or not 1<=int(port)<=65535:raise ValueError()
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{int(port)}/{key}/api/ping",timeout=1) as response:
                active=response.status==200
        except Exception:active=False
        if active:raise ValueError("Close V0ID.ONLINE completely, then run setup again.")
    print("Checking the latest release over the current network…",flush=True)
    with request(opener,token,f"/repos/{REPO}/releases?per_page=50") as r:raw=r.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:raise ValueError("Release list is too large.")
    number,asset=select(json.loads(raw))
    existing=home/"app"/"build-number"
    if existing.is_file() and int(existing.read_text().strip())>number:raise ValueError("Refusing to install an older release.")
    print(f"Downloading build {number}…",flush=True)
    with tempfile.TemporaryDirectory(prefix="void-bootstrap-",dir=home) as td:
        stage=Path(td);archive=stage/"package.zip"
        h=hashlib.sha256();size=0
        if token:
            source=request(opener,token,f"/repos/{REPO}/releases/assets/{asset['id']}","application/octet-stream")
        else:
            url=f"https://github.com/{REPO}/releases/download/void-online-preview-{number}/V0ID.ONLINE.zip"
            source=opener.open(urllib.request.Request(url,headers={"User-Agent":"V0ID-ONLINE-Bootstrap"}),timeout=30)
        with source as src,archive.open("xb") as out:
            while True:
                data=src.read(128*1024)
                if not data:break
                size+=len(data)
                if size>asset["size"]:raise ValueError("Download exceeds published size.")
                h.update(data);out.write(data)
        if size!=asset["size"] or "sha256:"+h.hexdigest()!=asset["digest"]:raise ValueError("Release verification failed. Nothing installed.")
        pkg=stage/"package";pkg.mkdir()
        unpack(archive,pkg,number)
        if docs != Path.home()/"Documents":
            # Tests use a temporary Documents directory; no real phone files are touched.
            import importlib.util
            spec=importlib.util.spec_from_file_location("_void_install",pkg/"install.py")
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
            mod.DOCS=docs;mod.HOME=home;mod.main()
        else:
            runpy.run_path(str(pkg/"install.py"),run_name="__main__")
    if token: save_token(home,token)
    print("Setup complete. GitHub sync and automatic update checks are enabled.")
    print("Type voidonline to open the library. Device trust and signing identity are configured inside the app.")
    return number

if __name__=="__main__":
    try:
        install(globals().get("BOOTSTRAP_TOKEN",""))
        if globals().get("BOOTSTRAP_LAUNCH"):
            import sys
            command=Path.home()/"Documents/bin/voidonline"
            sys.argv=[str(command)]
            runpy.run_path(str(command),run_name="__main__")
    except getpass.GetPassWarning:
        print("This terminal cannot hide password input. Use the private release manual install instead.")
        raise SystemExit(1)
    except urllib.error.HTTPError as e:
        print(f"GitHub refused the request ({e.code}). Check that void-vault is public or that your optional credential has read access.")
        raise SystemExit(1)
    except Exception as e:
        # Do not expose request URLs or credentials in tracebacks.
        print(str(e) if isinstance(e,ValueError) and len(str(e))<150 else "Setup failed. Check connectivity and try again.")
        raise SystemExit(1)
