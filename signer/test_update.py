import contextlib, hashlib, io, json, pathlib,sys,tempfile,unittest,zipfile
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path("dist/V0ID.ONLINE/app")))
from baristore import auto_update as u

class UpdateTest(unittest.TestCase):
    def test_only_new_verified_release(self):
        a={"name":"V0ID.ONLINE.zip","size":100,"digest":"sha256:"+"1"*64,"state":"uploaded","id":1}
        entries=[{"tag_name":"void-online-preview-3","assets":[a]}, {"tag_name":"void-online-preview-4","assets":[dict(a,digest="")]}, {"tag_name":"void-online-preview-5","draft":True,"assets":[a]}, {"tag_name":"other-6","assets":[a]}]
        self.assertEqual(u.select_release(entries,2)[0],3)
        self.assertIsNone(u.select_release(entries,3))
    def zip(self,path,number,extra=None):
        with zipfile.ZipFile(path,"w") as z:
            for name in ("launcher.py","main.py","private_library.py","auto_update.py"):
                z.writestr("V0ID.ONLINE/app/baristore/"+name,"pass\n")
            z.writestr("V0ID.ONLINE/app/build-number",str(number))
            if extra:z.writestr(extra,"bad")
    def test_safe_staging(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);z=p/"update.zip";stage=p/"new";stage.mkdir()
            self.zip(z,3);u.unpack_app(z,stage,3)
            self.assertEqual((stage/"build-number").read_text(),"3")
    def test_wrong_version(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);z=p/"update.zip";stage=p/"new";stage.mkdir()
            self.zip(z,2)
            with self.assertRaises(ValueError):u.unpack_app(z,stage,3)
    def test_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);z=p/"update.zip";stage=p/"new";stage.mkdir()
            self.zip(z,3,"V0ID.ONLINE/app/../../outside")
            with self.assertRaises(ValueError):u.unpack_app(z,stage,3)
            self.assertFalse((p/"outside").exists())
    def test_packaged_cellular_ui(self):
        base=pathlib.Path("dist/V0ID.ONLINE/app/baristore")
        self.assertIn("Continue with cellular",(base/"page/setup.js").read_text())
        self.assertIn("void_pair_import",(base/"web.py").read_text())
        self.assertIn("Verifying your existing device trust",(base/"cellular_pairing.py").read_text())
        self.assertIn("#ff4c55",(base/"page/base.css").read_text())
        self.assertTrue((base/"auto_update.py").is_file())

    def make_home(self,d):
        home=pathlib.Path(d)
        current=home/"app";current.mkdir()
        (current/"build-number").write_text("5")
        (home/u.TOKEN_NAME).write_text("example-read-only-token")
        (home/"pairing").write_text("keep pairing data")
        (home/"certificate").write_text("keep certificate data")
        return home
    def test_checks_every_launch_and_preserves_existing_data(self):
        with tempfile.TemporaryDirectory() as d:
            home=self.make_home(d)
            z=home/"fixture.zip";self.zip(z,6)
            data=z.read_bytes()
            asset={"name":"V0ID.ONLINE.zip","state":"uploaded","size":len(data),"digest":"sha256:"+hashlib.sha256(data).hexdigest(),"id":42}
            releases=[{"tag_name":"void-online-preview-6","assets":[asset]}]
            def request(token,opener,path,accept):
                self.assertEqual(token,"example-read-only-token")
                return io.BytesIO(data if "/releases/assets/" in path else json.dumps(releases).encode())
            with patch.object(u,"github_request",side_effect=request) as calls,patch.object(u,"running",return_value=False),contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(u.check(home),"updated")
                self.assertEqual(u.check(home),"current")
                self.assertEqual(calls.call_count,3)
            self.assertIn("checking GitHub releases",out.getvalue())
            self.assertIn("updated to build 6",out.getvalue())
            self.assertNotIn("example-read-only-token",out.getvalue())
            self.assertEqual((home/"app/build-number").read_text(),"6")
            self.assertEqual((home/"app.old/build-number").read_text(),"5")
            self.assertEqual((home/"pairing").read_text(),"keep pairing data")
            self.assertEqual((home/"certificate").read_text(),"keep certificate data")
    def test_running_session_still_checks_but_defers_replacement(self):
        with tempfile.TemporaryDirectory() as d:
            home=self.make_home(d)
            releases=[{"tag_name":"void-online-preview-6","assets":[{"name":"V0ID.ONLINE.zip","state":"uploaded","size":100,"digest":"sha256:"+"1"*64,"id":42}]}]
            with patch.object(u,"fetch_releases",return_value=releases) as fetch,patch.object(u,"running",return_value=True),patch.object(u,"github_request") as download:
                self.assertEqual(u.check(home),"deferred")
                fetch.assert_called_once()
                download.assert_not_called()
            self.assertEqual((home/"app/build-number").read_text(),"5")
    def test_no_saved_token_checks_public_releases(self):
        with tempfile.TemporaryDirectory() as d:
            home=self.make_home(d)
            (home/u.TOKEN_NAME).unlink()
            with patch.object(u,"fetch_releases",return_value=[]) as fetch,contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(u.check(home),"current")
                self.assertEqual(fetch.call_args.args[0],"")
                self.assertIn("checking GitHub releases",output.getvalue())

    def test_public_update_downloads_without_authorization(self):
        with tempfile.TemporaryDirectory() as d:
            home=self.make_home(d)
            (home/u.TOKEN_NAME).unlink()
            z=home/"fixture.zip";self.zip(z,6)
            data=z.read_bytes()
            asset={"name":"V0ID.ONLINE.zip","state":"uploaded","size":len(data),"digest":"sha256:"+hashlib.sha256(data).hexdigest(),"id":42}
            releases=[{"tag_name":"void-online-preview-6","assets":[asset]}]
            class Opener:
                def open(self,req,**kwargs):
                    assert req.full_url=="https://github.com/v0id-sys/void-vault/releases/download/void-online-preview-6/V0ID.ONLINE.zip"
                    assert req.get_header("Authorization") is None
                    return io.BytesIO(data)
            with patch.object(u,"fetch_releases",return_value=releases),patch.object(u,"running",return_value=False),patch.object(u.urllib.request,"build_opener",return_value=Opener()):
                self.assertEqual(u.check(home),"updated")
            self.assertFalse((home/u.TOKEN_NAME).exists())
            self.assertEqual((home/"app/build-number").read_text(),"6")
    def test_bad_digest_keeps_old_build(self):
        with tempfile.TemporaryDirectory() as d:
            home=self.make_home(d)
            data=b"untrusted data"
            releases=[{"tag_name":"void-online-preview-6","assets":[{"name":"V0ID.ONLINE.zip","state":"uploaded","size":len(data),"digest":"sha256:"+"1"*64,"id":42}]}]
            with patch.object(u,"fetch_releases",return_value=releases),patch.object(u,"running",return_value=False),patch.object(u,"github_request",return_value=io.BytesIO(data)):
                self.assertEqual(u.check(home),"unavailable")
            self.assertEqual((home/"app/build-number").read_text(),"5")
            self.assertFalse(list(home.glob("update-*.zip")))
    def test_update_setup_is_visible_before_pairing(self):
        base=pathlib.Path("dist/V0ID.ONLINE/app/baristore")
        self.assertIn(">Automatic updates</button>",(base/"page/setup.js").read_text())
        self.assertIn('voidCall("enable_updates",{token})',(base/"page/store.js").read_text())
        self.assertIn("auto_update.fetch_releases(candidate.token)",(base/"private_library.py").read_text())

