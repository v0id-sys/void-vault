#!/usr/bin/env python3
"""Assemble a pinned, self-contained private release, keeping upstream MIT notices."""
import argparse, compileall, hashlib, json, os, pathlib, plistlib, re, shutil, struct, uuid, zlib, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
PIN="2d7c10062bd03201439ece5b0ff2d84882d84435"

def replace(path, old, new, count=1):
    s=path.read_text()
    actual=s.count(old)
    if actual!=count: raise RuntimeError(f"{path.name}: expected {count} matches; got {actual}: {old[:80]}")
    path.write_text(s.replace(old,new))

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
    p.write_text('"""Updates are delivered only through V0ID.ONLINE releases."""\ndef newer_available(): return None\ndef download_and_replace(step): raise RuntimeError("Install a new V0ID.ONLINE release.")\n')
    p=engine/"apple"/"anisette.py"
    replace(p,'    global _last_attempt\n','    return  # no upstream server-list request\n    global _last_attempt\n')
    p=engine/"app.py"
    replace(p,'            flow.adopt_lab_pairing()','            pass  # never adopt credentials or pairings from another application')
    replace(p,'home.Target("BariStore", ["baristore"], "baristore", "")','home.Target("V0ID.ONLINE", ["voidonline"], "voidonline", "")')
    replace(p,'["baristore", "open", "lcjit",','["voidonline", "open", "lcjit",')
    replace(p,'["baristore", "open", "jit",','["voidonline", "open", "jit",')
    if (engine/"pairing"/"flow.py").is_file():
        replace(engine/"pairing"/"flow.py", 'DISPLAY_NAME = "BariStore"', 'DISPLAY_NAME = "V0ID.ONLINE"')
    p=engine/"home.py"
    replace(p,'PREFIX = "io.github.barismd.baristore.home"','PREFIX = "online.v0id.private.home"')
    replace(p,'target.words == ["baristore"]','target.words == ["voidonline"]')
    # An existing install may stop on the setup screen before the library opens.
    replace(engine/"launcher.py", 'def run(argv):', 'def run(argv):\n    from . import state, shortcut\n    shortcut.ensure_shortcut(state.home())')
    # New profile labels only. Preserve the profile IDs, existing keys and Apple-issued data.
    replace(p, 'texts.say("BariStore on the Home Screen")', '"v0id"')
    replace(p, 'else texts.say("{0} with JIT", target.label)', 'else "v0id · " + texts.say("{0} with JIT", target.label)')
    portal=engine/"apple"/"portal.py"
    replace(portal, 'MACHINE_NAME = "BariStore"', 'MACHINE_NAME = "v0id"')
    replace(portal, 'der.utf8("BariStore")', 'der.utf8("v0id")', 2)
    replace(portal, '"BariStore App"', '"v0id App"')
    replace(portal, '"BariStore %s"', '"v0id %s"')
    for filename, count in (("app.py",2),("install.py",1),("modules.py",1)):
        path=engine/filename
        suffix='cert.machine_id' if filename=="install.py" else "password"
        replace(path, 'p12.pkcs12(cert.der, cert.key, '+suffix+', "BariStore")', 'p12.pkcs12(cert.der, cert.key, '+suffix+', "v0id")', count)
    replace(engine/"app.py","BariStore-Certificate.","v0id-Certificate.",2)
    # Keep the import option available to people with a pre-rename certificate.
    replace(engine/"install.py", 'c.name == portal_mod.MACHINE_NAME', 'c.name in (portal_mod.MACHINE_NAME, "BariStore")')
    replace(engine/"install.py", "BariStore's is another device's:", "A certificate may belong to your other device:")
    # Keep upstream package name internal (imports), but do not use its installed command, values or state.
    p=engine/"web.py"
    replace(p,'        if route == "/":','        if route == "/loopback.yaml":\n            return self._send(200, pkgutil.get_data(__package__, "void-loopback.yaml"), "text/yaml")\n        if route == "/":')
    replace(p,'loopback_profile=LOOPBACK_PROFILE,','loopback_profile=self.server.web.url()+"loopback.yaml",')
    replace(p,'        if route == "/api/switch":','        if route == "/api/void-library":\n            if self.headers.get("X-V0ID-Request") != "1":\n                return self._send(403)\n            body = self._body(1 << 20)\n            if body is None: return\n            try: request = json.loads(body)\n            except ValueError: return self._send(400)\n            from . import private_library\n            return self._json(private_library.request(self, request))\n        if route == "/api/switch":\n            return self._send(403)\n        if route == "/api/switch-disabled":')
    replace(p,'{"url": LOOPBACK_PROFILE, "name": "BariStore"}','{"url": web.url()+"loopback.yaml", "name": "V0ID.ONLINE"}')
    replace(p,'    if name not in QUIET and name != "modules":','    if name in ("source_add", "sources_import", "source_off", "report", "report_preview", "update", "link_add", "switch_files"):\n        return {"ok": False, "message": "Disabled in the private V0ID.ONLINE build."}\n    if name == "modules" and r.get("op") != "model":\n        return {"ok": False, "message": "Remote modules are disabled."}\n    if name == "link" and (not isinstance(r.get("link"), dict) or r["link"].get("kind") not in ("jit", "lcjit")):\n        return {"ok": False, "message": "Only local JIT links are enabled."}\n    if name == "enterprise" and r.get("authorized") is not True:\n        return {"ok": False, "message": "Confirm you own or are authorized to use this certificate."}\n    if name not in QUIET and name != "modules":')
    # Explicit same-device pairing import; do not save keys or mark paired until trust is verified.
    replace(p, '        if name == "check":', '        if name == "void_pair_import":\n            if r.get("authorized") is not True or app.busy():\n                return {"ok": False, "message": "Confirm ownership and finish the current task first."}\n            from . import cellular_pairing\n            try: record, hint = cellular_pairing.parse(r.get("source"), r.get("data"))\n            except ValueError as e: return {"ok": False, "message": str(e)}\n            return started("Verify existing pairing", lambda a: cellular_pairing.verify(a, record, hint), retry=False, renew=False)\n        if name == "check":\n            if app.busy(): return ok("Task in progress")')
    replace(p, '                app.check_route()\n            else:\n                app.device(wait=False)', '                from .pairing import netinfo\n                if netinfo.wifi_joined() is False:\n                    with app.lock: app.i["setup"]["vpn"] = False\n                    return {"ok": False, "message": "Not on Wi-Fi. Use cellular setup with existing trust."}\n                app.check_route()\n            else:\n                from .pairing import netinfo\n                if netinfo.wifi_joined() is False:\n                    return ok("Paired; cellular installation available.")\n                app.device(wait=False)')
    p=engine/"page"/"setup.js"
    replace(p, 'Join <b>Wi-Fi</b> and connect a <b>loopback VPN</b>. BariStore continues by itself.', 'For new pairing, join Wi-Fi. On mobile data, use an existing trusted pairing below.')
    replace(p, '<button class="textbtn" onclick="openSwitchIn()">${t("Switching from another version?")}</button>', '<button class="btn" onclick="push({kind:\'voidcellular\'})">Continue with cellular</button>')
    page=p.read_text()
    page=page.replace('>Continue with cellular</button>', '>Continue with cellular</button><button class="textbtn" onclick="push({kind:&quot;voidapps&quot;})">Open signer</button><button class="textbtn" onclick="push({kind:&quot;voidupdates&quot;})">Automatic updates</button>')
    page=page.replace('t("Wi-Fi and a loopback VPN")', 't("Connect your iPhone")')
    p.write_text(page+"\n"+(ROOT/"signer/cellular_pairing.js").read_text())
    replace(p,'id="entpass" type="text"','id="entpass" type="password"')
    replace(p,'<div class="btns"><button class="btn" onclick="useEnterprise()">','<div class="card" style="padding:12px"><label><input type="checkbox" id="voidCertAuth"> I own this certificate or have explicit permission to use it on this device.</label></div><div class="btns"><button class="btn" onclick="useEnterprise()">')
    replace(p,'profile: p.profile });','profile: p.profile, authorized: document.getElementById("voidCertAuth")?.checked === true });')
    # ARES must retain its built-in debugger; default to sharing the main profile
    # to conserve App IDs, with the signer's normal per-extension fallback.
    replace(engine/"app.py", '        """Everything before the device: App IDs, profiles, the signing."""',
            '        """Everything before the device: App IDs, profiles, the signing."""\n'
            '        if bundle.peek(ipa).id == "io.v0idsys.play":\n'
            '            opts.increased_memory = True\n'
            '            opts.remove_extensions = False\n'
            '            if job.enterprise is not None and job.enterprise.entitlements.get("get-task-allow") is not True:\n'
            '                raise TaskError("ARES requires a development profile that permits JIT debugging.")')
    replace(engine/"install.py", '    increased_memory = profiles[main.dir][2].get(INCREASED_MEMORY) is True',
            '    increased_memory = profiles[main.dir][2].get(INCREASED_MEMORY) is True\n'
            '    if main.id == "io.v0idsys.play":\n'
            '        if not increased_memory:\n'
            '            raise InstallError("Apple did not grant Memory+ for ARES. Choose another App ID or retry signing.")\n'
            '        if profiles[main.dir][2].get("get-task-allow") is not True:\n'
            '            raise InstallError("The ARES profile does not allow debugger attachment.")')
    replace(engine/"page"/"store.js", '  copyDefaults(p.ipa, p);',
            '  copyDefaults(p.ipa, p);\n'
            '  if (p.ipa.bundle_id === "io.v0idsys.play") {\n'
            '    p.opts.increased_memory = true; p.opts.remove_extensions = false;\n'
            '    if (p.ipa.info?.extensions) p.opts.main_profile = true;\n'
            '  }')
    # New dashboard replaces the upstream featured view; remaining device setup uses a custom palette.
    p=engine/"page"/"store.js";p.write_text(p.read_text()+"\n"+(ROOT/"signer/private_library.js").read_text())
    p=engine/"page"/"base.css";p.write_text(p.read_text()+"\n"+(ROOT/"signer/private_library.css").read_text())
    # Black initial frame before styles load.
    p=engine/"page"/"index.html"
    p.write_text(p.read_text().replace("#F2F2F7","#08090b").replace("#0C0C10","#08090b"))
    replace(engine/"web.py", '        if name == "ipa_fetch":', """        if name == "ipa_fetch" and r.get("source") == "null_latest":
            from . import null_release
            return started("Downloading NULL", null_release.fetch,
                           retry={"action": "ipa_fetch", "source": "null_latest"}, renew=False)
        if name == "ipa_fetch" and r.get("source") == "play_latest":
            from . import play_release
            return started("Downloading ARES", play_release.fetch,
                           retry={"action": "ipa_fetch", "source": "play_latest"}, renew=False)
        if name == "ipa_fetch":""")
    from privacy import apply as apply_privacy
    apply_privacy(engine, replace)
    # Brand visible copy; preserve legal notices, protocol constants and internal module names in Python.
    if (engine/"page"/"nav.js").is_file():
        replace(engine/"page"/"nav.js", 'featured: t("Featured")', 'featured: "Home"')
    for p in (engine/"page").iterdir():
        if p.suffix in (".js",".html"):
            s=p.read_text().replace("BariStore","V0ID.ONLINE")
            s=re.sub(r"(?<![A-Za-z0-9_.-])baristore(?= (?:openjit|refresh|open|update)|</b>|\x60|[\x22\x27])","voidonline",s)
            p.write_text(s)
    replace(engine/"home.py", '"PayloadOrganization": "BariStore"', '"PayloadOrganization": "v0id"')
    # Reuse only the existing catalogue/validation backend; not its obsolete UI / external handoff.
    source=(ROOT/"vault.py").read_text().split("# All resources are bundled.",1)[0]
    source=re.sub(r"DEFAULT_CATALOG = \{.*?\n\}", "DEFAULT_CATALOG = "+repr(json.loads((ROOT/"catalog.json").read_text())),source,flags=re.S)
    (engine/"github_catalog.py").write_text(source)
    shutil.copyfile(ROOT/"signer/private_library.py",engine/"private_library.py")
    for name in ("cellular_pairing.py","auto_update.py","discovery.py","shortcut.py","device_delete.py","null_release.py","null_bundle.py","play_release.py","play_bundle.py"):
        shutil.copyfile(ROOT/"signer"/name,engine/name)
    # Build with a real Tor release when available. Never include the former relay IPA.
    featured=engine/"featured";featured.mkdir()
    import sys
    sys.path.insert(0,str(ROOT))
    from signer import null_bundle
    from vault import inspect_ipa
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
    (pack/"PROVENANCE.txt").write_text("V0ID.ONLINE: public build\nMIT signing engine: https://github.com/barismd/BariStore\nPinned commit: "+PIN+"\nSee UPSTREAM-LICENSE.txt. Local catalog and dashboard added for v0id-sys.\n")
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
    parser=argparse.ArgumentParser();parser.add_argument("upstream",type=pathlib.Path);parser.add_argument("out",type=pathlib.Path)
    a=parser.parse_args();a.out.mkdir(exist_ok=True,parents=True);build(a.upstream,a.out)


