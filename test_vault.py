import hashlib
import io
import json
import plistlib
import struct
import tempfile
import unittest
import urllib.request
import zipfile
from pathlib import Path

from vault import Vault, VaultError, validate_catalog, DEFAULT_CATALOG, inspect_ipa, unpack_artifact, copy_limited, SafeRedirect


def create_ipa(path, bundle="personal.nullbrowser.app", cpu=0x0100000c):
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("Payload/NULL.app/Info.plist",plistlib.dumps({
            "CFBundleIdentifier":bundle,"CFBundleExecutable":"NULL","CFBundlePackageType":"APPL",
            "CFBundleDisplayName":"NULL","CFBundleVersion":"1","CFBundleShortVersionString":"0.1.0"}))
        z.writestr("Payload/NULL.app/NULL",struct.pack("<II",0xfeedfacf,cpu)+b"test")


class VaultTests(unittest.TestCase):
    def test_default_and_owner(self):
        self.assertEqual(len(validate_catalog(DEFAULT_CATALOG)),2)
        invalid={"schema":1,"apps":[dict(DEFAULT_CATALOG["apps"][0],repo="malicious/other")]}
        with self.assertRaises(VaultError): validate_catalog(invalid)
    def test_release_source(self):
        item=dict(DEFAULT_CATALOG["apps"][0],releaseAsset="NULL-unsigned.ipa")
        del item["artifact"]
        self.assertEqual(validate_catalog({"schema":1,"apps":[item]})[0]["releaseAsset"],"NULL-unsigned.ipa")
    def test_import(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);create_ipa(p/"test.ipa")
            v=Vault(p/"state",p/"files")
            data=(p/"test.ipa").read_bytes()
            result=v.import_ipa(io.BytesIO(data),len(data))
            self.assertEqual(result["name"],"NULL")
            self.assertEqual(result["sha256"],hashlib.sha256(data).hexdigest())
            self.assertEqual((p/"files"/result["file"]).read_bytes(),data)
    def test_wrong_bundle_and_arch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.ipa";create_ipa(p,bundle="wrong.id")
            with self.assertRaises(VaultError): inspect_ipa(p,"expected.id")
            create_ipa(p,cpu=0x01000007)
            with self.assertRaises(VaultError): inspect_ipa(p)
    def test_unpack_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);create_ipa(p/"a.ipa")
            data=(p/"a.ipa").read_bytes()
            with zipfile.ZipFile(p/"outer.zip","w") as z:
                z.writestr("NULL-unsigned.ipa",data)
                z.writestr("SHA256SUMS.txt",hashlib.sha256(data).hexdigest()+"  NULL-unsigned.ipa")
                z.writestr("../malicious","never extracted")
            digest,info=unpack_artifact(p/"outer.zip",DEFAULT_CATALOG["apps"][0],p/"out.ipa")
            self.assertEqual(digest,hashlib.sha256(data).hexdigest())
            self.assertFalse((p.parent/"malicious").exists())
    def test_bad_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);create_ipa(p/"a.ipa")
            with zipfile.ZipFile(p/"outer.zip","w") as z:
                z.write(p/"a.ipa","NULL-unsigned.ipa")
                z.writestr("SHA256SUMS.txt","0"*64+"  NULL-unsigned.ipa")
            with self.assertRaises(VaultError): unpack_artifact(p/"outer.zip",DEFAULT_CATALOG["apps"][0],p/"out.ipa")
    def test_limit(self):
        with self.assertRaises(VaultError): copy_limited(io.BytesIO(b"abc"),io.BytesIO(),maximum=2)
    def test_redirect_does_not_leak_token(self):
        req=urllib.request.Request("https://api.github.com/test",headers={"Authorization":"Bearer TEST"})
        redirect=SafeRedirect().redirect_request(req,None,302,"",{},"https://objects.githubusercontent.com/item")
        self.assertIsNone(redirect.get_header("Authorization"))
        with self.assertRaises(VaultError):
            SafeRedirect().redirect_request(req,None,302,"",{},"https://attacker.example/item")
    def test_token_not_persisted(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/"state",p/"files");v.set_token("test-secret")
            self.assertNotIn("test-secret",json.dumps(v.all()))
            self.assertEqual(list((p/"state").iterdir()),[])

if __name__=="__main__": unittest.main()
