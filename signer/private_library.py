"""Owner-only GitHub catalogue adapter for the bundled local signing engine."""
import os
import time
import threading
from pathlib import Path

from . import state
from . import github_catalog as github

_guard = threading.Lock()
_library = None

def library():
    global _library
    if _library is None:
        root = Path(state.home()) / "github"
        files = Path(state.exports()) / "Builds"
        _library = github.Vault(root, files)
    return _library

def request(handler, req):
    """No token logging, persistence, URLs or external handoffs."""
    if not isinstance(req, dict):
        return {"ok": False, "message": "Invalid request."}
    if not _guard.acquire(blocking=False):
        return {"ok": False, "message": "A GitHub operation is already running."}
    try:
        v = library()
        action = req.get("action")
        if action == "state":
            return {"ok": True, **v.all()}
        if action == "connect":
            v.set_token(req.get("token"))
            v.latest.clear()
            v.errors.clear()
            v.sync()
        elif action == "disconnect":
            v.token = ""
            v.latest.clear()
            v.errors.clear()
            v.catalog_error = ""
        elif action == "sync":
            v.sync()
        elif action == "download":
            aid = req.get("id")
            if not isinstance(aid, str) or not github.ID_RE.fullmatch(aid):
                raise github.VaultError("Invalid application.")
            rec = v.fetch(aid)
            if not rec["file"].endswith(".ipa"):
                return {"ok": True, "message": "Saved Windows ZIP in V0ID.ONLINE / Builds.", **v.all()}
            # Reuse the signing engine's reviewed IPA install flow; never sign automatically.
            return stage(handler, v, rec)
        elif action == "stage":
            aid = req.get("id")
            if not isinstance(aid, str) or not github.ID_RE.fullmatch(aid):
                raise github.VaultError("Invalid application.")
            rec = v.records.get(aid)
            if not rec or not rec["file"].endswith(".ipa"):
                raise github.VaultError("Download an iOS package first.")
            return stage(handler, v, rec)
        else:
            raise github.VaultError("Unknown operation.")
        return {"ok": True, **v.all()}
    except github.VaultError as e:
        return {"ok": False, "message": str(e)}
    except Exception:
        # Network exceptions can contain URLs: never show those or any credential.
        return {"ok": False, "message": "The private library operation failed. Try again."}
    finally:
        _guard.release()

def stage(handler, v, rec):
    name = rec["file"]
    if not isinstance(name, str) or Path(name).name != name or not name.endswith(".ipa"):
        raise github.VaultError("Invalid local package name.")
    source = v.files / name
    if source.is_symlink() or not source.is_file():
        raise github.VaultError("Package is missing. Download it again.")
    ipas = Path(state.path("ipas"))
    ipas.mkdir(exist_ok=True, parents=True)
    target = ipas / ("added-" + os.urandom(6).hex() + ".ipa")
    try:
        with source.open("rb") as inp, target.open("xb") as out:
            size, digest = github.copy_limited(inp, out)
        if digest != rec.get("sha256") or size != rec.get("bytes"):
            raise github.VaultError("Saved package checksum mismatch. Download it again.")
        result = handler._uploaded(str(target), size, time.monotonic())
        if not result.get("ok"):
            return result
        return {"ok": True, "ipa": result, **v.all()}
    except BaseException:
        if target.exists():
            target.unlink()
        raise
