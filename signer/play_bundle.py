"""Latest public ARES runtime IPA, separate from NULL's Tor channel."""
import hashlib
import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from urllib.request import Request

from .null_bundle import checksum

REPO = "v0id-sys/v0id-play"
BUNDLE = "io.v0idsys.play"
TAG = re.compile(r"ares-build-[0-9]+-[0-9]+")
ASSET = re.compile(r"Ares-([0-9]+\.[0-9]+\.[0-9]+)\.ipa")
DIGEST = re.compile(r"[0-9a-f]{64}")
MAX_BYTES = 2 * 1024**3 - 1
guard = threading.RLock()

class Invalid(ValueError): pass

def newest(releases):
    if not isinstance(releases, list):
        raise Invalid("Invalid ARES release list.")
    rows = [r for r in releases if isinstance(r, dict) and not r.get("draft")
            and TAG.fullmatch(str(r.get("tag_name"))) and type(r.get("id")) is int and r["id"] > 0]
    if not rows:
        raise Invalid("Waiting for the first public ARES IPA.")
    release = max(rows, key=lambda r:r["id"])
    assets = [a for a in release.get("assets", []) if isinstance(a, dict)
              and ASSET.fullmatch(str(a.get("name"))) and a.get("state") == "uploaded"]
    if len(assets) != 1:
        raise Invalid("Newest ARES release has no unique uploaded IPA yet.")
    a = assets[0]
    size, digest = a.get("size"), str(a.get("digest", ""))
    if type(size) is not int or not 0 < size <= MAX_BYTES or not digest.startswith("sha256:") or not DIGEST.fullmatch(digest[7:]):
        raise Invalid("Newest ARES IPA has no valid size or SHA-256.")
    return release["id"], release["tag_name"], a["name"], size, digest[7:]

def current(root):
    marker = root/"Ares.json"
    if not marker.is_file():
        return None
    try:
        r = json.loads(marker.read_text())
        if (type(r["releaseId"]) is not int or r["releaseId"] <= 0 or
                not TAG.fullmatch(r["tag"]) or not ASSET.fullmatch(r["asset"]) or
                r["bundle"] != BUNDLE or not DIGEST.fullmatch(r["sha256"]) or
                r["file"] != r["sha256"]+".ipa" or
                type(r["bytes"]) is not int or not 0 < r["bytes"] <= MAX_BYTES):
            raise ValueError()
        p = root/r["file"]
        if p.is_symlink() or not p.is_file() or p.stat().st_size != r["bytes"]:
            raise ValueError()
        return r,p
    except (KeyError, OSError, TypeError, ValueError):
        raise Invalid("ARES cache needs a verified refresh.") from None

def inspect(path, asset, inspector):
    info = inspector(path, BUNDLE)
    if info["bundle"] != BUNDLE or info["version"] != ASSET.fullmatch(asset)[1]:
        raise Invalid("ARES identity/version does not match its release.")
    # Current developer IPA is thin ARM64, never a macOS/simulator build.
    import zipfile, plistlib
    with zipfile.ZipFile(path) as archive:
        p = plistlib.loads(archive.read("Payload/Madeira.app/Info.plist"))
        if p.get("CFBundleSupportedPlatforms") != ["iPhoneOS"] or p.get("CFBundleExecutable") != "Madeira" or p.get("CFBundleDisplayName") != "ARES":
            raise Invalid("ARES is not an iPhone device build.")
        with archive.open("Payload/Madeira.app/Madeira") as f:
            if f.read(8) != bytes.fromhex("cffaedfe0c000001"):
                raise Invalid("ARES executable is not ARM64.")
        names = archive.namelist()
        if any(any(part.endswith(".app") for part in name.split("/")[2:]) for name in names):
            raise Invalid("ARES unexpectedly contains a nested app.")
        extensions = {"/".join(parts[:i+1]) for name in names
                      for parts in [name.split("/")] for i in range(2, len(parts))
                      if parts[i].endswith(".appex")}
        helper = "Payload/Madeira.app/PlugIns/MadeiraJITHelper.appex"
        version = tuple(map(int, info["version"].split(".")))
        if version >= (1, 1, 0):
            if extensions != {helper}:
                raise Invalid("ARES package must contain exactly its built-in JIT helper.")
            try:
                details = plistlib.loads(archive.read(helper + "/Info.plist"))
                identifier = details["CFBundleIdentifier"]
                executable = details["CFBundleExecutable"]
                if (not identifier.startswith(BUNDLE + ".") or "/" in executable or
                    not executable or executable in (".", "..")):
                    raise ValueError()
                with archive.open(helper + "/" + executable) as f:
                    if f.read(8) != bytes.fromhex("cffaedfe0c000001"):
                        raise ValueError()
            except (KeyError, ValueError, TypeError, OSError, AttributeError):
                raise Invalid("ARES JIT helper has an invalid identity or executable.") from None
        elif extensions:
            raise Invalid("Legacy ARES package unexpectedly contains extensions.")
        for resource in ("prefix-template.tar.gz", "arm64ec-windows/xtajit64.dll", "x86_64-vcruntime/vcruntime140.dll"):
            if "Payload/Madeira.app/"+resource not in archive.namelist():
                raise Invalid("ARES compatibility runtime is incomplete.")
    return info

def refresh(gh, inspector, root, app=None, *, releases=None):
    """Cache verified IPA locally; never sign or install in the background."""
    with guard:
        if app: app.step("Checking ARES")
        if releases is None:
            releases = gh.json("/repos/"+REPO+"/releases?per_page=100")
        release_id, tag, asset, size, digest = newest(releases)
        try: saved = current(root)
        except Invalid: saved = None
        if saved:
            rec, p = saved
            if rec["releaseId"] > release_id:
                raise Invalid("GitHub returned an older ARES release.")
            if rec["releaseId"] == release_id:
                if (rec["tag"],rec["asset"],rec["bytes"],rec["sha256"]) != (tag,asset,size,digest):
                    raise Invalid("Published ARES release changed. Update blocked.")
                if checksum(p) == digest:
                    inspect(p, asset, inspector)
                    return saved
        root.mkdir(parents=True, exist_ok=True)
        if app: app.step("Updating ARES")
        show = app.downloading() if app else None
        req = Request(f"https://github.com/{REPO}/releases/download/{tag}/{asset}", headers={"User-Agent":"V0ID-ONLINE"})
        fd, tmp = tempfile.mkstemp(prefix=".play-", suffix=".partial", dir=root)
        partial = Path(tmp)
        h, total, deadline = hashlib.sha256(), 0, time.monotonic()+1800
        try:
            with os.fdopen(fd,"wb") as out, gh.opener.open(req,timeout=30) as src:
                while True:
                    if app: app.check_cancel()
                    if time.monotonic() > deadline: raise Invalid("ARES download timed out.")
                    data = src.read(128*1024)
                    if not data: break
                    total += len(data)
                    if total > size: raise Invalid("ARES exceeds published size.")
                    out.write(data)
                    h.update(data)
                    if show: show(total,size)
            if total != size or h.hexdigest() != digest:
                raise Invalid("ARES download incomplete or checksum mismatch.")
            info = inspect(partial,asset,inspector)
            if app: app.check_cancel()
            target = root/(digest+".ipa")
            rec = dict(info,id="play-ios",name="ARES",releaseId=release_id,tag=tag,asset=asset,
                       bytes=size,sha256=digest,file=target.name,description="On-device Windows game compatibility runtime")
            os.replace(partial,target)
            partial.write_text(json.dumps(rec)+"\n")
            os.replace(partial,root/"Ares.json")
            for old in root.glob("*.ipa"):
                if old != target and DIGEST.fullmatch(old.stem):
                    try: old.unlink()
                    except OSError: pass
            return rec,target
        finally:
            partial.unlink(missing_ok=True)

