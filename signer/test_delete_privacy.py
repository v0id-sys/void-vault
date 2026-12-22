import pathlib
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(pathlib.Path("dist/V0ID.ONLINE/app")))
from baristore import app, auto_update, device_delete as d, http, log, private_library as lib, web
from baristore.pairing import identity

BID = "test.managed.app.ABC1234567"

class DeleteTests(unittest.TestCase):
    def setUp(self):
        self.file = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())) / "managed.ipa"
        self.enterContext(patch.dict("os.environ", BARISTORE_HOME=str(self.file.parent)))
        self.file.write_bytes(b"test")
        self.phone = Obj(properties={"UniqueDeviceID": "mine"}, udid="mine", close=MagicMock())
        self.a = MagicMock(lock=threading.RLock(), session=None, i={"device_apps":[{"bundle_id":BID}]})
        self.a.device.return_value = self.phone
        self.a.mobile_data.return_value = True
        def mock(obj, key, result=None):
            return self.enterContext(patch.object(obj, key, return_value=result))
        self.record = mock(d.flow, "load_record", Obj(peer=Obj(udid="mine")))
        self.override = mock(d.session, "override_endpoint", False)
        mock(d.session, "looped", True)
        self.wifi = mock(d.netinfo, "wifi_joined", False)
        self.cell = mock(d.netinfo, "cellular_up", True)
        self.entry = d.install.Installed(bundle_id=BID, original_id="test.managed.app", ipa_path=str(self.file))
        self.registry = mock(d.install, "installed", [self.entry])
        self.save = mock(d.install, "save_installed")
        self.probe = mock(d.services, "developer_mode", True)
        self.conn = MagicMock()
        self.conn.request.side_effect = AssertionError("No separate lookup required")
        self.conn.recv.side_effect = [{"Status":"Uninstalling"}, {"Status":"Complete"}]
        mock(d.services.ServiceConn, "open", self.conn)
        self.remove = self.enterContext(patch.object(d.services, "uninstall", wraps=d.services.uninstall))

    def delete(self):
        return app.App.delete_app(self.a, BID)

    def test_wifi(self):
        self.wifi.return_value = True
        self.delete()
        self.a.device.assert_called_once_with(airplane=True, force=True)
        self.a.mobile_data.assert_not_called()
        self.remove.assert_called_once_with(self.phone, BID)

    def test_cellular_live(self):
        self.a.session = self.phone
        self.a.device.side_effect = lambda **kw: app.App.device(self.a, **kw)
        self.a.session_lock = threading.Lock()
        self.a.check_route.side_effect = lambda *args: app.App.check_route(self.a, *args)
        self.a.i["setup"] = {}
        self.delete()
        self.a.wait_for.assert_not_called()
        self.a._open_session.assert_not_called()
        self.remove.assert_called_once_with(self.phone, BID)
        self.save.assert_called_once_with([])
        self.assertFalse(self.file.exists())
        self.assertEqual(self.a.i["device_apps"], [])
        self.conn.request.assert_not_called()
        self.conn.send.assert_called_once_with({"Command":"Uninstall","ApplicationIdentifier":BID})
        self.assertEqual(self.conn.recv.call_count,2)
        self.conn.close.assert_called_once()

    def test_new_tunnel_on_cellular_through_actual_route(self):
        self.assertEqual(d.session.route(), d.session.NO_WIFI)
        self.assertIsNone(d.session.route(airplane=True, force=True))
        a = app.App(reading=True)
        with patch.object(a, "_open_session", return_value=self.phone) as connect, patch.object(a, "wait_for") as prompt:
            a.delete_app(BID)
            connect.assert_called_once()
            prompt.assert_not_called()
        self.remove.assert_called_once_with(self.phone, BID)

    def test_unknown_wifi_then_cellular(self):
        self.wifi.return_value = None
        self.delete()
        self.a.device.assert_called_once_with(airplane=True,force=True)
        self.a.wait_for.assert_not_called()

    def test_cellular_prompt_after_local_refusal(self):
        self.a.device.side_effect = [d.session.NoRoute(d.session.OFF_WIFI),self.phone]
        self.delete()
        self.a.wait_for.assert_called_once()
        self.a.vpn_back.assert_called_once()
        self.remove.assert_called_once_with(self.phone, BID)

    def test_refusal_after_airplane_mode(self):
        self.a.device.side_effect = d.session.NoRoute(d.session.NO_ROUTE)
        with self.assertRaisesRegex(app.TaskError, "Nothing was deleted"):
            self.delete()
        self.assertEqual(self.a.device.call_count, 2)
        self.remove.assert_not_called()

    def test_stale_tunnel(self):
        a = app.App(reading=True)
        a.session = self.phone
        self.probe.side_effect = [OSError(), True]
        with patch.object(a, "_open_session", return_value=self.phone) as connect:
            a.delete_app(BID)
            connect.assert_called_once()
        self.phone.close.assert_called_once()
        self.remove.assert_called_once_with(self.phone, BID)

    def test_offline(self):
        self.cell.return_value = False
        self.delete()
        self.a.wait_vpn.assert_called_once()
        self.a.device.assert_called_once_with(airplane=True, force=True)

    def test_refuse_unsafe(self):
        with self.assertRaises(app.TaskError): d.remove(self.a, "unmanaged")
        self.phone.properties["UniqueDeviceID"] = "other"
        with self.assertRaises(app.TaskError): self.delete()
        self.phone.properties.clear()
        with self.assertRaises(app.TaskError): self.delete()
        self.record.return_value = None
        with self.assertRaises(app.TaskError): self.delete()
        self.override.return_value = True
        with self.assertRaises(app.TaskError): self.delete()
        self.conn.request.assert_not_called()
        self.remove.assert_not_called()
        self.save.assert_not_called()
        self.assertTrue(self.file.exists())

    def test_missing_app_and_cancel(self):
        self.a.session = self.phone
        self.a.check_cancel.side_effect = [None, None, app.Cancelled()]
        with self.assertRaises(app.Cancelled): self.delete()
        self.a.check_cancel.side_effect = None
        self.registry.side_effect = [[self.entry], []]
        with self.assertRaises(app.TaskError): self.delete()
        self.remove.assert_not_called()
        self.save.assert_not_called()

    def test_replaced_entry_or_wrong_identifier(self):
        with self.assertRaises(app.TaskError): d.remove(self.a, self.entry.original_id)
        self.registry.side_effect = [[self.entry], [self.entry.copy(ipa_path="changed.ipa")]]
        with self.assertRaises(app.TaskError): self.delete()
        self.conn.send.assert_not_called()
        self.save.assert_not_called()

    def test_explicit_ios_failure_retains_entry(self):
        self.conn.recv.side_effect = [{"Error":"ApplicationNotFound"}]
        with self.assertRaises(d.services.ServiceError): self.delete()
        self.conn.send.assert_called_once_with({"Command":"Uninstall","ApplicationIdentifier":BID})
        self.conn.close.assert_called_once()
        self.save.assert_not_called()
        self.assertTrue(self.file.exists())

    def test_connection_loss_no_replay(self):
        self.conn.recv.side_effect = OSError()
        with self.assertRaises(OSError): self.delete()
        self.remove.assert_called_once()
        self.save.assert_not_called()
        self.assertTrue(self.file.exists())

    def test_explicit_confirmation(self):
        r = {"action":"delete", "bundle_id":BID}
        self.assertFalse(web.action(self.a, r, None)["ok"])
        self.a.spawn.assert_not_called()
        self.assertTrue(web.action(self.a, dict(r, confirmed=True), None)["ok"])
        _, retry, job, renew = self.a.spawn.call_args.args
        self.assertFalse(renew)
        self.assertEqual(retry, {"action":"delete"})
        job(self.a)
        self.a.delete_app.assert_called_once_with(BID)

class PrivacyTests(unittest.TestCase):
    def test_alias(self):
        record = identity.PairingRecord(identity.HostIdentity.generate(), identity.Peer(udid="device-id", name="private-name"))
        data = record.to_xml()
        self.assertNotIn(b"private-name",data)
        peer = identity.PairingRecord.from_bytes(data).peer
        self.assertEqual((peer.name,peer.udid), ("Linux","device-id"))

    def test_no_log_or_cross_site(self):
        log.line("confidential")
        self.assertEqual(log.recent(), [])
        h = MagicMock(headers={"Origin":"https://outside.example","Host":"localhost:8000"})
        web.Handler.do_POST(h)
        h._send.assert_called_once_with(403)
        h._route.assert_not_called()

    def test_no_http_or_cross_origin_credentials(self):
        client = http.Client()
        with patch.object(client, "_send") as send:
            with self.assertRaises(http.HttpError): client.request("GET","http://outside.example")
            send.assert_not_called()
            send.return_value.status = 307
            send.return_value.headers = {"Location":"https://elsewhere.example/"}
            with self.assertRaises(http.HttpError): client.request("POST","https://original.example",body=b"private")
            send.assert_called_once()

    def test_pause_and_manual_sync(self):
        root = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        v = lib.discovery.Library(root/"github", root/"builds")
        self.enterContext(patch.object(lib, "library", return_value=v))
        self.enterContext(patch.object(lib.state, "home", return_value=str(root)))
        self.enterContext(patch.object(lib.state, "path", side_effect=lambda n:str(root/n)))
        self.assertTrue(lib.request(None, {"action":"set_pause","paused":True})["paused"])
        with patch.object(auto_update,"fetch_releases") as fetch, patch.object(v,"sync") as sync:
            self.assertEqual(auto_update.check(root),"paused")
            fetch.assert_not_called()
            lib.request(None, {"action":"sync","automatic":True})
            sync.assert_not_called()
            lib.request(None, {"action":"sync"})
            sync.assert_called_once()
            self.assertFalse(lib.request(None, {"action":"set_pause","paused":False})["paused"])
            lib.request(None, {"action":"sync","automatic":True})
            self.assertEqual(sync.call_count,2)
