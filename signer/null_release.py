"""Fetch the newest published NULL iOS release as a normal signer task."""
import hashlib
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request

from . import github_catalog as github, icons, state
from .app import TaskError
from .sign import bundle

REPO = "v0id-sys/null-browser"
ASSET = "NULL-unsigned.ipa"
BUNDLE = "personal.nullbrowser.app"
TAG = re.compile(r"null-ios-build-([0-9]{1,12})-([0-9]{1,8})")
MAX_BYTES = 512 * 1024 * 1024


def newest(releases):
    # Completion timestamps can be out of order when two commits build together.
    if not isinstance(releases, list):
        raise TaskError("GitHub returned an invalid release list.")
    candidates = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
            continue
        tag = release.get("tag_name", "")
        match = TAG.fullmatch(tag) if isinstance(tag, str) else None
        if match:
            candidates.append((tuple(map(int, match.groups())), tag, release))
    if not candidates:
        raise TaskError("No published NULL iOS build was found on GitHub.")
    _, tag, release = max(candidates, key=lambda row: row[0])
    assets = [a for a in release.get("assets", []) if isinstance(a, dict)
              and a.get("name") == ASSET and a.get("state") == "uploaded"]
    if len(assets) != 1:
        raise TaskError("The newest NULL release is missing its unsigned IPA. Try again after publishing.")
    size, digest = assets[0].get("size"), assets[0].get("digest")
    if type(size) is not int or not 0 < size <= MAX_BYTES or not re.fullmatch(r"sha256:[0-9a-f]{64}", str(digest)):
        raise TaskError("GitHub has not supplied a valid NULL size and checksum. Try again later.")
    return tag, size, digest[7:]


def fetch(app):
    """Run through App.spawn. Never hold the library lock or an HTTP handler open."""
    # Only prompt to undo Airplane Mode if the preceding task requested it.
    # Interface names alone cannot establish whether HTTPS is reachable.
    app.online()
    app.step("Checking published NULL builds")
    gh = github.GitHub("")
    try:
        releases = gh.json("/repos/" + REPO + "/releases?per_page=100")
    except (github.VaultError, OSError, ValueError):
        raise TaskError("Could not check GitHub releases. Check mobile data or wait for GitHub’s request limit to reset.") from None
    tag, size, digest = newest(releases)
    app.step("Downloading " + tag)
    url = f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}"
    directory = Path(state.path("ipas"))
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / ("added-" + os.urandom(12).hex() + ".ipa")
    partial = target.with_suffix(".partial")
    show = app.downloading()
    done = 0
    hashed = hashlib.sha256()
    deadline = time.monotonic() + 600
    try:
        request = Request(url, headers={"User-Agent":"V0ID-ONLINE"})
        with gh.opener.open(request, timeout=30) as src, partial.open("xb") as out:
            while True:
                app.check_cancel()
                if time.monotonic() > deadline:
                    raise TaskError("NULL download timed out. Check mobile data and try again.")
                piece = src.read(128 * 1024)
                if not piece:
                    break
                done += len(piece)
                if done > size:
                    raise TaskError("GitHub sent more data than expected.")
                hashed.update(piece)
                out.write(piece)
                show(done, size)
        app.step("Verifying NULL")
        if done != size or hashed.hexdigest() != digest:
            raise TaskError("NULL download incomplete or checksum mismatch. Nothing was installed.")
        github.inspect_ipa(partial, BUNDLE)
        info = bundle.peek(str(partial))
        if info.id != BUNDLE:
            raise TaskError("Unexpected NULL bundle identity.")
        app.check_cancel()
        path = str(target)
        data = {"path": path, "url": "", "name": info.name, "bundle_id": info.id,
                "version": info.version, "size": done, "icon_url": icons.ipa_icon_url(path),
                "info": {"extensions": info.extensions, "removable": info.removable}}
        os.replace(partial, target)
        with app.lock:
            data["id"] = (app.i.get("added") or {}).get("id", 0) + 1
            app.i["added"] = data
        return "NULL " + info.version
    except TaskError:
        raise
    except HTTPError as exc:
        raise TaskError(f"GitHub returned HTTP {exc.code} downloading NULL. Please retry.") from None
    except Exception:
        raise TaskError("Could not download or verify NULL. Check your connection and free space.") from None
    finally:
        partial.unlink(missing_ok=True)
