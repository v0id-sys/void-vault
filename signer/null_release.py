"""Refresh the local NULL IPA independently of the signer or its GitHub catalog."""
import os
import threading
from pathlib import Path
from . import release_index, github_catalog as github, icons, state, null_bundle, auto_update
from .app import TaskError
from .sign import bundle

ASSET, BUNDLE = null_bundle.ASSET, null_bundle.BUNDLE
SEED = Path(__file__).resolve().parent / "featured"
_lock = threading.Lock()
_running = False
_notice = ""

def newest(releases):
    try: return null_bundle.newest(releases)
    except null_bundle.Invalid as e: raise TaskError(str(e)) from None

def root():
    return Path(state.home())/"null-tor"

def current():
    return null_bundle.current([root(),SEED])

def status():
    with _lock:
        return {"updating":_running,"notice":_notice}

def refresh(app=None):
    gh=github.GitHub("")
    releases=release_index.listing(gh,null_bundle.REPO,app)
    return null_bundle.refresh(gh,github.inspect_ipa,root(),SEED,app,releases=releases)

def start():
    """Return immediately so large IPAs never block Vault's UI or signing task."""
    global _running, _notice
    if auto_update.paused(state.home()): return
    def work():
        global _running, _notice
        note=""
        try:
            refresh()
        except null_bundle.Invalid as e:
            note=str(e)
        except Exception as e:
            note=release_index.failure("NULL",e)
        finally:
            with _lock:
                _running, _notice = False, note
    with _lock:
        if _running: return
        _running, _notice=True,""
    try: threading.Thread(target=work,name="NULL update",daemon=True).start()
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
        rec,source=refresh(app)
        app.step("Verifying NULL Tor")
        with source.open("rb") as inp, partial.open("xb") as out:
            size,digest=github.copy_limited(inp,out)
        if (size,digest)!=(rec["bytes"],rec["sha256"]):
            raise TaskError("NULL changed while preparing review. Try again.")
        info=bundle.peek(str(partial))
        if info.id!=BUNDLE: raise TaskError("Unexpected NULL bundle identity.")
        app.check_cancel()
        path=str(target)
        data={"path":path,"url":"","name":info.name,"bundle_id":info.id,
              "version":info.version,"size":size,"icon_url":icons.ipa_icon_url(path),
              "info":{"extensions":info.extensions,"removable":info.removable}}
        os.replace(partial,target)
        with app.lock:
            data["id"]=(app.i.get("added") or {}).get("id",0)+1
            app.i["added"]=data
        return "NULL "+info.version
    except TaskError: raise
    except null_bundle.Invalid as e: raise TaskError(str(e)) from None
    except Exception as e:
        raise TaskError(release_index.failure("NULL",e)) from None
    finally:
        partial.unlink(missing_ok=True)
