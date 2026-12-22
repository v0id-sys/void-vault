"""Exercise the UI's action and state endpoints with the genuine packaged IPA fixture."""
import hashlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path("dist/V0ID.ONLINE/app")))
from baristore import app, null_release as n, web
from ipa_fixture import fixture


class NullDownloads(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, BARISTORE_HOME=str(self.home)))
        self.data = fixture("7","0.3.2",False)
        self.enterContext(patch.object(n,"SEED",self.home/"noseed"))
        self.asset = {"name": n.ASSET, "size": len(self.data), "state": "uploaded",
                      "digest": "sha256:" + hashlib.sha256(self.data).hexdigest()}
        self.release = {"tag_name": "null-ios-build-10-2", "assets": [
            dict(self.asset, name="NULL-resign-ready.ipa"), self.asset]}
        self.gh = MagicMock()
        self.gh.json.return_value = [dict(self.release,tag_name="null-ios-build-9-3"),
                                     dict(self.release,tag_name="null-ios-build-12-1",draft=True),
                                     self.release,dict(self.release,tag_name="null-ios-build-10-1")]
        self.gh.opener.open.return_value = io.BytesIO(self.data)
        self.factory = self.enterContext(patch.object(n.github, "GitHub", return_value=self.gh))
        self.enterContext(patch.object(app.netinfo, "wifi_joined", return_value=False))
        self.enterContext(patch.object(app.netinfo, "cellular_up", return_value=True))
        self.app = app.App()

    def test_release_order_and_missing_asset(self):
        self.assertEqual(n.newest(self.gh.json.return_value)[0], self.release["tag_name"])
        self.release["assets"].pop()
        with self.assertRaises(app.TaskError): n.newest(self.gh.json.return_value)

    def test_mismatch_removes_partial(self):
        self.asset["digest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(app.TaskError, "checksum"): n.fetch(self.app)
        self.assertIsNone(self.app.i["added"])
        self.assertEqual(list((self.home/"ipas").iterdir()), [])

    def test_cancel(self):
        with patch.object(self.app,"progress",side_effect=app.Cancelled()):
            with self.assertRaises(app.Cancelled): n.fetch(self.app)
        self.assertEqual(list((self.home/"ipas").iterdir()), [])

    def test_missing_interface_names_do_not_block_https(self):
        action = {"action":"ipa_fetch", "source":"null_latest"}
        with patch.object(app.netinfo,"cellular_up",return_value=False), \
             patch.object(self.app,"wait_for") as prompt:
            self.assertTrue(web.action(self.app, action, None)["ok"])
            deadline = time.monotonic()+4
            while self.app.busy() and time.monotonic()<deadline: time.sleep(0.02)
            prompt.assert_not_called()
        self.assertEqual(self.app.i["added"]["bundle_id"],n.BUNDLE)

    def test_live_download_while_polling(self):
        gate, waiting = threading.Event(), threading.Event()
        def slow_open(request, timeout):
            waiting.set()
            if not gate.wait(6): raise TimeoutError()
            return io.BytesIO(self.data)
        self.gh.opener.open.side_effect = slow_open
        server = web.Web(self.app,0,"test-key",lambda:None)
        server.start()
        server.port = server.server.server_port
        self.addCleanup(server.stop)
        self.addCleanup(gate.set)
        def call(action=None):
            conn = HTTPConnection("127.0.0.1",server.port,timeout=2)
            try:
                if action:
                    conn.request("POST","/test-key/api/action",json.dumps(action),
                                 {"Content-Type":"application/json","Origin":f"http://127.0.0.1:{server.port}"})
                else: conn.request("GET","/test-key/api/state")
                response = conn.getresponse()
                self.assertEqual(response.status,200)
                return json.loads(response.read())
            finally:
                conn.close()
        action = {"action":"ipa_fetch","source":"null_latest"}
        self.assertTrue(call(action)["ok"])
        self.assertTrue(waiting.wait(3), call()["task"])
        for _ in range(3):
            task = call()["task"]
            self.assertEqual(task["action"],"ipa_fetch")
            self.assertFalse(task["done"])
        self.assertFalse(call(action)["ok"])
        gate.set()
        deadline = time.monotonic()+4
        while self.app.busy() and time.monotonic()<deadline: time.sleep(0.02)
        state = call()
        self.assertTrue(state["task"]["done"], state["task"])
        self.assertFalse(state["task"]["error"], state["task"])
        self.assertEqual(state["added"]["bundle_id"], n.BUNDLE)
        self.assertEqual(Path(state["added"]["path"]).read_bytes(), self.data)
        self.factory.assert_called_once_with("")
        url = self.gh.opener.open.call_args.args[0].full_url
        self.assertTrue(url.endswith("/null-ios-build-10-2/NULL-unsigned.ipa"))
        self.assertFalse(list((self.home/"ipas").glob("*.partial")))

    def test_automatic_sync_does_not_stage_or_redownload(self):
        n.start()
        deadline=time.monotonic()+4
        while n.status()["updating"] and time.monotonic()<deadline: time.sleep(0.02)
        self.assertEqual(n.status()["notice"],"")
        self.assertEqual(n.current()[1].read_bytes(),self.data)
        self.assertIsNone(self.app.i["added"])
        n.fetch(self.app)
        self.assertEqual(self.gh.opener.open.call_count,1)
        self.assertEqual(Path(self.app.i["added"]["path"]).read_bytes(),self.data)

    def test_legacy_and_corrupt_releases_never_replace_current(self):
        initial=n.refresh()
        self.gh.json.return_value=[dict(self.release,tag_name="null-ios-build-11-1")]
        self.gh.opener.open.return_value=io.BytesIO(self.data)
        with self.assertRaisesRegex(n.null_bundle.Invalid,"Tor build"): n.refresh()
        self.assertEqual(n.current(),initial)
        self.gh.opener.open.return_value=io.BytesIO(b"partial")
        with self.assertRaisesRegex(n.null_bundle.Invalid,"checksum"): n.refresh()
        self.assertEqual(n.current(),initial)
        self.assertFalse(list(n.root().glob("*.partial")))
        self.gh.json.return_value=[dict(self.release,tag_name="null-ios-build-6-1")]
        with self.assertRaises(n.null_bundle.Invalid): n.refresh()

    def test_new_tor_release_survives_older_seed(self):
        old=n.refresh()
        fresh=fixture()
        self.gh.json.return_value=[dict(self.release,tag_name="null-ios-build-11-1",
            assets=[dict(self.asset,size=len(fresh),digest="sha256:"+hashlib.sha256(fresh).hexdigest())])]
        self.gh.opener.open.return_value=io.BytesIO(fresh)
        with patch.object(n,"root",return_value=self.home/"new"),patch.object(n,"SEED",old[1].parent):
            rec,path=n.refresh()
            self.assertEqual(path.read_bytes(),fresh)
            self.assertEqual(n.current()[0]["tag"],"null-ios-build-11-1")
            self.assertEqual(rec["version"],"0.3.3")
            self.gh.json.return_value=[self.release]
            with self.assertRaisesRegex(n.null_bundle.Invalid,"Downgrade"): n.refresh()

    def test_paused_update_never_fetches(self):
        (self.home/n.auto_update.PAUSE_NAME).write_text("1")
        n.start()
        self.factory.assert_not_called()
