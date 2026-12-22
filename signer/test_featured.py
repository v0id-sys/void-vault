import hashlib, json, pathlib, sys, tempfile, unittest, zipfile
from unittest.mock import patch
DIST=pathlib.Path("dist")
sys.path.insert(0,str(DIST/"V0ID.ONLINE/app"))
from baristore import private_library as lib

class FeaturedTest(unittest.TestCase):
    def test_manual_update_archive_matches_updater(self):
        with zipfile.ZipFile(DIST/"V0ID.ONLINE.zip") as updater, zipfile.ZipFile(DIST/"v0id-update.zip") as manual:
            self.assertIsNone(manual.testzip())
            self.assertEqual(set(manual.namelist()),{n.replace("V0ID.ONLINE/","v0id update/",1) for n in updater.namelist()})
            for n in updater.namelist():
                self.assertEqual(updater.read(n),manual.read(n.replace("V0ID.ONLINE/","v0id update/",1)))
    def test_browser_metadata_and_staged_review_without_github(self):
        rec,source=lib.featured_record()
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),rec["sha256"])
        self.assertEqual(source.stat().st_size,rec["bytes"])
        lib.github.inspect_ipa(source,rec["bundle"])
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            v=lib.github.Vault(root/"github",root/"builds")
            class Handler:
                def _uploaded(self, path, size, started):
                    assert pathlib.Path(path).read_bytes()==source.read_bytes()
                    return {"ok":True,"name":"NULL","path":path,"size":size}
            with patch.object(lib,"library",return_value=v),patch.object(lib.state,"home",return_value=str(root)),patch.object(lib.state,"path",side_effect=lambda n:str(root/n)):
                status=lib.request(Handler(),{"action":"state"})
                self.assertFalse(status["connected"])
                self.assertTrue(status["featured"]["available"])
                result=lib.request(Handler(),{"action":"featured_install","id":"null-ios"})
                self.assertTrue(result["ok"],result)
                self.assertEqual(result["ipa"]["name"],"NULL")
                self.assertFalse(result["connected"])
                self.assertFalse(lib.request(Handler(),{"action":"featured_install","id":"unknown"})["ok"])
    def test_reject_wrong_checksum(self):
        rec,source=lib.featured_record()
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            v=lib.github.Vault(root/"github",root/"builds")
            with patch.object(lib.state,"path",side_effect=lambda n:str(root/n)):
                with self.assertRaises(lib.github.VaultError):
                    lib.stage_source(None,v,{**rec,"sha256":"0"*64},source)
                self.assertEqual(list((root/"ipas").iterdir()),[])
    def test_enable_updates_verifies_before_saving_token(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            v=lib.github.Vault(root/"github",root/"builds")
            token="example-test-token"
            token_file=root/lib.auto_update.TOKEN_NAME
            with patch.object(lib,"library",return_value=v),patch.object(lib.state,"home",return_value=str(root)),patch.object(lib.state,"path",side_effect=lambda n:str(root/n)):
                with patch.object(lib.auto_update,"fetch_releases",side_effect=OSError("failed")):
                    result=lib.request(None,{"action":"enable_updates","token":token})
                    self.assertFalse(result["ok"])
                    self.assertFalse(token_file.exists())
                with patch.object(lib.auto_update,"fetch_releases",return_value=[]) as fetch:
                    result=lib.request(None,{"action":"enable_updates","token":token})
                    self.assertTrue(result["ok"],result)
                    self.assertTrue(result["autoUpdates"])
                    fetch.assert_called_once_with(token)
                    self.assertEqual(token_file.read_text(),token)
                    self.assertNotIn(token,str(result))
