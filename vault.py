#!/usr/bin/env python3
"""V0ID Vault: owner's local app catalog, not an iOS signing authority."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
import zipfile

CATALOG_REPO = "v0id-sys/void-vault"
API = "https://api.github.com"
MAX_FILE = 2 * 1024**3
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
DEFAULT_CATALOG = {
    "schema": 1,
    "apps": [
        {"id":"null-ios","name":"NULL","description":"Private surface-web browser for iPhone.","platform":"iOS","repo":"v0id-sys/null-browser","branch":"main","artifact":"NULL-iOS-unsigned","package":"NULL-unsigned.ipa","bundle":"personal.nullbrowser.app"},
        {"id":"null-windows","name":"NULL","description":"Windows x64 desktop browser.","platform":"Windows","repo":"v0id-sys/null-browser","branch":"main","artifact":"NULL-Windows-x64","package":"NULL.exe"}
    ]
}


class VaultError(Exception):
    pass


class SafeRedirect(HTTPRedirectHandler):
    """Never forward a GitHub token to an artifact storage/CDN host."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        host = target.hostname or ""
        allowed = (host == "api.github.com" or
                   host.endswith(".githubusercontent.com") or
                   host.endswith(".blob.core.windows.net") or
                   host.endswith(".actions.githubusercontent.com") or
                   host.endswith(".amazonaws.com"))
        if target.scheme != "https" or not allowed or target.username or target.password:
            raise VaultError("GitHub returned an unexpected download address.")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and host != "api.github.com":
            for key in list(redirected.headers) + list(redirected.unredirected_hdrs):
                if key.lower() == "authorization":
                    redirected.remove_header(key)
        return redirected


class GitHub:
    def __init__(self, token):
        self.token = token
        self.opener = build_opener(SafeRedirect())

    def request(self, path, accept="application/vnd.github+json"):
        if not path.startswith("/") or path.startswith("//"):
            raise VaultError("Invalid repository path.")
        headers={"Accept":accept,"User-Agent":"V0ID-Vault/0.1","X-GitHub-Api-Version":"2022-11-28"}
        if self.token: headers["Authorization"]="Bearer "+self.token
        req=Request(API+path,headers=headers)
        try:
            return self.opener.open(req, timeout=getattr(self,"request_timeout",90))
        except HTTPError as e:
            if e.code in (401, 403, 404):
                raise VaultError(f"GitHub {e.code}: check token, repository access and read-only Actions/Contents permissions.") from None
            if e.code == 410:
                raise VaultError("This artifact has expired. Run a fresh build.") from None
            raise VaultError(f"GitHub request failed ({e.code}).") from None
        except URLError:
            raise VaultError("Could not connect securely to GitHub.") from None

    def json(self, path):
        with self.request(path) as response:
            raw = response.read(4*1024*1024+1)
            if len(raw) > 4*1024*1024:
                raise VaultError("GitHub metadata is too large.")
            return json.loads(raw)

    def catalog(self):
        record = self.json("/repos/" + CATALOG_REPO + "/contents/catalog.json?ref=main")
        if record.get("encoding") != "base64":
            raise VaultError("Unexpected catalog format.")
        return validate_catalog(json.loads(base64.b64decode(record["content"])))

    def latest(self, app):
        if app.get("releaseAsset"):
            releases = self.json("/repos/" + app["repo"] + "/releases?per_page=20")
            for release in releases:
                if release.get("draft") or release.get("prerelease"): continue
                for asset in release.get("assets", []):
                    if asset.get("name") == app["releaseAsset"]:
                        return {"id":int(asset["id"]),"kind":"release","created":asset.get("updated_at",""),
                                "expires":"","bytes":int(asset.get("size",0)),"digest":asset.get("digest") or "",
                                "commit":release.get("tag_name","Release")}
            return None
        path = "/repos/" + app["repo"] + "/actions/artifacts?" + urlencode({"name":app["artifact"],"per_page":100})
        items = self.json(path).get("artifacts", [])
        options = [a for a in items if a.get("name") == app["artifact"] and not a.get("expired") and
                   (a.get("workflow_run") or {}).get("head_branch") == app["branch"]]
        options.sort(key=lambda a:(a.get("created_at",""), a.get("id",0)), reverse=True)
        if not options:
            return None
        a = options[0]
        sha = (a.get("workflow_run") or {}).get("head_sha","")
        return {"id": int(a["id"]), "kind":"artifact", "created": a.get("created_at",""), "expires":a.get("expires_at",""),
                "bytes": int(a.get("size_in_bytes",0)), "digest":a.get("digest") or "", "commit": sha[:10]}

    def download(self, repo, artifact, destination):
        route=(f"/repos/{repo}/releases/assets/{int(artifact['id'])}" if artifact.get("kind")=="release"
               else f"/repos/{repo}/actions/artifacts/{int(artifact['id'])}/zip")
        with self.request(route,"application/octet-stream") as source, open(destination, "wb") as out:
            count, digest = copy_limited(source, out)
        if artifact.get("bytes") and count != artifact["bytes"]:
            raise VaultError("Artifact length mismatch. Refresh and retry.")
        expected = artifact.get("digest","")
        if expected and expected.lower() != "sha256:" + digest:
            raise VaultError("GitHub artifact checksum mismatch.")
        return digest


def validate_catalog(doc):
    if not isinstance(doc,dict) or doc.get("schema") != 1 or not isinstance(doc.get("apps"),list):
        raise VaultError("Invalid catalog.")
    apps, seen = [], set()
    for a in doc["apps"][:100]:
        if not isinstance(a,dict) or not isinstance(a.get("id"),str) or not ID_RE.fullmatch(a["id"]) or a["id"] in seen:
            raise VaultError("Invalid or duplicate app ID.")
        if not isinstance(a.get("repo"),str) or not REPO_RE.fullmatch(a["repo"]) or not a["repo"].startswith("v0id-sys/"):
            raise VaultError("Catalog source must be a repository owned by v0id-sys.")
        if a.get("platform") not in ("iOS","Windows"):
            raise VaultError("Unsupported platform.")
        for key in ("name","description","package"):
            if not isinstance(a.get(key),str) or not a[key] or len(a[key]) > 240:
                raise VaultError("Missing or oversized catalog entry.")
        if a.get("releaseAsset"):
            if a["platform"] != "iOS" or a["releaseAsset"] != a["package"]:
                raise VaultError("Release sources currently support direct IPA assets only.")
        elif not all(isinstance(a.get(k),str) and 0<len(a[k])<=240 for k in ("artifact","branch")):
            raise VaultError("Build source requires artifact and branch.")
        if Path(a["package"]).name != a["package"] or "\\" in a["package"]:
            raise VaultError("Invalid package filename.")
        if a["platform"] == "iOS" and (not a["package"].endswith(".ipa") or not a.get("bundle")):
            raise VaultError("An iOS entry needs a package and bundle identifier.")
        seen.add(a["id"])
        apps.append(dict(a))
    return apps


def copy_limited(source, out, maximum=MAX_FILE, total=None):
    h, count = hashlib.sha256(), 0
    while total is None or count < total:
        amount = min(1024*1024, total-count) if total is not None else 1024*1024
        chunk = source.read(amount)
        if not chunk: break
        count += len(chunk)
        if count > maximum:
            raise VaultError("File exceeds 2 GiB limit.")
        out.write(chunk)
        h.update(chunk)
    if total is not None and count != total:
        raise VaultError("Download interrupted.")
    return count,h.hexdigest()


def inspect_ipa(path, expected_bundle=None):
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            info_names = [x for x in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", x)]
            if len(info_names) != 1:
                raise VaultError("IPA must contain exactly one main app.")
            if archive.getinfo(info_names[0]).file_size > 1024*1024:
                raise VaultError("Info.plist is too large.")
            info = plistlib.loads(archive.read(info_names[0]))
            bundle = info.get("CFBundleIdentifier","")
            executable = info.get("CFBundleExecutable","")
            if not isinstance(bundle,str) or not bundle or not isinstance(executable,str) or not executable or "/" in executable or "\\" in executable:
                raise VaultError("Invalid IPA bundle metadata.")
            if expected_bundle and bundle != expected_bundle:
                raise VaultError("IPA bundle ID does not match the catalog.")
            if info.get("CFBundlePackageType") != "APPL":
                raise VaultError("IPA is not an application.")
            exe = info_names[0].rsplit("/",1)[0] + "/" + executable
            with archive.open(exe) as input:
                header = input.read(8)
            if len(header) < 8 or header[:4] not in (b"\xcf\xfa\xed\xfe",b"\xca\xfe\xba\xbe",b"\xca\xfe\xba\xbf"):
                raise VaultError("Application has no recognized 64-bit Mach-O executable.")
            if header[:4] == b"\xcf\xfa\xed\xfe" and struct.unpack("<I",header[4:])[0] != 0x0100000c:
                raise VaultError("Application executable is not ARM64.")
            return {"bundle":bundle, "version":str(info.get("CFBundleShortVersionString","?")),
                    "build":str(info.get("CFBundleVersion","?")), "name":str(info.get("CFBundleDisplayName") or info.get("CFBundleName") or bundle),
                    "minimumOS":str(info.get("MinimumOSVersion","Unknown"))}
    except (zipfile.BadZipFile, KeyError, ValueError, plistlib.InvalidFileException):
        raise VaultError("The IPA does not contain a valid app bundle.") from None


def unpack_artifact(outer, app, destination):
    """Only read the declared IPA member; never extract attacker-chosen file paths."""
    with zipfile.ZipFile(outer) as archive:
        if app["platform"] == "Windows":
            # The desktop package may include native DLLs and checksums. Keep the outer ZIP intact.
            if app["package"] not in archive.namelist():
                raise VaultError("Expected Windows executable is absent.")
            with archive.open(app["package"]) as exe:
                if exe.read(2) != b"MZ":
                    raise VaultError("Expected Windows executable is not PE format.")
            with open(outer,"rb") as source, open(destination,"wb") as out:
                _, digest = copy_limited(source,out)
            return digest, {}
        infos = [i for i in archive.infolist() if i.filename == app["package"]]
        if len(infos) != 1 or infos[0].file_size > MAX_FILE:
            raise VaultError("The expected IPA is absent or too large.")
        with archive.open(infos[0]) as source, open(destination,"wb") as out:
            _, digest = copy_limited(source, out)
        checks = [i for i in archive.infolist() if i.filename == "SHA256SUMS.txt" and i.file_size < 64*1024]
        if checks:
            for line in archive.read(checks[0]).decode("utf-8-sig").splitlines():
                parts = line.split(maxsplit=1)
                if len(parts) == 2 and parts[1].lstrip("* ") == app["package"] and parts[0].lower() != digest:
                    raise VaultError("IPA checksum does not match the build.")
        return digest, inspect_ipa(destination, app.get("bundle"))


class Vault:
    def __init__(self, root, files):
        self.root, self.files = root, files
        root.mkdir(parents=True,exist_ok=True,mode=0o700)
        files.mkdir(parents=True,exist_ok=True)
        self.lock = threading.RLock()
        self.token = ""
        self.apps = validate_catalog(DEFAULT_CATALOG)
        self.records = self.load("records.json", {})
        self.latest = {}
        self.errors = {}
        self.catalog_error = ""

    def load(self, name, default):
        try:
            return json.loads((self.root/name).read_text())
        except (OSError,ValueError):
            return default

    def save(self, name, content):
        path = self.root/name
        with tempfile.NamedTemporaryFile("w",dir=self.root,delete=False,encoding="utf8") as tmp:
            os.chmod(tmp.name,0o600)
            json.dump(content,tmp)
            temp=tmp.name
        os.replace(temp,path)

    def set_token(self, token):
        if not isinstance(token,str) or len(token) > 512 or not token.strip() or any(c.isspace() for c in token):
            raise VaultError("Enter a valid GitHub access token.")
        # Token stays in the current process only; never placed in browser storage.
        self.token=token

    def sync(self):
        if not self.token:
            raise VaultError("Connect your GitHub token first.")
        gh=GitHub(self.token)
        self.catalog_error=""
        try:
            self.apps=gh.catalog()
        except VaultError as e:
            self.catalog_error="Catalog could not refresh. Using the last catalog: "+str(e)
        for app in self.apps:
            try:
                self.latest[app["id"]]=gh.latest(app)
                self.errors.pop(app["id"],None)
            except VaultError as e:
                self.errors[app["id"]]=str(e)

    def all(self):
        result=[]
        for app in self.apps:
            aid=app["id"]
            result.append({**app,"latest":self.latest.get(aid),"downloaded":self.records.get(aid),"error":self.errors.get(aid)})
        for aid, record in self.records.items():
            if aid.startswith("local-"):
                result.append({"id":aid,"name":record.get("name","Imported app"),"description":"Local IPA from Files.",
                               "platform":"iOS","downloaded":record,"latest":None})
        return {"connected":bool(self.token),"apps":result,"catalogError":self.catalog_error,
                "files":str(self.files.name)}

    def fetch(self, aid):
        app=next((a for a in self.apps if a["id"]==aid),None)
        artifact=self.latest.get(aid)
        if not self.token or not app or not artifact or self.errors.get(aid):
            raise VaultError("Refresh the catalog before downloading.")
        gh=GitHub(self.token)
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            outer=Path(td)/"artifact.zip"
            gh.download(app["repo"],artifact,outer)
            suffix=".ipa" if app["platform"]=="iOS" else ".zip"
            package=Path(td)/("package"+suffix)
            if artifact.get("kind")=="release":
                info=inspect_ipa(outer, app.get("bundle"))
                with open(outer,"rb") as source, open(package,"wb") as out:
                    _,digest=copy_limited(source,out)
            else:
                digest, info=unpack_artifact(outer, app, package)
            filename=f"{aid}-{artifact['id']}{suffix}"
            target=self.files/filename
            os.replace(package,target)
        record={**info,"artifactId":artifact["id"],"sha256":digest,"file":filename,"bytes":target.stat().st_size}
        self.records[aid]=record
        self.save("records.json", self.records)
        return record

    def import_ipa(self, source, count):
        if not 0<count<=MAX_FILE:
            raise VaultError("Choose an IPA under 2 GiB.")
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            path=Path(td)/"import.ipa"
            with open(path,"wb") as out:
                _,digest=copy_limited(source,out,total=count)
            info=inspect_ipa(path)
            aid="local-"+hashlib.sha256(info["bundle"].encode()).hexdigest()[:16]
            filename=f"{aid}-{digest[:12]}.ipa"
            target=self.files/filename
            os.replace(path,target)
        record={**info,"sha256":digest,"file":filename,"bytes":target.stat().st_size}
        self.records[aid]=record
        self.save("records.json",self.records)
        return record


# All resources are bundled. The local UI has no remote scripts, analytics or fonts.
PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><title>V0ID Vault</title>
<style>
:root{color-scheme:dark;--bg:#0b1016;--panel:#141d28;--line:#293744;--muted:#94a6b5;--mint:#83ebc5;--bright:#edf5f6}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--bright);font:15px -apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;min-height:100vh}main{max-width:800px;margin:auto;padding:20px 18px 48px}header{display:flex;align-items:center;justify-content:space-between;padding:12px 0 23px}h1{font-size:26px;margin:0;letter-spacing:-1px}h2{font-size:26px;letter-spacing:-.65px;margin:0 0 8px}h3{font-size:19px;margin:0}p{margin:7px 0;line-height:1.5}.mark{display:grid;place-items:center;width:44px;height:44px;background:var(--mint);color:#10251f;font-weight:950;font-size:24px;border-radius:14px;transform:rotate(-5deg)}.identity{display:flex;gap:13px;align-items:center}.sub{color:var(--muted);font-size:13px}.dot{width:9px;height:9px;border-radius:50%;background:#64748b;display:inline-block;margin-right:6px}.dot.live{background:var(--mint);box-shadow:0 0 12px #83ebc580}.hero{background:linear-gradient(135deg,#133228,#14202d 65%);border:1px solid #325143;border-radius:23px;padding:23px;margin-bottom:17px}.hero p{max-width:540px;color:#bfd8d2}.search{display:flex;gap:8px;margin:20px 0 12px}input{background:#101923;border:1px solid var(--line);border-radius:12px;padding:13px;color:var(--bright);font:inherit;width:100%;min-width:0}button{border:0;cursor:pointer;border-radius:12px;padding:12px 15px;font-family:inherit;font-size:14px;font-weight:600;color:var(--bright);background:#253442;white-space:nowrap;min-height:42px}button:disabled{opacity:.4;cursor:not-allowed}.primary{background:var(--mint);color:#09251c}.outline{background:transparent;border:1px solid var(--line)}.row{display:flex;align-items:center;gap:12px}.spread{justify-content:space-between}.filters{display:flex;gap:8px;margin:12px 0 20px;overflow:auto}.filter.active{background:#d3f6e8;color:#13251f}.filter{background:#18232e}.label{font-size:12px;color:var(--mint);font-weight:700;letter-spacing:.25px}.grid{display:grid;gap:12px}.app{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:16px}.icon{width:59px;height:59px;flex-shrink:0;border-radius:16px;background:#273e3a;display:grid;place-items:center;font-size:26px;color:var(--mint);font-weight:800}.body{flex:1;min-width:0}.meta{word-break:break-word;color:var(--muted);font-size:12px}.tag{font-size:12px;background:#243b33;color:var(--mint);border-radius:9px;padding:5px 8px}.details{border-top:1px solid var(--line);margin-top:13px;padding-top:12px;display:flex;justify-content:space-between;gap:9px;align-items:center}.setup{margin:15px 0;background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:16px}.setup input{margin:10px 0}.actions{display:flex;flex-wrap:wrap;gap:9px;margin:10px 0}.msg{padding:12px 14px;border-radius:12px;background:#202b38;word-break:break-word;color:var(--bright);margin:10px 0;font-size:13px}.err{background:#3d252b;color:#f6bdc5}.ok{background:#163a2f;color:#c6f6e1}.hidden{display:none!important}.small{font-size:12px}.bottom{margin-top:20px;display:flex;gap:8px;flex-wrap:wrap}.links{color:var(--mint);text-decoration:none}.separator{height:1px;background:var(--line);margin:20px 0}.empty{text-align:center;color:var(--muted);padding:25px}button:focus-visible,input:focus-visible{outline:2px solid var(--mint)}@media(min-width:650px){.grid{grid-template-columns:1fr 1fr}.app .details{align-items:flex-start;flex-direction:column}}
</style></head>
<body><main>
<header><div class="identity"><div class="mark">V</div><div><h1>V0ID Vault</h1><div class="sub">Private app library</div></div></div><div class="sub"><span class="dot" id="dot"></span><span id="connection">Local</span></div></header>
<section class="hero"><div class="label">YOUR BUILDS</div><h2>Make it. Install it.</h2><p>Browse your private GitHub builds, keep verified packages on this device, and send IPAs to your local signer.</p><div class="actions"><button id="sync" class="primary">Check for updates</button><button id="setupToggle" class="outline">GitHub access</button></div></section>
<section id="setup" class="setup hidden"><h3>Connect private repositories</h3><p class="sub">Use a fine-grained read-only GitHub token for void-vault and your connected build repos. Your token stays in this running process, not in storage or GitHub files.</p><input id="token" type="password" placeholder="GitHub access token" autocomplete="off" autocapitalize="off" spellcheck="false"><div class="actions"><button class="primary" id="connect">Connect</button><button id="disconnect">Disconnect</button></div><p class="sub">Do not share your token with anyone, including chat. Make it on GitHub under Settings → Developer settings → Fine-grained tokens.</p></section>
<div id="message" class="msg hidden" role="status" aria-live="polite"></div>
<div class="row spread"><h3>Library</h3><button id="import" class="outline">＋ Import IPA</button><input class="hidden" id="file" type="file" accept=".ipa"></div>
<div class="search"><input id="search" type="search" placeholder="Find an app" aria-label="Find an app"></div>
<div class="filters" id="filters"><button class="filter active" data-filter="All">All</button><button class="filter" data-filter="iOS">iPhone</button><button class="filter" data-filter="Windows">Windows</button><button class="filter" data-filter="Saved">Saved</button></div>
<section id="apps" class="grid"></section>
<div class="separator"></div><h3>Install on iPhone</h3><p class="sub">Download an IPA, then open your existing BariStore → Add IPA from Files. Choose the file in a-Shell mini (or a-Shell) → VoidVault. Sign using your own Apple account or valid certificate. Vault does not change your signing setup.</p>
<div class="bottom"><button id="signer" class="outline">Open BariStore</button><button id="quit" class="outline">Stop Vault</button></div>
</main><script>
const $=x=>document.getElementById(x);let state={apps:[],connected:false},filter='All',busy=false;
const safe=(tag,text,cls)=>{let n=document.createElement(tag);n.textContent=text??'';if(cls)n.className=cls;return n};
function note(text,kind=''){const n=$('message');n.className='msg '+(kind||'');n.textContent=text;n.classList.toggle('hidden',!text)}
async function api(path,data){const options={headers:{'X-Vault-Request':'1'},cache:'no-store'};if(data!==undefined){options.method='POST';options.headers['Content-Type']='application/json';options.body=JSON.stringify(data)}const r=await fetch('api/'+path,options);const j=await r.json();if(!r.ok)throw Error(j.error||'Request failed');return j}
function setBusy(v){busy=v;$('sync').disabled=v;$('connect').disabled=v;$('disconnect').disabled=v;$('import').disabled=v;render()}
async function refresh(){state=await api('state');$('dot').classList.toggle('live',state.connected);$('connection').textContent=state.connected?'Connected':'Local';render()}
function render(){let root=$('apps');root.replaceChildren();let q=$('search').value.toLowerCase();const list=state.apps.filter(a=>(filter==='All'||(filter==='Saved'?a.downloaded:a.platform===filter))&&[a.name,a.description,a.repo].join(' ').toLowerCase().includes(q));for(let a of list){let card=safe('article','','app'),head=safe('div','','row'),ic=safe('div',a.name.slice(0,1).toUpperCase(),'icon'),b=safe('div','','body');b.append(safe('h3',a.name),safe('p',a.platform+' · '+a.description,'sub'));head.append(ic,b);card.append(head);let d=a.downloaded,l=a.latest;const updated=d&&l&&d.artifactId!==l.id;const tag=safe('span',updated?'Update available':d?'Saved locally':l?'Build available':'Not synced','tag');card.append(tag);if(l)card.append(safe('p','Build '+l.commit+' · '+l.created.slice(0,10),'meta'));if(d){card.append(safe('p',(d.version?'v'+d.version+' · ':'')+d.file,'meta'));card.append(safe('p','SHA-256 '+d.sha256.slice(0,16)+'…','meta'))}if(a.error)card.append(safe('p',a.error,'msg err'));let details=safe('div','','details');let btn=safe('button',d?(updated?'Download update':'Download again'):'Download','primary');btn.disabled=busy||!l||!!a.error;btn.onclick=()=>task(async()=>{let x=await api('download',{id:a.id});note('Saved '+x.file+(a.platform==='iOS'?'. Open BariStore and select it from Files.':'. Transfer the ZIP to Windows and extract it.'),'ok')});if(l)details.append(btn);if(a.repo){let link=safe('a','GitHub builds','links small');link.href='https://github.com/'+a.repo+'/actions';link.target='_blank';link.rel='noreferrer noopener';details.append(link)}if(!l&&d)details.append(safe('span','Ready to select from Files','sub'));card.append(details);root.append(card)}if(!list.length)root.append(safe('div','No matching apps.','empty'))}
async function task(fn){if(busy)return;setBusy(true);try{await fn();await refresh()}catch(e){note(e.message,'err')}finally{setBusy(false)}}
$('sync').onclick=()=>task(async()=>{note('Checking private repositories…');await api('sync',{});await refresh();note(state.catalogError||'Catalog refreshed.',state.catalogError?'err':'ok')});$('setupToggle').onclick=()=>$('setup').classList.toggle('hidden');
$('connect').onclick=()=>task(async()=>{let token=$('token').value.trim();$('token').value='';await api('connect',{token});note('Connected. Checking for builds…');await api('sync',{});await refresh();$('setup').classList.add('hidden');note(state.catalogError||'Catalog refreshed.',state.catalogError?'err':'ok')});
$('disconnect').onclick=()=>task(async()=>{await api('disconnect',{});note('Disconnected. Your token was forgotten.','ok')});
$('search').oninput=render;document.querySelectorAll('.filter').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;document.querySelectorAll('.filter').forEach(x=>x.classList.toggle('active',x===b));render()});
$('import').onclick=()=>$('file').click();$('file').onchange=()=>task(async()=>{let f=$('file').files[0];if(!f)return;note('Importing IPA locally…');let r=await fetch('api/import',{method:'POST',headers:{'X-Vault-Request':'1','Content-Type':'application/octet-stream'},body:f});let j=await r.json();$('file').value='';if(!r.ok)throw Error(j.error);note('Saved '+j.file+' in VoidVault.','ok')});
$('signer').onclick=()=>task(async()=>{await api('signer',{});note('Open BariStore from a-Shell and choose Add IPA from Files.','ok')});
$('quit').onclick=async()=>{if(!confirm('Stop this local vault session?'))return;try{await api('stop',{});note('Vault stopped. Return to a-Shell to reopen.','ok')}catch(e){note('Vault closed.','ok')}};
refresh().then(()=>{if(!state.connected)$('setup').classList.remove('hidden')}).catch(e=>note(e.message,'err'));
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def authorized(self):
        return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}" and self.path.startswith("/"+self.server.key+"/")
    def reply(self, status, data, content_type="application/json"):
        raw=data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(raw)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)
    def route(self):
        return self.path[len(self.server.key)+2:]
    def do_GET(self):
        if not self.authorized(): return self.reply(403,{"error":"Unavailable"})
        if self.route()=="": return self.reply(200,PAGE.encode(),"text/html; charset=utf-8")
        if self.route()=="api/state" and self.headers.get("X-Vault-Request")=="1":
            with self.server.vault.lock: return self.reply(200,self.server.vault.all())
        self.reply(404,{"error":"Not found"})
    def do_POST(self):
        if not self.authorized() or self.headers.get("X-Vault-Request")!="1":
            return self.reply(403,{"error":"Unavailable"})
        if self.headers.get("Origin") not in (None,f"http://127.0.0.1:{self.server.server_port}"):
            return self.reply(403,{"error":"Unavailable"})
        v=self.server.vault
        try:
            count=int(self.headers.get("Content-Length","0"))
            if count<0: raise VaultError("Invalid request length.")
            with v.lock:
                route=self.route()
                if route=="api/import":
                    data=v.import_ipa(self.rfile,count)
                else:
                    if count>8192: raise VaultError("Request too large.")
                    body=json.loads(self.rfile.read(count) or b"{}")
                    if route=="api/connect": v.set_token(body.get("token"));data={"ok":True}
                    elif route=="api/disconnect": v.token="";v.latest={};v.errors={};data={"ok":True}
                    elif route=="api/sync": v.sync();data={"ok":True}
                    elif route=="api/download": data=v.fetch(body.get("id"))
                    elif route=="api/signer":
                        # Open the already-installed local signer only; no secrets or unsigned code passed.
                        # The user chooses their IPA using BariStore's own import and approval UI.
                        if os.environ.get("TERM_PROGRAM")=="a-Shell":
                            app="ashellmini" if os.environ.get("APPNAME")=="a-Shell-mini" else "ashell"
                            subprocess.Popen(["openurl",app+"://baristore"])
                        data={"ok":True}
                    elif route=="api/stop":
                        v.token="";data={"ok":True}
                        threading.Thread(target=self.server.shutdown,daemon=True).start()
                    else: return self.reply(404,{"error":"Not found"})
            self.reply(200,data)
        except VaultError as e:
            self.reply(400,{"error":str(e)})
        except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile):
            self.reply(400,{"error":"Cannot complete this operation. Check the file, network and available storage."})


def main():
    parser=argparse.ArgumentParser(description="V0ID Vault local private app library")
    parser.add_argument("--data",type=Path,default=None,help="Local metadata folder")
    parser.add_argument("--files",type=Path,default=None,help="Downloaded packages folder")
    parser.add_argument("--no-open",action="store_true",help="Start without opening webview")
    args=parser.parse_args()
    home=Path.home(); local_ios=os.environ.get("TERM_PROGRAM")=="a-Shell"
    root=args.data or (home/"Library"/"Application Support"/"V0IDVault" if local_ios else home/".voidvault")
    files=args.files or (home/"Documents"/"VoidVault" if local_ios else home/"Downloads"/"VoidVault")
    vault=Vault(root,files)
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    server.key=secrets.token_urlsafe(24);server.vault=vault
    url=f"http://127.0.0.1:{server.server_port}/{server.key}/"
    print("V0ID Vault — local session\n"+url,flush=True)
    # Serve before opening internalbrowser, which is an a-Shell command.
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    if not args.no_open:
        if local_ios:
            try: subprocess.run(["internalbrowser",url],timeout=12,check=False)
            except (OSError,subprocess.SubprocessError): pass
        else:
            import webbrowser
            webbrowser.open(url)
    try:
        while thread.is_alive(): thread.join(.5)
    except KeyboardInterrupt: server.shutdown()
    finally: vault.token="";server.server_close()


if __name__=="__main__":
    main()

