"""Refresh v0id Play and stage the verified IPA in the existing signing engine."""
import os
import threading
from pathlib import Path
from . import github_catalog as github, icons, state, play_bundle, auto_update
from .app import TaskError
from .sign import bundle

BUNDLE = play_bundle.BUNDLE
_lock = threading.Lock()
_running = False
_notice = ""

def newest(releases):
    try: return play_bundle.newest(releases)
    except play_bundle.Invalid as e: raise TaskError(str(e)) from None

def root():
    return Path(state.home())/"play-preview"

def current():
    return play_bundle.current(root())

def status():
    with _lock:
        return {"updating":_running,"notice":_notice}

def refresh(app=None):
    return play_bundle.refresh(github.GitHub(""),github.inspect_ipa,root(),app)

def start():
    """Return immediately so large IPAs never block Vault's UI or signing task."""
    global _running, _notice
    if auto_update.paused(state.home()): return
    def work():
        global _running, _notice
        note=""
        try:
            refresh()
        except play_bundle.Invalid as e:
            note=str(e)
        except Exception:
            note="Could not check v0id Play. Automatic checks will retry."
        finally:
            with _lock:
                _running, _notice = False, note
    with _lock:
        if _running: return
        _running, _notice=True,""
    try: threading.Thread(target=work,name="v0id Play update",daemon=True).start()
    except RuntimeError:
        with _lock: _running=False

def fetch(app):
    """Recheck on Install and hand exactly the verified file to the signing review."""
    app.online()
    directory=Path(state.path("ipas"))
    directory.mkdir(parents=True,exist_ok=True)
    target=directory/("added-"+os.urandom(12).hex()+".ipa")
    partial=target.with_suffix(".partial")
    try:
        with play_bundle.guard:
            rec,source=refresh(app)
            app.step("Verifying v0id Play")
            with source.open("rb") as inp, partial.open("xb") as out:
                size,digest=github.copy_limited(inp,out)
        if (size,digest)!=(rec["bytes"],rec["sha256"]):
            raise TaskError("v0id Play changed while preparing review. Try again.")
        info=bundle.peek(str(partial))
        if info.id!=BUNDLE: raise TaskError("Unexpected v0id Play bundle identity.")
        app.check_cancel()
        path=str(target)
        data={"path":path,"url":"","name":info.name,"bundle_id":info.id,
              "version":info.version,"size":size,"icon_url":icons.ipa_icon_url(path),
              "info":{"extensions":info.extensions,"removable":info.removable}}
        os.replace(partial,target)
        with app.lock:
            data["id"]=(app.i.get("added") or {}).get("id",0)+1
            app.i["added"]=data
        return "v0id Play "+info.version
    except TaskError: raise
    except play_bundle.Invalid as e: raise TaskError(str(e)) from None
    except Exception:
        raise TaskError("Could not verify the latest v0id Play release. Check mobile data and retry.") from None
    finally:
        partial.unlink(missing_ok=True)
