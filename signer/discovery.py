"""Read-only, owner-scoped discovery of IPA sources. No packages are downloaded by polling."""
import hashlib
import re
import time
from urllib.parse import quote, urlencode
from pathlib import PurePosixPath

from . import github_catalog as g

OWNER = "v0id-sys"
PAGES = 10
MAX_BRANCHES = 24
IPA_NAME = re.compile(r"\.ipa$", re.I)
IOS_ARCHIVE = re.compile(r"(^|[-_. ])(ipa|ios|iphone|sideload)([-_. ]|$)", re.I)


def source_id(repo, kind, name):
    return "auto-" + hashlib.sha256(f"{repo}\0{kind}\0{name}".encode()).hexdigest()[:32]


def safe_name(name):
    return isinstance(name, str) and 0 < len(name) <= 240 and not any(ord(c) < 32 for c in name)


def page(gh, path, field=None):
    for i in range(1, PAGES + 1):
        separator = "&" if "?" in path else "?"
        data = gh.json(path + separator + urlencode({"per_page": 100, "page": i}))
        rows = data.get(field, []) if field and isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise g.VaultError("Unexpected GitHub listing.")
        yield from (x for x in rows if isinstance(x, dict))
        if len(rows) < 100:
            return
    raise g.VaultError("A GitHub listing reached its scan limit.")


def entry(repo, kind, key, name, version, **extra):
    return {"id": source_id(repo, kind, key), "name": name, "repo": repo,
            "platform": "iOS" if kind != "archive" else "Archive",
            "description": {"release": "GitHub release", "blob": "Repository file",
                            "archive": "Actions build archive"}[kind],
            "source": kind, "package": name, "latest": version, **extra}


def discover(gh, configured):
    results, warnings = {}, []
    known = {(a["repo"], a.get("artifact"), a.get("branch")) for a in configured}
    known_releases = {(a["repo"], a.get("releaseAsset")) for a in configured}

    def add(row):
        previous = results.get(row["id"])
        if not previous or (row["latest"].get("created", ""), row["latest"].get("sort", 0)) > (previous["latest"].get("created", ""), previous["latest"].get("sort", 0)):
            results[row["id"]] = row

    repos = list(page(gh, "/user/repos?affiliation=owner,collaborator&sort=updated"))
    for obj in repos:
        repo = obj.get("full_name", "")
        if not isinstance(repo, str) or not g.REPO_RE.fullmatch(repo) or not repo.lower().startswith(OWNER + "/"):
            continue
        base = "/repos/" + repo
        try:
            for release in page(gh, base + "/releases"):
                if release.get("draft"):
                    continue
                for asset in release.get("assets", []):
                    name, aid = asset.get("name"), asset.get("id")
                    if not safe_name(name) or not IPA_NAME.search(name) or not isinstance(aid, int) or aid <= 0 or asset.get("state") != "uploaded" or (repo, name) in known_releases:
                        continue
                    add(entry(repo, "release", name, name, {"kind": "release", "id": aid, "sort": aid,
                        "created": asset.get("updated_at", ""), "bytes": asset.get("size", 0),
                        "digest": asset.get("digest") or "", "commit": str(release.get("tag_name", ""))[:80]}))
        except (g.VaultError, OSError, ValueError, TypeError):
            warnings.append(repo + " releases")
        # A branch ref may move; pin files to immutable blob hashes from its tree.
        try:
            default = obj.get("default_branch") or "main"
            branches = [b for b in page(gh, base + "/branches") if safe_name(b.get("name"))]
            branches.sort(key=lambda b: b["name"] != default)
            if len(branches) > MAX_BRANCHES:
                warnings.append(repo + " additional branches")
            seen = set()
            for branch in branches[:MAX_BRANCHES]:
                head = (branch.get("commit") or {}).get("sha")
                if not isinstance(head, str) or not re.fullmatch(r"[a-f0-9]{40}", head) or head in seen:
                    continue
                seen.add(head)
                try:
                    tree = gh.json(base + "/git/trees/" + head + "?recursive=1")
                    if tree.get("truncated"):
                        warnings.append(repo + " large tree")
                    for f in tree.get("tree", []):
                        path, sha = f.get("path"), f.get("sha")
                        if f.get("type") != "blob" or not safe_name(path) or not IPA_NAME.search(path) or not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
                            continue
                        # Keep branch-specific source slots stable when the blob changes.
                        add(entry(repo, "blob", path + ":" + branch["name"], PurePosixPath(path).name,
                                  {"kind": "blob", "id": sha, "created": "", "bytes": f.get("size", 0),
                                   "commit": head[:10]}, path=path, branch=branch["name"]))
                except (g.VaultError, OSError, ValueError, TypeError):
                    warnings.append(repo + "/" + branch["name"])
        except (g.VaultError, OSError, ValueError, TypeError):
            warnings.append(repo + " source files")
        try:
            for artifact in page(gh, base + "/actions/artifacts", "artifacts"):
                name, aid = artifact.get("name"), artifact.get("id")
                run = artifact.get("workflow_run") or {}
                branch = run.get("head_branch") or ""
                if not safe_name(name) or not isinstance(aid, int) or aid <= 0 or artifact.get("expired") or (repo,name,branch) in known:
                    continue
                # Generic archive names are not assumed to contain an IPA. Present as inspectable candidates.
                likely = bool(IOS_ARCHIVE.search(name))
                add(entry(repo, "archive", name + ":" + branch, name, {"kind": "artifact", "id": aid, "sort": aid,
                    "created": artifact.get("created_at", ""), "bytes": artifact.get("size_in_bytes", 0),
                    "digest": artifact.get("digest") or "", "expires": artifact.get("expires_at", ""),
                    "commit": str(run.get("head_sha") or "")[:10]}, branch=branch, likelyIPA=likely))
        except (g.VaultError, OSError, ValueError, TypeError):
            warnings.append(repo + " Actions")
    return list(results.values()), sorted(set(warnings))


def discover_public(gh):
    """Anonymous discovery: public release assets and default-branch IPA files.
    GitHub Actions archive downloads require authenticated access, so public CI
    should publish installable IPAs as release assets instead.
    """
    results, warnings = {}, []
    repos = list(page(gh, "/users/" + OWNER + "/repos?type=owner&sort=updated"))
    # Keep anonymous requests bounded. The public API has a small hourly limit.
    if len(repos)>20: warnings.append("Additional public repositories")
    for obj in repos[:20]:
        repo=obj.get("full_name","")
        if not isinstance(repo,str) or not g.REPO_RE.fullmatch(repo) or not repo.lower().startswith(OWNER+"/") or obj.get("private"):
            continue
        base="/repos/"+repo
        try:
            for release in page(gh,base+"/releases"):
                tag=release.get("tag_name")
                if release.get("draft") or not safe_name(tag):continue
                for asset in release.get("assets",[]):
                    name,aid=asset.get("name"),asset.get("id")
                    if not safe_name(name) or "/" in name or "\\" in name or not IPA_NAME.search(name) or not isinstance(aid,int) or aid<=0 or asset.get("state")!="uploaded":continue
                    row=entry(repo,"release",name,name,{"kind":"release","id":aid,"sort":aid,"created":asset.get("updated_at",""),
                        "bytes":asset.get("size",0),"digest":asset.get("digest") or "","commit":tag,"tag":tag,"name":name},public=True)
                    prev=results.get(row["id"])
                    if not prev or (row["latest"]["created"],aid)>(prev["latest"]["created"],prev["latest"]["id"]):results[row["id"]]=row
        except (g.VaultError,OSError,ValueError,TypeError):
            warnings.append(repo+" releases")
        branch=obj.get("default_branch") or "main"
        if not safe_name(branch):continue
        try:
            tree=gh.json(base+"/git/trees/"+quote(branch,safe="")+"?recursive=1")
            if tree.get("truncated"):warnings.append(repo+" large tree")
            for f in tree.get("tree",[]):
                path,sha=f.get("path"),f.get("sha")
                if f.get("type")!="blob" or not safe_name(path) or not IPA_NAME.search(path) or not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha):continue
                row=entry(repo,"blob",path+":"+branch,PurePosixPath(path).name,{"kind":"blob","id":sha,"created":"","bytes":f.get("size",0),"commit":sha[:10]},path=path,branch=branch,public=True)
                results[row["id"]]=row
        except (g.VaultError,OSError,ValueError,TypeError):
            warnings.append(repo+" source files")
    return list(results.values()),sorted(set(warnings))


class ChooseMember(g.VaultError):
    def __init__(self, names):
        super().__init__("Choose an IPA from this archive.")
        self.names = names


def download(gh, app, outer, package, member=None):
    import zipfile
    kind, version = app["source"], app["latest"]
    if kind == "blob":
        # GitHub returns raw blob data; independently verify its immutable Git object hash.
        sha = version["id"]
        with gh.request(f"/repos/{app['repo']}/git/blobs/{sha}", "application/vnd.github.raw+json") as src, package.open("xb") as out:
            size, digest = g.copy_limited(src, out)
        if version.get("bytes") and size != version["bytes"]:
            raise g.VaultError("Repository file length mismatch.")
        h = hashlib.sha1(f"blob {size}\0".encode())
        with package.open("rb") as src:
            while True:
                data = src.read(1024 * 1024)
                if not data:
                    break
                h.update(data)
        if h.hexdigest() != sha:
            raise g.VaultError("Repository file checksum mismatch (Git LFS pointers require a release or Actions upload).")
    elif kind == "release":
        if app.get("public") and not getattr(gh,"token",""):
            from urllib.request import Request
            repo=app["repo"]
            if not g.REPO_RE.fullmatch(repo) or not repo.lower().startswith(OWNER+"/"):raise g.VaultError("Invalid source repository.")
            tag,name=version["tag"],version["name"]
            url="https://github.com/"+repo+"/releases/download/"+quote(tag,safe="")+"/"+quote(name,safe="")
            with gh.opener.open(Request(url,headers={"User-Agent":"V0ID-ONLINE"}),timeout=90) as src,package.open("xb") as out:
                size,digest=g.copy_limited(src,out)
            if version.get("bytes") and size!=version["bytes"]:raise g.VaultError("Release asset length mismatch.")
            expected=version.get("digest")
            if expected and expected.lower()!="sha256:"+digest:raise g.VaultError("Release asset checksum mismatch.")
        else:
            digest = gh.download(app["repo"], version, package)
    elif kind == "archive":
        gh.download(app["repo"], version, outer)
        with zipfile.ZipFile(outer) as archive:
            infos = [i for i in archive.infolist() if not i.is_dir() and safe_name(i.filename) and IPA_NAME.search(i.filename)
                     and i.file_size <= g.MAX_FILE and not i.filename.startswith("/") and ".." not in PurePosixPath(i.filename).parts and "\\" not in i.filename]
            if not infos:
                raise g.VaultError("No IPA found in this build archive.")
            names = [i.filename for i in infos]
            if len(names) != len(set(names)):
                raise g.VaultError("Duplicate IPA paths in archive.")
            if member is None and len(names)>1:
                raise ChooseMember(names[:100])
            if member is None:
                member = names[0]
            if member not in names:
                raise g.VaultError("The selected IPA is no longer present.")
            with archive.open(member) as src, package.open("xb") as out:
                _,digest = g.copy_limited(src,out)
    else:
        raise g.VaultError("Unsupported package source.")
    # Verify package structure and known NULL identity before it can reach signing review.
    expected = "personal.nullbrowser.app" if app["repo"] == "v0id-sys/null-browser" and "null" in app["package"].lower() else None
    return digest, g.inspect_ipa(package, expected)


class Library(g.Vault):
    def __init__(self, root, files):
        super().__init__(root, files)
        cached = self.load("discovered.json", {})
        self.discovered = cached.get("apps", []) if isinstance(cached, dict) else []
        self.synced_at = cached.get("syncedAt", 0) if isinstance(cached, dict) else 0
        self.warnings = []
        self.latest.update(self.load("latest.json", {}))

    def sync(self):
        self.catalog_error=""
        if self.token: super().sync()
        try:
            rows, self.warnings = (discover(g.GitHub(self.token), self.apps) if self.token else discover_public(g.GitHub("")))
            # Do not erase previously seen sources if a scan failed partway through.
            if self.warnings:
                combined = {a["id"]: dict(a, stale=True) for a in self.discovered}
                combined.update({a["id"]: a for a in rows})
                rows = list(combined.values())
            self.discovered = rows
            self.synced_at = int(time.time())
            self.save("discovered.json", {"apps": rows, "syncedAt": self.synced_at})
            self.save("latest.json", self.latest)
        except (g.VaultError, OSError, ValueError, TypeError):
            self.warnings = ["GitHub repository scan"]
            self.catalog_error = "Refresh incomplete. Saved builds remain available."

    def clear_access(self):
        self.discovered = []
        self.synced_at = 0
        self.warnings = []
        for name in ("discovered.json", "latest.json"):
            try: (self.root / name).unlink()
            except FileNotFoundError: pass

    def all(self):
        data = super().all()
        if not self.token:
            data["apps"]=[a for a in data["apps"] if a.get("downloaded") and a["id"].startswith("local-")]
        data["apps"] += [{**a, "downloaded": self.records.get(a["id"])} for a in self.discovered if self.token or a.get("public")]
        data.update(connected=True,privateConnected=bool(self.token),publicMode=not bool(self.token),syncedAt=self.synced_at, partialScan=bool(self.warnings))
        return data

    def fetch(self, aid, member=None):
        import tempfile
        import os
        from pathlib import Path
        app = next((a for a in self.discovered if a["id"] == aid), None)
        if not app:
            return super().fetch(aid)
        if (not self.token and not app.get("public")) or app.get("stale"):
            raise g.VaultError("Refresh GitHub access before downloading this build.")
        version = app["latest"]
        from .auto_update import remove_tree
        td = Path(tempfile.mkdtemp(dir=self.root))
        try:
            outer, package = Path(td)/"outer.zip", Path(td)/"package.ipa"
            digest, info = download(g.GitHub(self.token), app, outer, package, member)
            filename = f"{aid}-{digest[:12]}.ipa"
            target = self.files / filename
            os.replace(package, target)
        finally:
            remove_tree(td)
        rec = {**info, "artifactId": version["id"], "sha256": digest,
               "file": filename, "bytes": target.stat().st_size}
        self.records[aid] = rec
        self.save("records.json", self.records)
        return rec
