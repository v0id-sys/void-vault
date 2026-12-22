import json, os, pathlib, plistlib, sys, tempfile, unittest, zipfile
DIST=pathlib.Path("dist")
class PackageTest(unittest.TestCase):
    def test_bundle(self):
        with zipfile.ZipFile(DIST/"V0ID.ONLINE.zip") as z:
            self.assertIsNone(z.testzip())
            names=z.namelist()
            for suffix in ("install.py","voidonline","UPSTREAM-LICENSE.txt","V0ID-Home.mobileconfig","app/baristore/private_library.py","app/baristore/github_catalog.py"):
                self.assertIn("V0ID.ONLINE/"+suffix,names)
            self.assertFalse(any("__pycache__" in n for n in names))
            read=lambda p:z.read("V0ID.ONLINE/"+p).decode()
            self.assertIn("MIT License",read("UPSTREAM-LICENSE.txt"))
            self.assertIn("DEFAULT_SOURCES = []",read("app/baristore/store.py"))
            self.assertIn(".void-online",read("voidonline"))
            self.assertIn("v0id-sys/Quill",read("app/baristore/github_catalog.py"))
            self.assertNotIn("Open BariStore",read("app/baristore/github_catalog.py"))
            p=plistlib.loads(z.read("V0ID.ONLINE/V0ID-Home.mobileconfig"))
            self.assertEqual(len(p["PayloadContent"]),1)
            self.assertEqual(p["PayloadContent"][0]["PayloadType"],"com.apple.webClip.managed")
            self.assertEqual(p["PayloadContent"][0]["URL"],"ashellmini://voidonline")
            self.assertTrue(p["PayloadContent"][0]["IsRemovable"])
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
