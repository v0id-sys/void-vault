"""Build an opt-in maintenance patch on top of the original, verified V0ID.ONLINE 28 ZIP."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib, sys

ROOT = "V0ID.ONLINE/"
BASE = ROOT+"app/baristore/"
CHECK = {26: "d9ee7e3a6024a92b12cd9502c24293d9a593728e1927b49e4ad1c7fc49b83108",
         28: "e1a4385943ce091b29e74537e73656dbff1d4d81fd352ca8802c88390f436de1"}

def verified(path, build):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=CHECK[build]:
        raise ValueError("Unexpected historical release")
    return ZipFile(path)

def make(v26, v28, dist):
    out = dist/"V0ID-28-patch-1.zip"
    with verified(v26,26) as old, verified(v28,28) as original, ZipFile(dist/"V0ID.ONLINE.zip") as new:
        changes={BASE+p:new.read(BASE+p) for p in (
            "auto_update.py","private_library.py","page/screens.css","page/store.js",
            "github_catalog.py","null_release.py","play_release.py","release_index.py",
            "featured/releases.json")}
        changes[ROOT+"app/track-28"]=b"1\n"
        # Restore the build 26 on-device service protocol and upload path exactly.
        changes[BASE+"device/services.py"]=old.read(BASE+"device/services.py")
        # Remaining signing sources must match build 26 except for our product name in text.
        for p in ("sign/codesign.py","sign/bundle.py","sign/p12.py","crypto.py","der.py",
                  "apple/portal.py","enterprise.py","install.py"):
            a,b=old.read(BASE+p),original.read(BASE+p)
            if a.replace(b"BariStore",b"V0ID.ONLINE")!=b.replace(b"BariStore",b"V0ID.ONLINE"):
                raise RuntimeError("Signing drift: "+p)
        changes[ROOT+"PATCH.txt"]=b"V0ID.ONLINE 28 patch 1. Build 26 signing flow, original 28 interface, new release checks and logos. Settings > Updates & builds can resume normal upgrades.\n"
        with ZipFile(out,"w",compression=ZIP_DEFLATED) as z:
            for name in original.namelist():
                if name not in changes:
                    z.writestr(name,original.read(name))
            for name, data in changes.items():
                z.writestr(name,data)
    with ZipFile(out) as z:
        assert z.testzip() is None
        assert z.read(ROOT+"app/build-number").strip()==b"28"
        for name in z.namelist():
            if name.endswith(".py"): compile(z.read(name),name,"exec")
    print("Verified build 28 patch with build 26 signing",hashlib.sha256(out.read_bytes()).hexdigest())

if __name__=="__main__":
    make(sys.argv[1],sys.argv[2],Path("dist"))
