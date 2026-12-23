"""Options › Help › Log: one block of plain text to paste when something
fails, with the recent log; "Run checks" adds network, tunnel and Anisette
checks. Made public by `public` (the log is posted in issues): no password,
token, key or pairing record, no Apple ID, name, team, device name or UDID,
certificate name, email address, URL user, query or fragment, home or
app-container path; a public Wi-Fi or VPN address cut short. Options › Help ›
Report a problem and Request or suggestion make a GitHub issue of it
(`issue`)."""

import os
import platform
import sys
import re
import time
import urllib.parse

from . import VERSION, ashell, enterprise, install, state, store
from .apple import anisette, gsa
from .device import services, session
from .pairing import flow, netinfo


def reach(url):
    started = time.monotonic()
    try:
        r = store.client().get(url, timeout=12)
        r.read()
        return "HTTP %d in %d ms" % (r.status, (time.monotonic() - started) * 1000)
    except Exception as e:
        return "failed: %s" % e


def dns(name="github.com"):
    """Whether names are found now (issue 60): a-Shell's own lookup, in 5 s."""
    import socket
    import threading
    got = []

    def look():
        try:
            got.append("works (%s: %d addresses)" % (name, len({a[4][0] for a in socket.getaddrinfo(name, 443)})))
        except OSError as e:
            got.append("FAILS (%s: %s)" % (name, e))
    t = threading.Thread(target=look, daemon=True, name="dns")
    t.start()
    t.join(5)
    return got[0] if got else "no answer in 5 s (%s)" % name


def _versions():
    out = []
    for name in ("cryptography", "PIL"):
        try:
            module = __import__(name)
            out.append("%s %s" % (name, getattr(module, "__version__", "?")))
        except ImportError:
            # a-Shell mini has no Pillow: png.py reads the pictures BariStore must read.
            out.append("%s %s" % (name, "none (png.py)" if name == "PIL" else "MISSING"))
    return ", ".join(out)


def report(app, checks):
    return public(app, _report(app, checks))


def _report(app, checks):
    out = ["BariStore %s %s" % (VERSION, "checks" if checks else "log")]
    add = lambda k, v: out.append("%-11s %s" % (k, v))
    add("a-Shell", "%s %s" % (os.environ.get("APPNAME", "no"), os.environ.get("APPVERSION", "")) if ashell.is_ashell()
        else "no (%s)" % platform.system())
    add("device", platform.machine())
    add("Python", "%s; %s" % (sys.version.split()[0], _versions()))
    add("home", state.home())
    info = netinfo.discover()
    wifi = info.get("wifi") or {}
    add("Wi-Fi", "%s on %s" % (netinfo.shown(wifi["addr"]), wifi.get("iface")) if wifi else "not joined")
    vpn = info.get("vpn")
    add("VPN", "%s on %s" % (netinfo.shown(vpn["addr"]), vpn["iface"]) if vpn else "no tunnel seen")
    for k, v in netinfo.summary():
        add(k, v)
    add("DNS", dns())
    why = session.route()
    add("connection", "Wi-Fi and the loopback VPN" if why is None else why)
    add("device port", "%s" % (session._saved_port() or "%d (none saved)" % session.PAIRING_PORT))
    if checks and why is None:
        try:
            add("pairing svc", "%s:%d" % session.endpoint())
        except Exception as e:
            add("pairing svc", str(e))
    record = flow.load_record()
    if record:
        add("pairing", "yes, %s" % record.peer.model)
        if checks and why is None:
            try:
                s = app.device()
                add("tunnel", "ok, %d services, Developer Mode %s" % (len(s.services), services.developer_mode(s)))
                add("iOS", s.properties.get("OSVersion", "?"))
            except Exception as e:
                add("tunnel", "FAILED: %s" % e)
    else:
        add("pairing", "none yet")
    account = gsa.Account.load()
    add("Apple ID", "signed in (token fresh: %s)" % account.token_fresh() if account
        else "not signed in")
    team = state.read_text("team").splitlines()
    add("team", "%s%s" % (team[0] if team else "-", " (%s)" % team[2] if len(team) > 2 else ""))
    if checks:
        chosen = anisette.chosen()
        if not chosen:
            anisette.refresh(failed=True)
        for server in anisette.routes():
            try:
                anisette.advertised(gsa.http_client(), server)
                add("anisette", "%-32s v3 OK" % server)
            except RuntimeError as e:
                add("anisette", str(e))
        add("github", reach("https://api.github.com/repos/SideStore/SideStore/releases?per_page=1"))
    entries = install.installed()
    add("installed", "%d app(s)" % len(entries))
    for e in entries:
        out.append("  %s %s (%d h left)" % (e.name, e.version, max(e.expires - int(time.time()), 0) // 3600))
    out.append("--- last log lines ---")
    out += state.read_text("baristore.log").splitlines()[-200:]
    return "\n".join(out)


