import hashlib, io, pathlib, sys, tempfile, unittest, zipfile
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path("dist/V0ID.ONLINE/app")))
from baristore import discovery as d, github_catalog as g

class DiscoveryTest(unittest.TestCase):
    def fixture(self, asset_name="new.ipa"):
        return {
            "/user/repos": [{"full_name":"v0id-sys/NEW","default_branch":"main"}, {"full_name":"someone/else"}],
            "/repos/v0id-sys/NEW/releases": [{"tag_name":"v2","assets":[{"name":asset_name,"id":12,"state":"uploaded","updated_at":"2026-11-03","size":100}]}],
            "/repos/v0id-sys/NEW/branches":[{"name":"main","commit":{"sha":"a"*40}},{"name":"beta","commit":{"sha":"b"*40}}],
            "/repos/v0id-sys/NEW/git/trees/"+"a"*40: {"tree":[{"type":"blob","path":"build/My App.ipa","sha":"c"*40,"size":100}]},
            "/repos/v0id-sys/NEW/git/trees/"+"b"*40: {"tree":[{"type":"blob","path":"other.ipa","sha":"d"*40,"size":100}]},
            "/repos/v0id-sys/NEW/actions/artifacts":{"artifacts":[{"name":"my-ios-build","id":21,"workflow_run":{"head_branch":"main"}},{"name":"generic-package","id":22},{"name":"old-ios","id":23,"expired":True}]},
        }
    def test_new_sources(self):
        routes=self.fixture()
        fake=type("GH",(),{"json":lambda self,p:routes[p.split("?")[0]]})()
        rows,warnings=d.discover(fake,[])
        self.assertEqual(len(rows),5)
        self.assertFalse(warnings)
        self.assertTrue(all(a["repo"]=="v0id-sys/NEW" for a in rows))
        self.assertEqual({a["platform"] for a in rows},{"iOS","Archive"})
        self.assertEqual(len([a for a in rows if a.get("likelyIPA")]),1)
    def test_release_updates_keep_same_id(self):
        routes=self.fixture()
        fake=type("GH",(),{"json":lambda self,p:routes[p.split("?")[0]]})()
        old,_=d.discover(fake,[])
        routes["/repos/v0id-sys/NEW/releases"][0]["assets"][0].update(id=15,updated_at="2026-12-01")
        new,_=d.discover(fake,[])
        before=next(a for a in old if a["source"]=="release")
        after=next(a for a in new if a["source"]=="release")
        self.assertEqual(before["id"],after["id"])
        self.assertNotEqual(before["latest"]["id"],after["latest"]["id"])
    def test_repo_blob_integrity(self):
        content=pathlib.Path("bundled/NULL-unsigned.ipa").read_bytes()
        sha=hashlib.sha1(f"blob {len(content)}\0".encode()+content).hexdigest()
        app={"source":"blob","repo":"v0id-sys/NEW","package":"demo.ipa","latest":{"id":sha,"bytes":len(content)}}
        fake=type("GH",(),{"request":lambda *args:io.BytesIO(content)})()
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            digest,info=d.download(fake,app,root/"outer.zip",root/"app.ipa")
            self.assertEqual(info["bundle"],"personal.nullbrowser.app")
            self.assertEqual(digest,hashlib.sha256(content).hexdigest())
            app["latest"]["id"]="0"*40
            with self.assertRaises(g.VaultError):d.download(fake,app,root/"outer.zip",root/"wrong.ipa")
    def test_multi_ipa_selection(self):
        content=pathlib.Path("bundled/NULL-unsigned.ipa").read_bytes()
        def download(repo,asset,path):
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("a.ipa",content);z.writestr("folder/b.ipa",content);z.writestr("../unsafe.ipa",content)
        fake=type("GH",(),{"download":staticmethod(download)})()
        app={"source":"archive","repo":"v0id-sys/NEW","package":"build","latest":{"id":12}}
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);outer=root/"outer.zip";ipa=root/"file.ipa"
            with self.assertRaises(d.ChooseMember) as e:d.download(fake,app,outer,ipa)
            self.assertEqual(e.exception.names,["a.ipa","folder/b.ipa"])
            digest,info=d.download(fake,app,outer,ipa,"folder/b.ipa")
            self.assertEqual(info["bundle"],"personal.nullbrowser.app")
    def test_public_discovery_skips_actions_and_private_repositories(self):
        routes={
            "/users/v0id-sys/repos":[{"full_name":"v0id-sys/null-browser","default_branch":"main"},{"full_name":"v0id-sys/private","private":True}],
            "/repos/v0id-sys/null-browser/releases":[{"tag_name":"release-1","assets":[{"name":"NULL.ipa","id":12,"state":"uploaded","updated_at":"2026-12-22","size":100}]}],
            "/repos/v0id-sys/null-browser/git/trees/main":{"tree":[]},
        }
        fake=type("GH",(),{"json":lambda self,p:routes[p.split("?")[0]]})()
        rows,warnings=d.discover_public(fake)
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]["public"])
        self.assertFalse(warnings)
        self.assertEqual(rows[0]["latest"]["tag"],"release-1")

    def test_public_release_digest(self):
        content=pathlib.Path("bundled/NULL-unsigned.ipa").read_bytes()
        class Opener:
            def open(self,req,**kwargs):
                assert req.get_header("Authorization") is None
                assert req.full_url=="https://github.com/v0id-sys/null-browser/releases/download/release-1/NULL.ipa"
                return io.BytesIO(content)
        fake=type("GH",(),{"token":"","opener":Opener()})()
        app={"public":True,"source":"release","repo":"v0id-sys/null-browser","package":"NULL.ipa","latest":{"tag":"release-1","name":"NULL.ipa","bytes":len(content),"digest":"sha256:"+hashlib.sha256(content).hexdigest()}}
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            digest,info=d.download(fake,app,root/"outer.zip",root/"app.ipa")
            self.assertEqual(info["bundle"],"personal.nullbrowser.app")

    def test_partial_scan_keeps_cached_entries(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);v=d.Library(root/"state",root/"files")
            v.set_token("read-only-test")
            v.discovered=[{"id":"auto-previous","latest":{"id":1},"platform":"iOS"}]
            with patch.object(g.Vault,"sync"),patch.object(d,"discover",return_value=([],["partial"])):
                v.sync()
            self.assertTrue(v.discovered[0]["stale"])
            self.assertNotIn("read-only-test",str(v.all()))
            v.clear_access()
            self.assertEqual(v.discovered,[])
