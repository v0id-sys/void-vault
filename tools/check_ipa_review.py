"""Exercise the real release assets without access to the GitHub listings or an Apple ID."""
from pathlib import Path
import os, sys, tempfile, json
from unittest.mock import patch
sys.path.insert(0, sys.argv[1] if len(sys.argv)>1 else "dist/V0ID.ONLINE/app")
from baristore import app, null_release, play_release, release_index, github_catalog
from baristore.sign import bundle

with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, BARISTORE_HOME=d), \
     patch.object(github_catalog.GitHub, "json", side_effect=github_catalog.VaultError("GitHub 403: rate limited")):
    index = json.loads(release_index.INDEX.read_text())
    session = app.App()
    for channel, repo in [(null_release, "v0id-sys/null-browser"),(play_release, "v0id-sys/v0id-play")]:
        result=channel.fetch(session)
        file=Path(session.i["added"]["path"])
        meta = index[repo]["assets"][0]
        assert file.stat().st_size==meta["size"]
        assert "sha256:"+null_release.null_bundle.checksum(file)==meta["digest"]
        assert bundle.peek(str(file)).id==channel.BUNDLE
        print("Verified and staged",result,meta["size"],"bytes",flush=True)
