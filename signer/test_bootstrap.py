import hashlib, io, json, pathlib, tempfile, unittest, zipfile
from unittest.mock import patch
import bootstrap as b

class BootstrapTest(unittest.TestCase):
    def test_install_actual_release_preserve_device_trust(self):
        archive=pathlib.Path("dist/V0ID.ONLINE.zip").read_bytes()
        with zipfile.ZipFile(io.BytesIO(archive)) as z: number=int(z.read("V0ID.ONLINE/app/build-number"))
        asset={"name":"V0ID.ONLINE.zip","state":"uploaded","id":2,"size":len(archive),"digest":"sha256:"+hashlib.sha256(archive).hexdigest()}
        releases=[{"tag_name":f"void-online-preview-{number}","assets":[asset]}]
        def response(opener,token,path,accept="application/vnd.github+json"):
            return io.BytesIO(archive if "/assets/" in path else json.dumps(releases).encode())
        with tempfile.TemporaryDirectory() as td:
            docs=pathlib.Path(td);home=docs/".void-online";home.mkdir()
            (home/"pairing.plist").write_bytes(b"existing owner trust")
            with patch.object(b,"request",side_effect=response):
                self.assertEqual(b.install("mock-read-only",docs),number)
            self.assertTrue((docs/"bin/voidonline").is_file())
            self.assertTrue((docs/"bin/v0").stat().st_mode & 0o100)
            self.assertTrue((home/"app/baristore/discovery.py").is_file())
            self.assertEqual((home/"pairing.plist").read_bytes(),b"existing owner trust")
            self.assertEqual((home/"github-update-token").read_text().strip(),"mock-read-only")
            self.assertEqual((home/"github-update-token").stat().st_mode & 0o777,0o600)
    def test_public_install_no_token(self):
        archive=pathlib.Path("dist/V0ID.ONLINE.zip").read_bytes()
        with zipfile.ZipFile(io.BytesIO(archive)) as z: number=int(z.read("V0ID.ONLINE/app/build-number"))
        asset={"name":"V0ID.ONLINE.zip","state":"uploaded","id":2,"size":len(archive),"digest":"sha256:"+hashlib.sha256(archive).hexdigest()}
        releases=[{"tag_name":f"void-online-preview-{number}","assets":[asset]}]
        class Opener:
            def open(self,req,**kwargs):
                assert req.get_header("Authorization") is None
                if req.full_url.startswith("https://api.github.com/"):return io.BytesIO(json.dumps(releases).encode())
                assert req.full_url==f"https://github.com/v0id-sys/void-vault/releases/download/void-online-preview-{number}/V0ID.ONLINE.zip"
                return io.BytesIO(archive)
        with tempfile.TemporaryDirectory() as td:
            docs=pathlib.Path(td)
            self.assertEqual(b.install("",docs,Opener()),number)
            self.assertTrue((docs/"bin/voidonline").is_file())
            self.assertTrue((docs/"bin/v0").stat().st_mode & 0o100)
            self.assertFalse((docs/".void-online/github-update-token").exists())

    def test_bad_digest_does_not_install(self):
        asset={"name":"V0ID.ONLINE.zip","state":"uploaded","id":2,"size":3,"digest":"sha256:"+"a"*64}
        releases=[{"tag_name":"void-online-preview-8","assets":[asset]}]
        with tempfile.TemporaryDirectory() as td:
            docs=pathlib.Path(td)
            with patch.object(b,"request",side_effect=[io.BytesIO(json.dumps(releases).encode()),io.BytesIO(b"bad")]):
                with self.assertRaises(ValueError): b.install("mock-token",docs)
            self.assertFalse((docs/"bin/voidonline").exists())
            self.assertFalse((docs/".void-online/github-update-token").exists())
    def test_safe_extract(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);archive=root/"x.zip";dest=root/"temp";dest.mkdir()
            with zipfile.ZipFile(archive,"w") as z:z.writestr("V0ID.ONLINE/../escape","bad")
            with self.assertRaises(ValueError): b.unpack(archive,dest,8)
            self.assertFalse((root/"escape").exists())
