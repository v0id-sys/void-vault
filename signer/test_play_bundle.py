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

def fixture(version="0.2.0", bundle=p.BUNDLE, platform="iPhoneOS", cpu=bytes.fromhex("cffaedfe0c000001")):
    out = io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        z.writestr("Payload/v0idPlay.app/Info.plist",plistlib.dumps({
            "CFBundleIdentifier":bundle,"CFBundleExecutable":"v0idPlay",
            "CFBundlePackageType":"APPL","CFBundleDisplayName":"v0id Play",
            "CFBundleVersion":"2","CFBundleShortVersionString":version,
            "CFBundleSupportedPlatforms":[platform],"MinimumOSVersion":"17.0"}))
        z.writestr("Payload/v0idPlay.app/v0idPlay",cpu+b"fixture")
    return out.getvalue()

def release(data, rid=10, tag="dev-aaaaaaa", version="0.2.0"):
    return {"id":rid,"tag_name":tag,"prerelease":True,"draft":False,"assets":[{
        "name":f"v0idPlay-{version}.ipa","state":"uploaded","size":len(data),
        "digest":"sha256:"+hashlib.sha256(data).hexdigest()}]}

class PlayBundleTest(unittest.TestCase):
    def test_latest_preview_not_draft_or_unrelated(self):
        data=fixture()
        first=release(data)
        second=release(data,11,"dev-bbbbbbb")
        draft=dict(release(data,12),draft=True)
        unrelated=dict(release(data,13),tag_name="other")
        self.assertEqual(p.newest([second,first,draft,unrelated])[:3],(11,"dev-bbbbbbb","v0idPlay-0.2.0.ipa"))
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
            self.assertEqual(gh.opener.open.call_args.args[0].full_url,"https://github.com/v0id-sys/v0id-play/releases/download/dev-aaaaaaa/v0idPlay-0.2.0.ipa")
            self.assertEqual(p.refresh(gh,inspect_ipa,root),(rec,file))
            self.assertEqual(gh.opener.open.call_count,1)
            gh.json.return_value=[release(data,9,"dev-bbbbbbb")]
            with self.assertRaises(p.Invalid): p.refresh(gh,inspect_ipa,root)
            self.assertEqual(p.current(root),(rec,file))
            # Newest malformed release must not silently fall back to the saved release.
            gh.json.return_value=[release(data),dict(release(data,11),assets=[])]
            with self.assertRaises(p.Invalid): p.refresh(gh,inspect_ipa,root)

    def test_bad_package_not_cached(self):
        good=fixture()
        cases=[(good,good[:-1]),(fixture(bundle="other.bundle"),None),
               (fixture(platform="iPhoneSimulator"),None),(fixture(version="0.3.0"),None),
               (fixture(cpu=bytes.fromhex("cffaedfe07000001")),None)]
        for expected,actual in cases:
            with self.subTest(expected=hashlib.sha256(expected).hexdigest()), tempfile.TemporaryDirectory() as d:
                gh=Mock()
                gh.opener.open.return_value=io.BytesIO(expected if actual is None else actual)
                root=pathlib.Path(d)
                with self.assertRaises((ValueError, VaultError)): p.refresh(gh,inspect_ipa,root,releases=[release(expected)])
                self.assertFalse((root/"Play.json").exists())
                self.assertEqual(list(root.iterdir()),[])

if __name__ == "__main__": unittest.main()
