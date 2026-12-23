import json, os, pathlib, plistlib, sys, tempfile, unittest, zipfile
DIST=pathlib.Path("dist")
class PackageTest(unittest.TestCase):
    def test_bundle(self):
        with zipfile.ZipFile(DIST/"V0ID.ONLINE.zip") as z:
            self.assertIsNone(z.testzip())
            names=z.namelist()
            for suffix in ("install.py","voidonline","UPSTREAM-LICENSE.txt","V0ID-Home.mobileconfig","app/baristore/private_library.py","app/baristore/github_catalog.py","app/baristore/play_bundle.py","app/baristore/play_release.py"):
                self.assertIn("V0ID.ONLINE/"+suffix,names)
            self.assertFalse(any("__pycache__" in n for n in names))
            read=lambda p:z.read("V0ID.ONLINE/"+p).decode()
            self.assertIn("MIT License",read("UPSTREAM-LICENSE.txt"))
            self.assertIn('r.get("source") == "play_latest"',read("app/baristore/web.py"))
            self.assertIn("DEFAULT_SOURCES = []",read("app/baristore/store.py"))
            self.assertIn(".void-online",read("voidonline"))
            self.assertIn("v0id-sys/Quill",read("app/baristore/github_catalog.py"))
            self.assertNotIn("Open BariStore",read("app/baristore/github_catalog.py"))
            p=plistlib.loads(z.read("V0ID.ONLINE/V0ID-Home.mobileconfig"))
            self.assertEqual(p["PayloadDisplayName"],"v0id")
            self.assertEqual(p["PayloadOrganization"],"v0id")
            self.assertIn("shortcut.ensure_shortcut(state.home())",read("app/baristore/launcher.py"))
            home=read("app/baristore/home.py")
            self.assertIn('name = "v0id" if target.words',home)
            self.assertIn('"PayloadOrganization": "v0id"',home)
            self.assertIn('MACHINE_NAME = "v0id"',read("app/baristore/apple/portal.py"))
            self.assertEqual(len(p["PayloadContent"]),1)
            self.assertEqual(p["PayloadContent"][0]["PayloadType"],"com.apple.webClip.managed")
            self.assertEqual(p["PayloadContent"][0]["URL"],"ashellmini://voidonline")
            self.assertTrue(p["PayloadContent"][0]["IsRemovable"])
    def test_self_contained_help_and_engine(self):
        base = DIST/"V0ID.ONLINE/app/baristore"
        for p in base.rglob("*"):
            if p.suffix in (".py",".html",".js",".json",".css"):
                data=p.read_text().lower()
                for removed in ("buymeacoffee.com", "github.com/sponsors", "barismd", "supporters.json", "open.donate", "views.donate"):
                    self.assertNotIn(removed,data,str(p))
        self.assertIn("VIEWS.help=", (base/"page/store.js").read_text())
        self.assertNotIn("repository: barismd",pathlib.Path(".github/workflows/signer.yml").read_text())
        self.assertIn("Copyright",pathlib.Path("engine/LICENSE").read_text())
        self.assertIn("data:image/svg+xml;base64,", (base/"page/screens.css").read_text())
    def test_existing_user_shortcut(self):
        import runpy
        shortcut=runpy.run_path(str(DIST/"V0ID.ONLINE/app/baristore/shortcut.py"))
        with tempfile.TemporaryDirectory() as d:
            docs=pathlib.Path(d)
            folder=docs/"bin"
            folder.mkdir()
            (folder/"voidonline").write_text('print("launched")')
            home = docs/".void-online"
            self.assertTrue(shortcut["ensure_shortcut"](home))
            self.assertTrue(shortcut["ensure_shortcut"](home))
            (folder/"v0").write_text("existing")
            self.assertFalse(shortcut["ensure_shortcut"](home))
            self.assertEqual((folder/"v0").read_text(),"existing")
    def test_local_catalog_safety(self):
        # Import only the catalogue backend, no Apple/device credentials or services.
        sys.path.insert(0,str(DIST/"V0ID.ONLINE/app"))
        from baristore import github_catalog as g
        self.assertEqual(len(g.validate_catalog(g.DEFAULT_CATALOG)),5)
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            v=g.Vault(root/"state",root/"files")
            v.set_token("test-token")
            self.assertTrue(v.all()["connected"])
            self.assertFalse(any(p.is_file() for p in root.rglob("*")))
            v.token=""
            self.assertFalse(v.all()["connected"])
