"""Explicit, same-device import of a previously trusted RemotePairing record."""
import base64
import os
from pathlib import Path
from . import state
from .pairing import flow, identity, netinfo
from .device import session as session_mod, services

MAX_RECORD = 64 * 1024

def read_existing():
    """Read only the specific pairing record, never passwords or Apple sessions."""
    docs = Path(state.home()).parent
    for path in (docs/".baristore"/"pairing.plist", docs/"BariStore"/"data"/"pairing.plist"):
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as f:
                data = f.read(MAX_RECORD+1)
            hint = None
            try:
                hint = int((path.parent/"device-port").read_text().strip())
                if not 49152 <= hint <= 65535 or hint == 62078: hint = None
            except (OSError, ValueError): pass
            return data, hint
    raise ValueError("No previous pairing record was found in this a-Shell installation. Choose your own exported pairing file instead.")

def parse(source, encoded):
    if source == "existing":
        data, hint = read_existing()
    elif source == "file" and isinstance(encoded, str) and len(encoded) <= MAX_RECORD*2:
        try: data = base64.b64decode(encoded, validate=True)
        except ValueError: raise ValueError("Not a valid pairing file.") from None
        hint = None
    else: raise ValueError("Select your existing pairing record.")
    if not 0 < len(data) <= MAX_RECORD:
        raise ValueError("Invalid pairing file size.")
    try:
        record = identity.PairingRecord.from_bytes(data)
        if record is None or not isinstance(record.host.identifier, str) or not record.host.identifier or len(record.host.alt_irk) != 16:
            raise ValueError()
    except Exception:
        raise ValueError("This is not a supported RemotePairing record.") from None
    return record, hint

def verify(app, record, hint=None):
    """Do not mark paired or save private keys until the local device accepts the record."""
    from .app import TaskError, WAIT_ON, _bounded
    if flow.load_record() is not None:
        raise TaskError("A pairing already exists. Reset it explicitly before importing another.")
    app.step("Checking loopback VPN")
    app.wait_vpn()
    forced = False
    if netinfo.wifi_joined() is False:
        app.on_mobile_data = True
        if netinfo.cellular_up() is not False:
            forced = app.wait_for("airplane_on", WAIT_ON, lambda: netinfo.cellular_up() is False or bool(netinfo.wifi_joined()))
        app.vpn_back()
    app.check_route(airplane=True, force=forced)
    app.check_cancel()
    app.step("Verifying your existing device trust")
    s = None
    used_hint = False
    try:
        if hint:
            try:
                s = _bounded(lambda: session_mod.Session(record, (session_mod.LOOPBACK, hint)), 45, "Saved developer port did not answer.")
                used_hint = True
            except Exception: s = None
        if s is None: s = app._open_session(record)
        actual = s.properties.get("UniqueDeviceID")
        if not isinstance(actual, str) or not actual:
            raise TaskError("Cannot verify the device identity from this connection.")
        if record.peer.udid and actual != record.peer.udid:
            raise TaskError("This record belongs to a different device.")
        dm = services.developer_mode(s)
        if dm is False:
            raise TaskError("Enable Developer Mode before using the pairing.")
        app.check_cancel()
        record.peer.udid = actual
        name = s.properties.get("DeviceName")
        if isinstance(name, str) and name: record.peer.name = name
        state.write_private(flow.record_path(), record.to_xml())
        if used_hint: state.write_private(state.path("device-port"), str(hint))
        with app.lock:
            app.i["setup"].update(paired=True, udid=actual, device_name=record.peer.name, devmode=dm, vpn=True)
        app.facts = {k:s.properties.get(k) for k in ("ProductType","OSVersion")}
    except TaskError:
        raise
    except Exception:
        raise TaskError("Existing pairing could not be verified. If your device was already paired, restart it and try again with the loopback VPN in Airplane Mode. Otherwise a new trusted pairing is required.") from None
    finally:
        if s is not None: s.close()
    if netinfo.wifi_joined() is False and netinfo.cellular_up() is False:
        app.wait_for("airplane_off", "Turn off Airplane Mode to continue with mobile data.", lambda: netinfo.cellular_up() is True or bool(netinfo.wifi_joined()))
    return "Existing device trust verified. Continue setup over cellular."
