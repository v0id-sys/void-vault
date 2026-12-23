"""Recover from GitHub API outages using immutable release data shipped in this build."""
import errno
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from . import github_catalog as github

INDEX = Path(__file__).parent / "featured" / "releases.json"

def listing(gh, repo, app):
    gh.request_timeout=8
    try:
        return gh.json("/repos/"+repo+"/releases?per_page=100")
    except (github.VaultError, OSError, ValueError) as e:
        # Never route invalid assets, digest changes or a rejected release through fallback.
        if isinstance(e,github.VaultError) and not str(e).startswith(("GitHub 403:", "GitHub request failed (429)", "GitHub request failed (5", "Could not connect securely")):
            raise
        if isinstance(e,HTTPError) and e.code not in (403,429) and e.code<500:
            raise
        if not INDEX.is_file():
            raise
        row = json.loads(INDEX.read_text()).get(repo)
        if not row:
            raise
        if app:
            app.step("GitHub listing unavailable. Checking the release pinned in this build")
        return [row]

def failure(name, exc):
    # Never include tokens, URLs, session paths or the full exception in the UI.
    if isinstance(exc, github.VaultError):
        if str(exc).startswith("GitHub 403:"):
            return name + ": GitHub refused the release check (403). Try again later."
        return name + ": " + str(exc)
    if isinstance(exc, HTTPError):
        return f"{name}: GitHub download returned HTTP {exc.code}. Retry when the asset is available."
    if isinstance(exc, (URLError,TimeoutError,ConnectionError)):
        return name + ": could not reach the GitHub download server. Check the connection and retry."
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return name + ": insufficient free storage. Make space for the IPA and its signed copy."
    return f"{name}: could not prepare the IPA for signing ({type(exc).__name__})."
