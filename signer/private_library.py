"""Owner-only GitHub catalogue adapter for the bundled local signing engine."""
import os
import json
import time
import threading
from pathlib import Path

from . import state
from . import github_catalog as github
from . import auto_update, discovery

_guard = threading.Lock()
_library = None

def library():
    global _library
    if _library is None:
        root = Path(state.home()) / "github"
        files = Path(state.exports()) / "Builds"
        _library = discovery.Library(root, files)
    return _library

def featured_record():
    from . import null_release
    saved=null_release.current()
    if not saved: raise github.VaultError("Waiting for the first NULL Tor release.")
    return saved

def null_source(a):
    name=str(a.get("package") or a.get("file") or a.get("name") or "").lower()
    return (a.get("id")=="null-ios" or a.get("bundle")=="personal.nullbrowser.app" or
            (a.get("repo")=="v0id-sys/null-browser" and a.get("platform")!="Windows") or
            (a.get("repo")=="v0id-sys/void-vault" and "null" in name and name.endswith(".ipa")))

def play_source(a):
    return (a.get("id") == "play-ios" or a.get("bundle") == "io.v0idsys.play" or
            a.get("repo") == "v0id-sys/v0id-play")

def status(v):
    from . import null_release, play_release
    data = v.all()
    data["apps"]=[a for a in data.get("apps",[]) if not (null_source(a) or play_source(a))]
    try:
        rec, _ = featured_record()
        featured = {k:rec[k] for k in ("id","name","description","version","build","minimumOS","bytes")}
        featured["available"] = True
    except Exception:
        featured = {"id":"null-ios","name":"NULL","available":False}
    featured.update(null_release.status())
    try:
        rec, _ = play_release.current()
        play = {k:rec[k] for k in ("id","name","description","version","build","minimumOS","bytes")}
        play["available"] = True
    except Exception:
        play = {"id":"play-ios","name":"ARES","available":False}
    play.update(play_release.status())
    paused = auto_update.paused(state.home())
    return {**data, "featured": featured, "play": play, "paused": paused,
            "autoUpdates": not paused and (isinstance(v, discovery.Library) or bool(v.token)),
            "track28": (Path(state.home())/"app"/"track-28").is_file(),
            "build": auto_update.installed_number(Path(state.home()))}

def request(handler, req):
    """No token logging or external handoffs; optional local token saving only."""
    if not isinstance(req, dict):
        return {"ok": False, "message": "Invalid request."}
    if not _guard.acquire(blocking=False):
        return {"ok": False, "message": "A GitHub operation is already running."}
    v = None
    clear_token = False
    try:
        v = library()
        if not v.token:
            saved = auto_update.read_token(state.home())
            if saved:
                v.set_token(saved)
                clear_token = True
        action = req.get("action")
        if action == "null_sync":
            from . import null_release, play_release
            null_release.start()
            play_release.start()
            return {"ok": True, **status(v)}
        if action == "state":
            return {"ok": True, **status(v)}
        if action == "leave_28":
            (Path(state.home())/"app"/"track-28").unlink(missing_ok=True)
        elif action == "set_pause":
            flag = state.path(auto_update.PAUSE_NAME)
            if req.get("paused") is True:
                state.write_private(flag, "1")
            elif req.get("paused") is False:
                try: os.remove(flag)
                except FileNotFoundError: pass
            else:
                return {"ok": False, "message": "Choose pause or resume."}
        elif action == "connect":
            clear_token = req.get("remember") is True
            v.set_token(req.get("token"))
            v.latest.clear()
            v.errors.clear()
            if hasattr(v, "clear_access"): v.clear_access()
            v.sync()
            if req.get("remember") is True:
                auto_update.fetch_releases(v.token)
                state.write_private(state.path(auto_update.TOKEN_NAME), v.token)
        elif action == "enable_updates":
            token=req.get("token")
            candidate=github.Vault(v.root, v.files)
            candidate.set_token(token)
            try:
                auto_update.fetch_releases(candidate.token)
            except Exception:
                raise github.VaultError("Cannot read your private GitHub releases. Check the token and repository permissions.")
            state.write_private(state.path(auto_update.TOKEN_NAME), candidate.token)
            clear_token = True
            v.set_token(candidate.token)
            v.latest.clear()
            v.errors.clear()
            v.catalog_error=""
        elif action == "remember":
            if not v.token: raise github.VaultError("Connect GitHub first.")
            try:
                auto_update.fetch_releases(v.token)
            except Exception:
                raise github.VaultError("Cannot read your private GitHub releases. Check token permissions.")
            state.write_private(state.path(auto_update.TOKEN_NAME), v.token)
            clear_token = True
        elif action == "disconnect":
            try: os.remove(state.path(auto_update.TOKEN_NAME))
            except FileNotFoundError: pass
            v.token = ""
            if hasattr(v, "clear_access"): v.clear_access()
            v.latest.clear()
            v.errors.clear()
            v.catalog_error = ""
        elif action == "sync":
            if not (req.get("automatic") is True and auto_update.paused(state.home())):
                v.sync()
        elif action == "featured_install":
            raise github.VaultError("Use Install NULL on Home to verify the current Tor build.")
        elif action == "download":
            aid = req.get("id")
            if not isinstance(aid, str) or not github.ID_RE.fullmatch(aid):
                raise github.VaultError("Invalid application.")
            if any(a.get("id")==aid and null_source(a) for a in v.all().get("apps",[])):
                raise github.VaultError("Use Install NULL on Home.")
            if any(a.get("id")==aid and play_source(a) for a in v.all().get("apps",[])):
                raise github.VaultError("Use Install ARES on Home.")
            member = req.get("member")
            if member is not None and (not isinstance(member, str) or len(member) > 240):
                raise github.VaultError("Invalid archive member.")
            try:
                rec = v.fetch(aid, member) if isinstance(v, discovery.Library) else v.fetch(aid)
            except discovery.ChooseMember as e:
                return {"ok": True, **status(v), "choices": e.names, "choiceId": aid}
            if not rec["file"].endswith(".ipa"):
                return {"ok": True, "message": "Saved Windows ZIP in V0ID.ONLINE / Builds.", **status(v)}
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
        return {"ok": True, **status(v)}
    except github.VaultError as e:
        return {"ok": False, "message": str(e)}
    except Exception:
        # Network exceptions can contain URLs: never show those or any credential.
        return {"ok": False, "message": "The private library operation failed. Try again."}
    finally:
        req.pop("token", None)
        if clear_token and v is not None:
            v.token = ""
        _guard.release()

def stage(handler, v, rec):
    if null_source(rec): raise github.VaultError("Use Install NULL on Home.")
    if play_source(rec): raise github.VaultError("Use Install ARES on Home.")
    name = rec["file"]
    if not isinstance(name, str) or Path(name).name != name or not name.endswith(".ipa"):
        raise github.VaultError("Invalid local package name.")
    source = v.files / name
    return stage_source(handler, v, rec, source)

def stage_source(handler, v, rec, source):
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
        return {"ok": True, "ipa": result, **status(v)}
    except BaseException:
        if target.exists():
            target.unlink()
        raise

