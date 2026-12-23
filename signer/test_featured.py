import hashlib, json, pathlib, sys, tempfile, unittest, zipfile
from unittest.mock import patch
DIST=pathlib.Path("dist")
sys.path.insert(0,str(DIST/"V0ID.ONLINE/app"))
from baristore import private_library as lib

class FeaturedTest(unittest.TestCase):
    def test_bundled_tor_binary(self):
        from baristore import null_release as n, null_bundle as b
        if not (n.SEED/"NULL.json").exists():
            self.assertFalse(list(n.SEED.glob("*.ipa")))
            self.assertFalse((pathlib.Path("bundled")/"NULL.json").exists())
            return
        meta,ipa=b.current([n.SEED])
        self.assertEqual(b.checksum(ipa),meta["sha256"])
        info=b.inspect(ipa,meta["tag"],lib.github.inspect_ipa)
        self.assertEqual(info["version"],meta["version"])
        self.assertEqual(info["build"],meta["build"])
        with zipfile.ZipFile(ipa) as z:
            binary=z.read("Payload/NULL.app/NULL")
        self.assertEqual(binary[:8],bytes.fromhex("cffaedfe0c000001"))
        self.assertIn(b"check.torproject.org",binary)
        self.assertTrue(any(k in binary for k in (b"arti_client", b"tor_dirmgr", b"tor_circmgr")))
        self.assertNotIn(b"Use Cloudflare WARP",binary)

    def test_local_signing_of_bundled_tor(self):
        # A temporary test-only certificate exercises the real signing
        # engine, without a developer account or provisioned device.
        from baristore import null_release as n
        from baristore.sign import bundle, codesign
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        import datetime, plistlib, struct
        if not (n.SEED/"NULL.json").exists():
            self.skipTest("The Tor release is not bundled yet.")
        _, path=n.null_bundle.current([n.SEED])
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Offline test only")])
        now=datetime.datetime.now(datetime.timezone.utc)
        cert=(x509.CertificateBuilder().issuer_name(name).subject_name(name)
              .public_key(key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now-datetime.timedelta(days=1))
              .not_valid_after(now+datetime.timedelta(days=1)).sign(key,hashes.SHA256()))
        identity=codesign.Identity(cert.public_bytes(serialization.Encoding.DER),[],key,"OFFLINETST","Offline test only")
        ipa=bundle.Ipa(str(path))
        app=next(b for b in ipa.bundles() if b.kind==bundle.APP)
        ent={"application-identifier":identity.team+"."+app.id,
             "com.apple.developer.team-identifier":identity.team,"get-task-allow":False}
        plan=bundle.Plan(identity,{app.dir:bundle.Signing(app.id,
            plistlib.dumps({"Name":"Offline test only","Entitlements":ent}),ent)})
        with tempfile.TemporaryDirectory() as d:
            target=str(pathlib.Path(d)/"local-test-only.ipa")
            ipa.write(bundle.sign(ipa,plan,target))
            with zipfile.ZipFile(target) as z:
                self.assertIsNone(z.testzip())
                binary=z.read(app.dir+"/"+app.executable)
                cd=bundle._code_directory_of(binary)
                self.assertIsNotNone(cd)
                _,_,_,_,offset,_,_,pages,limit=struct.unpack_from(">9I",cd)
                page=1<<cd[39]
                self.assertEqual(cd[36],32)
                self.assertEqual(pages,(limit+page-1)//page)
                for i in range(pages):
                    self.assertEqual(hashlib.sha256(binary[i*page:min((i+1)*page,limit)]).digest(),cd[offset+32*i:offset+32*(i+1)])
                for n,path in ((1,"Info.plist"),(3,"_CodeSignature/CodeResources")):
                    self.assertEqual(hashlib.sha256(z.read(app.dir+"/"+path)).digest(),cd[offset-32*n:offset-32*(n-1)])

    def test_manual_update_archive_matches_updater(self):
        with zipfile.ZipFile(DIST/"V0ID.ONLINE.zip") as updater, zipfile.ZipFile(DIST/"v0id-update.zip") as manual:
            self.assertIsNone(manual.testzip())
            self.assertEqual(set(manual.namelist()),{n.replace("V0ID.ONLINE/","v0id update/",1) for n in updater.namelist()})
            for n in updater.namelist():
                self.assertEqual(updater.read(n),manual.read(n.replace("V0ID.ONLINE/","v0id update/",1)))
    def test_no_legacy_install_route(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            v=lib.github.Vault(root/"github",root/"builds")
            with patch.object(lib,"library",return_value=v),patch.object(lib.state,"home",return_value=str(root)):
                self.assertFalse(lib.request(None,{"action":"featured_install","id":"null-ios"})["ok"])
                self.assertTrue(lib.null_source({"repo":"v0id-sys/null-browser","platform":"iOS"}))
                self.assertTrue(lib.null_source({"repo":"v0id-sys/void-vault","package":"bundled/NULL-unsigned.ipa"}))
                self.assertFalse(lib.null_source({"repo":"v0id-sys/null-browser","platform":"Windows"}))
    def test_reject_wrong_checksum(self):
        from ipa_fixture import fixture
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            source=root/"NULL.ipa"
            source.write_bytes(fixture())
            v=lib.github.Vault(root/"github",root/"builds")
            with patch.object(lib.state,"path",side_effect=lambda n:str(root/n)):
                with self.assertRaises(lib.github.VaultError):
                    lib.stage_source(None,v,{"sha256":"0"*64,"bytes":source.stat().st_size},source)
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
