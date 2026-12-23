#!/usr/bin/env python3
"""Assemble a pinned, self-contained private release, keeping upstream MIT notices."""
import argparse, compileall, hashlib, json, os, pathlib, plistlib, re, shutil, struct, uuid, zlib, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
def icon():
    """Original crimson V mark raster, no dependencies or external artwork."""
    w=512;raw=bytearray()
    for y in range(w):
        raw.append(0)
        for x in range(w):
            dx=x-256;dy=y-256
            # Two descending arms of a V, inside a geometric app mark.
            lit=115<y<370 and (abs(dx-(y-370)*.48)<32 or abs(dx+(y-370)*.48)<32)
            rgb=(245,46,64) if lit else (9+int((x+y)/160),10+int(y/128),13+int(x/128))
            raw.extend(rgb)
    def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,w,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b"")

def build(out):
    import base64
    src=ROOT/"engine"
    pack=out/"V0ID.ONLINE"
    if pack.exists(): shutil.rmtree(pack)
    # Existing V0ID.ONLINE updaters verify these specific paths before upgrading.
    engine=pack/"app"/"baristore"
    shutil.copytree(src,engine,ignore=shutil.ignore_patterns("__pycache__","*.pyc","LICENSE"))
    shutil.copyfile(src/"LICENSE",pack/"UPSTREAM-LICENSE.txt")
    for p in (engine/"certs").glob("*.cer.b64"):
        p.with_suffix("").write_bytes(base64.b64decode(p.read_text().strip(),validate=True))
        p.unlink()
    for filename,source in (("setup.js","cellular_pairing.js"),("store.js","private_library.js"),("screens.css","private_library.css")):
        p=engine/"page"/filename
        data=(ROOT/"signer"/source).read_text()
        if source.endswith(".css"):
            for title in ("null", "ares"):
                image=(ROOT/"signer"/"art"/(title+".svg")).read_bytes()
                assert image.startswith(b"<svg ") and b"<script" not in image and b"href=" not in image
                data=data.replace("@"+title+"-art@", "data:image/svg+xml;base64,"+base64.b64encode(image).decode())
        p.write_text(p.read_text()+"\n"+data)
    for p in engine.rglob("*"):
        if p.suffix in (".py",".html",".css",".js",".json"):
            data=p.read_text().lower()
            if any(x in data for x in ("barismd","buymeacoffee.com","github.com/sponsors","supporters.json","views.donate","open.donate")):
                raise RuntimeError("Unexpected upstream destination in "+str(p))
    # Reuse only the existing catalogue/validation backend; not its obsolete UI / external handoff.
    source=(ROOT/"vault.py").read_text().split("# All resources are bundled.",1)[0]
    source=re.sub(r"DEFAULT_CATALOG = \{.*?\n\}", "DEFAULT_CATALOG = "+repr(json.loads((ROOT/"catalog.json").read_text())),source,flags=re.S)
    (engine/"github_catalog.py").write_text(source)
    shutil.copyfile(ROOT/"signer/private_library.py",engine/"private_library.py")
    for name in ("cellular_pairing.py","auto_update.py","discovery.py","shortcut.py","device_delete.py","release_index.py","null_release.py","null_bundle.py","play_release.py","play_bundle.py"):
        shutil.copyfile(ROOT/"signer"/name,engine/name)
    # Build with a real Tor release when available. Never include the former relay IPA.
    featured=engine/"featured";featured.mkdir()
    import sys
    sys.path.insert(0,str(ROOT))
    from signer import null_bundle
    from vault import inspect_ipa
    index=ROOT/"bundled"/"releases.json"
    if index.is_file():
        shutil.copyfile(index,featured/"releases.json")
    seed=null_bundle.current([ROOT/"bundled"])
    if seed:
        meta,ipa=seed
        if null_bundle.checksum(ipa)!=meta["sha256"]: raise RuntimeError("NULL checksum mismatch")
        null_bundle.inspect(ipa,meta["tag"],inspect_ipa)
        shutil.copyfile(ipa,featured/null_bundle.ASSET)
        meta["file"]=null_bundle.ASSET
        (featured/"NULL.json").write_text(json.dumps(meta)+"\n")
    (pack/"app"/"build-number").write_text(os.environ.get("GITHUB_RUN_NUMBER","0")+"\n")
    shutil.copyfile(ROOT/"signer/loopback.yaml",engine/"void-loopback.yaml")
    for name in ("install.py","voidonline","bootstrap.py","BOOTSTRAP-COMMAND.txt"):
        shutil.copyfile(ROOT/"signer"/name,pack/name)
    shutil.copyfile(ROOT/"signer/loopback.yaml",pack/"V0ID-Loopback.yaml")
    for name in ("logo.png","icon.png"):(engine/name).write_bytes(icon())
    (pack/"V0ID-Icon.png").write_bytes(icon())
    clip={"PayloadType":"com.apple.webClip.managed","PayloadVersion":1,"PayloadIdentifier":"online.v0id.private.home.clip","PayloadUUID":str(uuid.uuid5(uuid.NAMESPACE_URL,"online.v0id.private.home.clip")),"PayloadDisplayName":"V0ID.ONLINE","Label":"V0ID.ONLINE","URL":"ashellmini://voidonline","IsRemovable":True,"FullScreen":True,"Precomposed":True,"Icon":icon()}
    profile={"PayloadType":"Configuration","PayloadVersion":1,"PayloadIdentifier":"online.v0id.private.home","PayloadUUID":str(uuid.uuid5(uuid.NAMESPACE_URL,"online.v0id.private.home")),"PayloadDisplayName":"v0id","PayloadOrganization":"v0id","PayloadContent":[clip]}
    (pack/"V0ID-Home.mobileconfig").write_bytes(plistlib.dumps(profile))
    shutil.copyfile(ROOT/"signer/INSTALL.md",pack/"INSTALL.md")
    (pack/"PROVENANCE.txt").write_text("V0ID.ONLINE standalone fork, based on the MIT-licensed signing engine in V0ID.ONLINE release 26. See UPSTREAM-LICENSE.txt.\n")
    if not compileall.compile_dir(pack,quiet=1):raise RuntimeError("Python compile check failed")
    for d in sorted(pack.rglob("__pycache__"),reverse=True):shutil.rmtree(d)
    with zipfile.ZipFile(out/"V0ID.ONLINE.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(pack.rglob("*")):
            if p.is_file():z.write(p,p.relative_to(out))
    with zipfile.ZipFile(out/"V0ID.ONLINE.zip") as z:
        if z.testzip():raise RuntimeError("ZIP integrity check failed")
    with zipfile.ZipFile(out/"v0id-update.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(pack.rglob("*")):
            if p.is_file():z.write(p, pathlib.Path("v0id update")/p.relative_to(pack))
    with zipfile.ZipFile(out/"v0id-update.zip") as z:
        if z.testzip():raise RuntimeError("Manual update ZIP integrity check failed")
    return pack

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("out",type=pathlib.Path)
    a=parser.parse_args();a.out.mkdir(exist_ok=True,parents=True);build(a.out)


