#!/usr/bin/env python3
"""Assemble a pinned, self-contained private release, keeping upstream MIT notices."""
import argparse, compileall, json, pathlib, plistlib, re, shutil, struct, uuid, zlib, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
PIN="2d7c10062bd03201439ece5b0ff2d84882d84435"

def replace(path, old, new, count=1):
    s=path.read_text()
    actual=s.count(old)
    if actual!=count: raise RuntimeError(f"{path.name}: expected {count} matches; got {actual}: {old[:80]}")
    path.write_text(s.replace(old,new))

def icon():
    """Original mint V mark raster, no dependencies or external artwork."""
    w=512;raw=bytearray()
    for y in range(w):
        raw.append(0)
        for x in range(w):
            dx=x-256;dy=y-256
            # Two descending arms of a V, inside a geometric app mark.
            lit=115<y<370 and (abs(dx-(y-370)*.48)<32 or abs(dx+(y-370)*.48)<32)
            rgb=(132,239,185) if lit else (13+int((x+y)/128),24+int(y/80),30+int(x/90))
            raw.extend(rgb)
    def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,w,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b"")

def build(upstream, out):
    src=upstream/"baristore"
    pack=out/"V0ID.ONLINE"
    if pack.exists(): shutil.rmtree(pack)
    engine=pack/"app"/"baristore"
    shutil.copytree(src,engine,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    shutil.copyfile(upstream/"LICENSE",pack/"UPSTREAM-LICENSE.txt")
    p=engine/"__init__.py"
    replace(p,'REPOSITORY = "barismd/BariStore"','REPOSITORY = "v0id-sys/void-vault"')
    p=engine/"state.py"
    replace(p,'".baristore"','".void-online"')
    replace(p,'os.path.dirname(home()), "BariStore"','os.path.dirname(home()), "V0ID.ONLINE"')
    replace(p,'"fallback_auto": True','"fallback_auto": False')
    p=engine/"store.py"
    s=p.read_text()
    s,n=re.subn(r"DEFAULT_SOURCES = \[.*?\n\]", "DEFAULT_SOURCES = []",s,flags=re.S)
    if n!=1:raise RuntimeError("Default source list changed")
    p.write_text(s)
    # Never contact the upstream update/anisette-feed endpoint.
    p=engine/"update.py"
    p.write_text('"""Updates are delivered only through private V0ID.ONLINE releases."""\ndef newer_available(): return None\ndef download_and_replace(step): raise RuntimeError("Install a new private V0ID.ONLINE release.")\n')
    p=engine/"apple"/"anisette.py"
    replace(p,'    global _last_attempt\n','    return  # no upstream server-list request\n    global _last_attempt\n')
    p=engine/"app.py"
    replace(p,'            flow.adopt_lab_pairing()','            pass  # never adopt credentials or pairings from another application')
    replace(p,'home.Target("BariStore", ["baristore"], "baristore", "")','home.Target("V0ID.ONLINE", ["voidonline"], "voidonline", "")')
    replace(p,'["baristore", "open", "lcjit",','["voidonline", "open", "lcjit",')
    replace(p,'["baristore", "open", "jit",','["voidonline", "open", "jit",')
    p=engine/"home.py"
    replace(p,'PREFIX = "io.github.barismd.baristore.home"','PREFIX = "online.v0id.private.home"')
    replace(p,'target.words == ["baristore"]','target.words == ["voidonline"]')
    # Keep upstream package name internal (imports), but do not use its installed command, values or state.
    p=engine/"web.py"
    replace(p,'        if route == "/":','        if route == "/loopback.yaml":\n            return self._send(200, pkgutil.get_data(__package__, "void-loopback.yaml"), "text/yaml")\n        if route == "/":')
    replace(p,'loopback_profile=LOOPBACK_PROFILE,','loopback_profile=self.server.web.url()+"loopback.yaml",')
    replace(p,'        if route == "/api/switch":','        if route == "/api/void-library":\n            if self.headers.get("X-V0ID-Request") != "1":\n                return self._send(403)\n            body = self._body(1 << 20)\n            if body is None: return\n            try: request = json.loads(body)\n            except ValueError: return self._send(400)\n            from . import private_library\n            return self._json(private_library.request(self, request))\n        if route == "/api/switch":\n            return self._send(403)\n        if route == "/api/switch-disabled":')
    replace(p,'{"url": LOOPBACK_PROFILE, "name": "BariStore"}','{"url": web.url()+"loopback.yaml", "name": "V0ID.ONLINE"}')
    replace(p,'    if name not in QUIET and name != "modules":','    if name in ("source_add", "sources_import", "source_off", "report", "report_preview", "update", "link_add", "switch_files"):\n        return {"ok": False, "message": "Disabled in the private V0ID.ONLINE build."}\n    if name == "modules" and r.get("op") != "model":\n        return {"ok": False, "message": "Remote modules are disabled."}\n    if name == "link" and (not isinstance(r.get("link"), dict) or r["link"].get("kind") not in ("jit", "lcjit")):\n        return {"ok": False, "message": "Only local JIT links are enabled."}\n    if name == "enterprise" and r.get("authorized") is not True:\n        return {"ok": False, "message": "Confirm you own or are authorized to use this certificate."}\n    if name not in QUIET and name != "modules":')
    p=engine/"page"/"setup.js"
    replace(p,'id="entpass" type="text"','id="entpass" type="password"')
    replace(p,'<div class="btns"><button class="btn" onclick="useEnterprise()">','<div class="card" style="padding:12px"><label><input type="checkbox" id="voidCertAuth"> I own this certificate or have explicit permission to use it on this device.</label></div><div class="btns"><button class="btn" onclick="useEnterprise()">')
    replace(p,'profile: p.profile });','profile: p.profile, authorized: document.getElementById("voidCertAuth")?.checked === true });')
    # New dashboard replaces the upstream featured view; remaining device setup uses a custom palette.
    p=engine/"page"/"store.js";p.write_text(p.read_text()+"\n"+(ROOT/"signer/private_library.js").read_text())
    p=engine/"page"/"base.css";p.write_text(p.read_text()+"\n"+(ROOT/"signer/private_library.css").read_text())
    # Brand visible copy; preserve legal notices, protocol constants and internal module names in Python.
    if (engine/"page"/"nav.js").is_file():
        replace(engine/"page"/"nav.js", 'featured: t("Featured")', 'featured: "Library"')
    for p in (engine/"page").iterdir():
        if p.suffix in (".js",".html"):
            s=p.read_text().replace("BariStore","V0ID.ONLINE")
            s=re.sub(r"(?<![A-Za-z0-9_.-])baristore(?= (?:openjit|refresh|open|update)|</b>|\x60|[\x22\x27])","voidonline",s)
            p.write_text(s)
    replace(engine/"home.py", '"PayloadOrganization": "BariStore"', '"PayloadOrganization": "V0ID.ONLINE"')
    # Reuse only the existing catalogue/validation backend; not its obsolete UI / external handoff.
    source=(ROOT/"vault.py").read_text().split("# All resources are bundled.",1)[0]
    source=re.sub(r"DEFAULT_CATALOG = \{.*?\n\}", "DEFAULT_CATALOG = "+repr(json.loads((ROOT/"catalog.json").read_text())),source,flags=re.S)
    (engine/"github_catalog.py").write_text(source)
    shutil.copyfile(ROOT/"signer/private_library.py",engine/"private_library.py")
    shutil.copyfile(ROOT/"signer/loopback.yaml",engine/"void-loopback.yaml")
    for name in ("install.py","voidonline"):
        shutil.copyfile(ROOT/"signer"/name,pack/name)
    shutil.copyfile(ROOT/"signer/loopback.yaml",pack/"V0ID-Loopback.yaml")
    for name in ("logo.png","icon.png"):(engine/name).write_bytes(icon())
    (pack/"V0ID-Icon.png").write_bytes(icon())
    clip={"PayloadType":"com.apple.webClip.managed","PayloadVersion":1,"PayloadIdentifier":"online.v0id.private.home.clip","PayloadUUID":str(uuid.uuid5(uuid.NAMESPACE_URL,"online.v0id.private.home.clip")),"PayloadDisplayName":"V0ID.ONLINE","Label":"V0ID.ONLINE","URL":"ashellmini://voidonline","IsRemovable":True,"FullScreen":True,"Precomposed":True,"Icon":icon()}
    profile={"PayloadType":"Configuration","PayloadVersion":1,"PayloadIdentifier":"online.v0id.private.home","PayloadUUID":str(uuid.uuid5(uuid.NAMESPACE_URL,"online.v0id.private.home")),"PayloadDisplayName":"V0ID.ONLINE Home Screen","PayloadOrganization":"V0ID.ONLINE","PayloadContent":[clip]}
    (pack/"V0ID-Home.mobileconfig").write_bytes(plistlib.dumps(profile))
    shutil.copyfile(ROOT/"signer/INSTALL.md",pack/"INSTALL.md")
    (pack/"PROVENANCE.txt").write_text("V0ID.ONLINE: private build\nMIT signing engine: https://github.com/barismd/BariStore\nPinned commit: "+PIN+"\nSee UPSTREAM-LICENSE.txt. Local catalog and dashboard added for v0id-sys.\n")
    if not compileall.compile_dir(pack,quiet=1):raise RuntimeError("Python compile check failed")
    for d in sorted(pack.rglob("__pycache__"),reverse=True):shutil.rmtree(d)
    with zipfile.ZipFile(out/"V0ID.ONLINE.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(pack.rglob("*")):
            if p.is_file():z.write(p,p.relative_to(out))
    with zipfile.ZipFile(out/"V0ID.ONLINE.zip") as z:
        if z.testzip():raise RuntimeError("ZIP integrity check failed")
    return pack

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("upstream",type=pathlib.Path);parser.add_argument("out",type=pathlib.Path)
    a=parser.parse_args();a.out.mkdir(exist_ok=True,parents=True);build(a.upstream,a.out)
