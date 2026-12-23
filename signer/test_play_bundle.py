import hashlib
import io
import pathlib
import plistlib
import tempfile
import unittest
import zipfile
from unittest.mock import Mock
from signer import play_bundle as p
from vault import inspect_ipa, VaultError

def fixture(version="1.0.0", bundle=p.BUNDLE, platform="iPhoneOS", cpu=bytes.fromhex("cffaedfe0c000001"), helper=False):
    out = io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        z.writestr("Payload/Madeira.app/Info.plist",plistlib.dumps({
            "CFBundleIdentifier":bundle,"CFBundleExecutable":"Madeira",
            "CFBundlePackageType":"APPL","CFBundleDisplayName":"ARES",
            "CFBundleVersion":"2","CFBundleShortVersionString":version,
            "CFBundleSupportedPlatforms":[platform],"MinimumOSVersion":"17.0"}))
        z.writestr("Payload/Madeira.app/Madeira",cpu+b"fixture")
        for resource in ("prefix-template.tar.gz","arm64ec-windows/xtajit64.dll","x86_64-vcruntime/vcruntime140.dll"):
            z.writestr("Payload/Madeira.app/"+resource,b"fixture")
        if helper:
            h = "Payload/Madeira.app/PlugIns/MadeiraJITHelper.appex/"
            z.writestr(h+"Info.plist",plistlib.dumps({"CFBundleIdentifier": p.BUNDLE+".jithelper","CFBundleExecutable":"MadeiraJITHelper"}))
            z.writestr(h+"MadeiraJITHelper",bytes.fromhex("cffaedfe0c000001")+b"fixture")
    return out.getvalue()

def release(data, rid=10, tag="ares-build-1-1", version="1.0.0"):
    return {"id":rid,"tag_name":tag,"prerelease":True,"draft":False,"assets":[{
        "name":f"Ares-{version}.ipa","state":"uploaded","size":len(data),
        "digest":"sha256:"+hashlib.sha256(data).hexdigest()}]}

class PlayBundleTest(unittest.TestCase):
    def test_latest_preview_not_draft_or_unrelated(self):
        data=fixture()
        first=release(data)
        second=release(data,11,"ares-build-2-1")
        draft=dict(release(data,12),draft=True)
        unrelated=dict(release(data,13),tag_name="dev-aaaaaaa")
        self.assertEqual(p.newest([second,first,draft,unrelated])[:3],(11,"ares-build-2-1","Ares-1.0.0.ipa"))
        with self.assertRaises(p.Invalid): p.newest([first,dict(second,assets=[])])
        with self.assertRaises(p.Invalid): p.newest([])

    def test_install_check_download_cache_and_downgrade(self):
        data=fixture()
        gh=Mock()
        gh.json.return_value=[release(data)]
        gh.opener.open.side_effect=lambda *a,**k: io.BytesIO(data)
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            rec, file=p.refresh(gh,inspect_ipa,root)
            self.assertEqual(file.read_bytes(),data)
            self.assertEqual(rec["bundle"],p.BUNDLE)
            self.assertEqual(p.current(root),(rec,file))
            gh.json.assert_called_once_with("/repos/v0id-sys/v0id-play/releases?per_page=100")
            self.assertEqual(gh.opener.open.call_args.args[0].full_url,"https://github.com/v0id-sys/v0id-play/releases/download/ares-build-1-1/Ares-1.0.0.ipa")
            self.assertEqual(p.refresh(gh,inspect_ipa,root),(rec,file))
            self.assertEqual(gh.opener.open.call_count,1)
            gh.json.return_value=[release(data,9,"ares-build-2-1")]
            with self.assertRaises(p.Invalid): p.refresh(gh,inspect_ipa,root)
            self.assertEqual(p.current(root),(rec,file))
            # Newest malformed release must not silently fall back to the saved release.
            gh.json.return_value=[release(data),dict(release(data,11),assets=[])]
            with self.assertRaises(p.Invalid): p.refresh(gh,inspect_ipa,root)

    def test_new_phone_only_helper_is_required(self):
        with tempfile.TemporaryDirectory() as d:
            file=pathlib.Path(d)/"ares.ipa"
            file.write_bytes(fixture(version="1.1.0", helper=True))
            self.assertEqual(p.inspect(file,"Ares-1.1.0.ipa",inspect_ipa)["version"],"1.1.0")
            file.write_bytes(fixture(version="1.1.0"))
            with self.assertRaises(p.Invalid): p.inspect(file,"Ares-1.1.0.ipa",inspect_ipa)
            file.write_bytes(fixture(version="1.0.0", helper=True))
            with self.assertRaises(p.Invalid): p.inspect(file,"Ares-1.0.0.ipa",inspect_ipa)

    def test_bad_package_not_cached(self):
        good=fixture()
        cases=[(good,good[:-1]),(fixture(bundle="other.bundle"),None),
               (fixture(platform="iPhoneSimulator"),None),(fixture(version="1.0.1"),None),
               (fixture(cpu=bytes.fromhex("cffaedfe07000001")),None)]
        for expected,actual in cases:
            with self.subTest(expected=hashlib.sha256(expected).hexdigest()), tempfile.TemporaryDirectory() as d:
                gh=Mock()
                gh.opener.open.return_value=io.BytesIO(expected if actual is None else actual)
                root=pathlib.Path(d)
                with self.assertRaises((ValueError, VaultError)): p.refresh(gh,inspect_ipa,root,releases=[release(expected)])
                self.assertFalse((root/"Ares.json").exists())
                self.assertEqual(list(root.iterdir()),[])

if __name__ == "__main__": unittest.main()

