import pathlib,sys,tempfile,unittest,zipfile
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
