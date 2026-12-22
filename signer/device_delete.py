"""Delete only a confirmed, managed app through the same iPhone's local session."""
from . import install
from .device import services, session
from .pairing import flow, netinfo


def verified_session(app):
    from .app import TaskError, _bounded
    if session.override_endpoint():
        raise TaskError("Deletion requires this iPhone's local loopback connection.")
    record = flow.load_record()
    expected = record.peer.udid if record else None
    if not expected:
        raise TaskError("Verify device pairing on this iPhone first.")
    app.check_cancel()
    if netinfo.wifi_joined() is False:
        # A previously established local tunnel can survive a network change.
        # Never open a new device connection over the carrier interface.
        current = app.session
        if current is not None and session.looped(0.6):
            try:
                _bounded(lambda: services.developer_mode(current), 5, "Local session unavailable.")
            except Exception:
                app._drop_session()
            else:
                return check_identity(current, expected)
        app.check_cancel()
        if netinfo.cellular_up() is False:
            app.on_mobile_data = True
            app.wait_vpn()
            current = app.device(airplane=True)
        elif app.mobile_data():
            current = app.airplane()
        else:
            # mobile_data returns False when the user joined Wi-Fi during the prompt.
            if netinfo.wifi_joined() is not True:
                raise TaskError("Open My Apps and confirm deletion on this iPhone.")
            current = app.device()
    else:
        current = app.device()
    return check_identity(current, expected)


def check_identity(current, expected):
    from .app import TaskError
    actual = current.properties.get("UniqueDeviceID")
    if not isinstance(actual, str) or not actual or actual != expected:
        raise TaskError("This session does not match your paired iPhone. Verify pairing again.")
    return current


def present(current, bundle_id):
    """Ask installation_proxy for this identifier only, without a full inventory."""
    conn = services.ServiceConn.open(current, services.INSTALL)
    try:
        response = conn.request({"Command": "Lookup", "ClientOptions": {
            "ApplicationType": "User", "BundleIDs": [bundle_id],
            "ReturnAttributes": ["CFBundleIdentifier"]}})
        items = response.get("LookupResult") or {}
        return (not response.get("Error") and response.get("Status") == "Complete"
                and isinstance(items, dict) and isinstance(items.get(bundle_id), dict)
                and items[bundle_id].get("CFBundleIdentifier") == bundle_id)
    finally:
        conn.close()


def remove(app, bundle_id):
    from .app import TaskError
    if not bundle_id or not any(x.bundle_id == bundle_id for x in install.installed()):
        raise TaskError("Select an app managed by V0ID.ONLINE.")
    current = verified_session(app)
    app.step("Checking the selected app")
    if not present(current, bundle_id):
        raise TaskError("Could not verify this app on your iPhone. Refresh My Apps.")
    app.step("Deleting from this iPhone")
    app.check_cancel()
    # No automatic retry. A disconnected response may follow a completed uninstall.
    services.uninstall(current, bundle_id)
    with app.lock:
        app.i["device_apps"] = [a for a in app.i.get("device_apps") or []
                                if a.get("bundle_id") != bundle_id]
        app.i["app_ids"] = None
