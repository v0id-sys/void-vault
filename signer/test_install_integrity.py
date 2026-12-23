import datetime, json, os, sys, tempfile, unittest, plistlib, io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path("dist/V0ID.ONLINE/app")))
from baristore import install, app, github_catalog, play_release, release_index
from baristore.device import services
from test_play_bundle import fixture, release

class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.p=dict(TeamIdentifier=["TEAM"], DeveloperCertificates=[b"leaf"], ProvisionedDevices=["aa-bb"],
                    ExpirationDate=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)+datetime.timedelta(days=1),
                    Entitlements={"application-identifier":"TEAM.test"})
    def check(self,p):
        return install.profile_problem(p,"TEAM","test",b"leaf","AABB")
    def test_valid(self):
        self.assertFalse(self.check(self.p))
    def test_invalid(self):
        for key in list(self.p):
            with self.subTest(key=key):
                self.assertTrue(self.check({k:v for k,v in self.p.items() if k!=key}))
        self.assertTrue(self.check(dict(self.p,Entitlements={"application-identifier":"TEAM.other"})))
        self.assertTrue(self.check(dict(self.p,ExpirationDate=datetime.datetime(2020,1,1))))
    @patch.object(install.time,"sleep")
    def test_retry_only_stale_profile(self,sleep):
        portal=Mock()
        good=plistlib.dumps(self.p)
        bad=plistlib.dumps(dict(self.p,DeveloperCertificates=[b"other"]))
        portal.profile.side_effect=[bad,good]
        self.assertEqual(install.development_profile(portal,"TEAM",SimpleNamespace(identifier="test"),b"leaf","AABB"),good)
        self.assertEqual(portal.profile.call_count,2)
        portal.profile.side_effect=[bad]*3
        with self.assertRaisesRegex(install.InstallError,"signing certificate"):
            install.development_profile(portal,"TEAM",SimpleNamespace(identifier="test"),b"leaf","AABB")
        portal.revoke.assert_not_called()
    def test_certificate_date(self):
        with self.assertRaisesRegex(install.InstallError,"expired"):
            install.check_identity(SimpleNamespace(not_before=1,not_after=2))
    def test_nested_error(self):
        msg=services.installation_error({"Error":"ApplicationVerificationFailed","Details":{"reason":"0xE8008015"}})
        self.assertIn("provisioning profile",msg)
        self.assertIn("0xe8008015",msg)
        self.assertIn("entitlement",services.installation_error({"Error":"error","ErrorCode":0xe8008016}))
    def test_ares_fallback(self):
        data=fixture(version="1.1.0",helper=True)
        ref=release(data,version="1.1.0")
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,BARISTORE_HOME=d), \
             patch.object(release_index,"INDEX",Path(d)/"index"), patch.object(github_catalog,"GitHub") as factory:
            session=app.App()
            release_index.INDEX.write_text(json.dumps({play_release.play_bundle.REPO:ref}))
            factory.return_value.json.side_effect=github_catalog.VaultError("GitHub 403: rate limit")
            factory.return_value.opener.open.return_value=io.BytesIO(data)
            self.assertEqual(play_release.fetch(session),"ARES 1.1.0")
            self.assertEqual(Path(session.i["added"]["path"]).read_bytes(),data)
            factory.return_value.json.side_effect=None
            factory.return_value.json.return_value=[dict(ref,assets=[])]
            with self.assertRaisesRegex(app.TaskError,"unique"):
                play_release.fetch(session)
            factory.return_value.opener.open.assert_called_once()
    def test_ares_corrupt_fallback(self):
        data=fixture(version="1.1.0",helper=True)
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,BARISTORE_HOME=d), \
             patch.object(release_index,"INDEX",Path(d)/"index"), patch.object(github_catalog,"GitHub") as factory:
            session=app.App()
            release_index.INDEX.write_text(json.dumps({play_release.play_bundle.REPO:release(data,version="1.1.0")}))
            factory.return_value.json.side_effect=TimeoutError()
            factory.return_value.opener.open.return_value=io.BytesIO(b"x"+data[1:])
            with self.assertRaisesRegex(app.TaskError,"checksum"):
                play_release.fetch(session)
            self.assertIsNone(session.i["added"])
