"""Apply privacy and same-device uninstall changes to the pinned upstream tree."""
def apply(engine, replace):
    app = engine / "app.py"
    web = engine / "web.py"
    page = engine / "page"
    replace(app, '''        s = self.device()
        self.step("Deleting")
        services.uninstall(s, bundle_id)''', '''        from . import device_delete
        device_delete.remove(self, bundle_id)''')
    replace(app, '''        try:
            self.load_device_apps()
        except Exception:
            pass
        with self.lock:
            self.i["app_ids"] = None
        return "Deleted. Its App IDs stay reserved until they expire and can be reused."''',
            '''        return "Deleted from this iPhone. The App IDs remain reserved until expiry."''')
    replace(web, '            return started("Deleting %s" % _s(r, "name"), lambda a: a.delete_app(bid))',
        '''            if r.get("confirmed") is not True or not bid:
                return {"ok": False, "message": "Confirm the selected app in My Apps."}
            return started("Deleting app", lambda a: a.delete_app(bid), retry={"action": "delete"}, renew=False)''')
    replace(page/"mine.js", 'It is removed from this device with its data.',
            'This deletes the app and its data from this iPhone. Keep the loopback VPN connected. Cellular can stay on unless the device asks for Airplane Mode.')
    replace(page/"mine.js", 'act("delete", { bundle_id: id, name })',
            'act("delete", { bundle_id: id, confirmed: true })')
    replace(app, '                        again = retry', '                        again = None if asked.get("action") == "delete" else retry')
    replace(app, '                self.busy_lock.release()\n\n        threading.Thread(target=run',
            '                self.task_request.clear()\n                self.busy_lock.release()\n\n        threading.Thread(target=run')
    # Keep no activity journal, debug ring, or restart copy of a task request.
    (engine/"log.py").write_text('''"""Activity logging is disabled, including the in-memory log."""
def line(text):
    pass

def recent():
    return []
''')
    replace(app, 'state.write_private(path, json.dumps({"title": title, "retry": retry}))',
            'state.write_private(path, json.dumps({"title": "Local task", "retry": None}))')
    replace(app, '"retry": saved.get("retry")}', '"retry": None}')
    replace(app, '    title = saved.get("title") if isinstance(saved, dict) else None',
            '    title = "Local task" if isinstance(saved, dict) else None')
    replace(app, '            switch.recover()', '''            switch.recover()
            for legacy in ("baristore.log", "device-apps.json"):
                try:
                    os.unlink(state.path(legacy))
                except OSError:
                    pass''')
    replace(app, '"device_apps": saved_device_apps()', '"device_apps": []')
    start = app.read_text().index("        # Kept for the next start: off Wi-Fi")
    end = app.read_text().index("    def place_pairing(", start)
    replace(app, app.read_text()[start:end], "\n")
    replace(engine/"state.py", 'def read_json(target, keep=True):','def read_json(target, keep=False):')
    replace(engine/"apple"/"portal.py", '{"deviceNumber": udid, "name": name}',
            '{"deviceNumber": udid, "name": "Linux"}')
    replace(app, """                name = s.properties.get("DeviceName")
                if isinstance(name, str) and name:
                    self.i["setup"]["device_name"] = name""", '                self.i["setup"]["device_name"] = "Linux"')
    replace(app, 'self.step("Paired with %s" % value)', 'self.step("Paired with Linux")')
    replace(app, 'return "Paired with %s." % record.peer.name', 'return "Paired with Linux."')
    replace(app, 'return "Paired with %s, but not connected yet. %s" % (record.peer.name, e)', 'return "Paired with Linux, but not connected yet."')
    replace(engine/"pairing"/"identity.py", '"peer_name": self.peer.name', '"peer_name": "Linux"')
    replace(engine/"pairing"/"identity.py", 'text("peer_name")', '"Linux"')
    replace(app, 'device_name=record.peer.name', 'device_name="Linux"', 2)
    replace(web, '        if name == "log":\n            return ok(doctor.report(app, False))\n        if name == "checks":\n            return ok(doctor.report(app, True))',
            '''        if name in ("log", "checks"):
            return ok("Activity logging and diagnostic reports are disabled.")''')
    # Local UI uses inline event handlers, local API calls and a local media stream for PiP.
    replace(web, '            self.send_header("Cache-Control", cache)', '''            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")''')
    replace(web, '    def do_POST(self):\n        r = self._route()', '''    def do_POST(self):
        origin = self.headers.get("Origin")
        if (origin is not None and origin != "http://" + (self.headers.get("Host") or "")) or self.headers.get("Sec-Fetch-Site") == "cross-site":
            return self._send(403)
        r = self._route()''')
    # External downloads use HTTPS and never replay a sensitive payload across origins.
    replace(engine/"device"/"jit.py", 'http://gs.apple.com/TSS/', 'https://gs.apple.com/TSS/')
    replace(engine/"http.py", '''            if u.scheme not in ("http", "https") or not u.hostname:
                raise HttpError("not a web address: %s" % url[:80])''', '''            if not u.hostname or u.username is not None or u.password is not None or (
                    u.scheme != "https" and not (u.scheme == "http" and u.hostname in ("127.0.0.1", "::1"))):
                raise HttpError("A secure HTTPS address is required.")''')
    replace(engine/"http.py", '''                    # Another site, or the same one without TLS, is not given what was meant for this one.
                    headers.pairs = [(k, v) for k, v in headers.pairs
                                     if k.lower() not in ("authorization", "cookie", "proxy-authorization")]''',
            '''                    if to.scheme != "https" or body is not None or method not in ("GET", "HEAD"):
                        raise HttpError("Blocked an unsafe redirect.")
                    headers.pairs = [(k, v) for k, v in headers.pairs
                                     if k.lower() in ("accept", "accept-encoding", "user-agent", "range")]''')
    # Avoid storing app lists, credentials or page navigation in browser session storage.
    for filename, start, end, body in (
        ("nav.js", "function saveNav() {", "let restored = null;", """function saveNav() {
  try { sessionStorage.removeItem("nav"); } catch (e) {}
}
function restoreNav() { saveNav(); }
"""),
        ("boot.js", "function keepLast() {", "/** The same each time the page comes", """function keepLast() {
  try { sessionStorage.removeItem("last"); } catch (e) {}
}
function readLast() { keepLast(); return null; }
""")):
        path = page/filename
        data = path.read_text()
        i = data.index(start)
        j = data.index(end, i)
        replace(path, data[i:j], body)
    replace(page/"setup.js",'  actShown("login", { email, password });','  $("#password").value = "";\n  actShown("login", { email, password });')
    replace(page/"setup.js", '  const r = await act("enterprise",', '''  const request = act("enterprise",''')
    replace(page/"setup.js", 'authorized: document.getElementById("voidCertAuth")?.checked === true });',
            '''authorized: document.getElementById("voidCertAuth")?.checked === true });
  p.pass = "";
  const field = document.getElementById("entpass");
  if (field) field.value = "";
  const r = await request;
  if (r.ok) { p.p12 = p.profile = p.p12Name = p.profileName = ""; }''')
    # No remote app icons or outside server-list checks on the dashboard.
    replace(web, '                data = icons.get(store.client(), url, size)', '''                if url.lower().startswith(("http://", "https://")): return self._send(404)
                data = icons.get(store.client(), url, size)''')
    replace(app, '            icons.prefetch([a.get("icon", "") for a in catalog], icons.ICON)', '            pass  # no remote icon prefetch')
    replace(page/"store.js", 'const seenNews = new Set((() => { try { return JSON.parse(localStorage.getItem("seen-news") || "[]"); } catch (e) { return []; } })());',
            'const seenNews = new Set();\ntry { localStorage.removeItem("seen-news"); } catch (e) {}')
    replace(page/"store.js", '  try { localStorage.setItem("seen-news", JSON.stringify([...seenNews].slice(-600))); } catch (e) {}', '')
    # CSP disallows dynamic compilation in the dashboard. Leave script handling to the separate JIT engine.
    replace(page/"options.js", '    try { new Function(text); } catch (e) { toast(t("That is not a script: {0}", e.message), true); return; }',
            '    if (!text.trim()) { toast("The script is empty.", true); return; }')
