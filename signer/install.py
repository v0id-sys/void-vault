#!/usr/bin/env python3
"""Install the bundled signer without fetching or running remote code."""
import os
import shutil
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
DOCS = Path.home() / "Documents"
HOME = DOCS / ".void-online"

def remove_tree(p):
    if not p.exists(): return
    for root, dirs, files in os.walk(p, topdown=False):
        for name in files: (Path(root)/name).unlink()
        for name in dirs: (Path(root)/name).rmdir()
    p.rmdir()

def copy_tree(src, dst):
    for root, dirs, files in os.walk(src):
        folder = dst / Path(root).relative_to(src)
        folder.mkdir(exist_ok=True,parents=True)
        for name in files:
            source = Path(root)/name
            if source.is_symlink(): raise RuntimeError("Unexpected symbolic link.")
            with source.open("rb") as i, (folder/name).open("wb") as o:
                shutil.copyfileobj(i,o)

def main():
    if not (SOURCE/"app"/"baristore"/"private_library.py").is_file():
        raise RuntimeError("Extract the entire V0ID.ONLINE ZIP before installing.")
    if not DOCS.is_dir(): raise RuntimeError("Run this in a-Shell mini or a-Shell.")
    HOME.mkdir(exist_ok=True, mode=0o700)
    new, current, old = HOME/"app.new", HOME/"app", HOME/"app.old"
    if old.exists() and not current.exists(): old.rename(current)
    remove_tree(new)
    remove_tree(old)
    copy_tree(SOURCE/"app",new)
    if current.exists(): current.rename(old)
    try: new.rename(current)
    except BaseException:
        if old.exists(): old.rename(current)
        raise
    remove_tree(old)
    bin_dir=DOCS/"bin";bin_dir.mkdir(exist_ok=True)
    command=bin_dir/"voidonline"
    pending=bin_dir/"voidonline.new"
    pending.write_bytes((SOURCE/"voidonline").read_bytes())
    pending.chmod(0o755);pending.replace(command)
    import runpy
    short=runpy.run_path(str(current/"baristore"/"shortcut.py"))["ensure_shortcut"](HOME)
    exports=DOCS/"V0ID.ONLINE";exports.mkdir(exist_ok=True)
    for name in ("V0ID-Loopback.yaml","V0ID-Icon.png","V0ID-Home.mobileconfig"):
        source=SOURCE/name
        if source.resolve()!=(exports/name).resolve(): (exports/name).write_bytes(source.read_bytes())
    build=(current/"build-number").read_text().strip()
    print("V0ID.ONLINE build "+build+" installed. Type "+("v0" if short else "voidonline"))

if __name__=="__main__": main()
