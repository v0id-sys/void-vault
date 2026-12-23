import json, os, sys, tempfile, unittest, io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path("dist/V0ID.ONLINE/app")))
from baristore import app, github_catalog, play_release, release_index
from test_play_bundle import fixture, release

class IntegrityTests(unittest.TestCase):
    def test_ares_fallback(self):
        data=fixture(version="1.1.0",helper=True)
        ref=release(data,version="1.1.0")
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,BARISTORE_HOME=d), \
             patch.object(release_index,"INDEX",Path(d)/"index"), patch.object(github_catalog,"GitHub") as factory:
            session=app.App()
            release_index.INDEX.write_text(json.dumps({play_release.play_bundle.REPO:ref}))
            factory.return_value.json.side_effect=github_catalog.VaultError("GitHub 403: rate limit")
            factory.return_value.opener.open.return_value=io.BytesIO(data)
            self.assertEqual(play_release.fetch(session),"ARES 1.1.0")
            self.assertEqual(Path(session.i["added"]["path"]).read_bytes(),data)
            factory.return_value.json.side_effect=None
            factory.return_value.json.return_value=[dict(ref,assets=[])]
            with self.assertRaisesRegex(app.TaskError,"unique"):
                play_release.fetch(session)
            factory.return_value.opener.open.assert_called_once()
    def test_ares_corrupt_fallback(self):
        data=fixture(version="1.1.0",helper=True)
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,BARISTORE_HOME=d), \
             patch.object(release_index,"INDEX",Path(d)/"index"), patch.object(github_catalog,"GitHub") as factory:
            session=app.App()
            release_index.INDEX.write_text(json.dumps({play_release.play_bundle.REPO:release(data,version="1.1.0")}))
            factory.return_value.json.side_effect=TimeoutError()
            factory.return_value.opener.open.return_value=io.BytesIO(b"x"+data[1:])
            with self.assertRaisesRegex(app.TaskError,"checksum"):
                play_release.fetch(session)
            self.assertIsNone(session.i["added"])
