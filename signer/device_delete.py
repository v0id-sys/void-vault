"""Delete only a confirmed, managed app through the same iPhone's local session."""
from . import install
from .device import services, session
from .pairing import flow, netinfo


def verified_session(app):
    from .app import Cancelled, TaskError
    if session.override_endpoint():
        raise TaskError("Deletion requires this iPhone's local loopback connection.")
    record = flow.load_record()
    expected = record.peer.udid if record else None
    if not expected:
        raise TaskError("Verify device pairing on this iPhone first.")
    app.check_cancel()
    app.step("Connecting to the paired device through the loopback VPN")
    app.wait_vpn()

    def local_device():
        # force skips only the Wi-Fi interface test. App.device still checks
        # the loopback VPN, serializes session access and authenticates pairing.
        app.check_cancel()
        return app.device(airplane=True, force=True)

    try:
        current = local_device()
    except (Cancelled, session.NotPaired):
        raise
    except (session.OpenError, OSError, TaskError) as error:
        if isinstance(error, TaskError) and str(error) not in (
                session.NO_VPN, session.NO_WIFI, session.NO_WIFI_JIT, session.NO_ANSWER):
            raise
        app.check_cancel()
        if netinfo.wifi_joined() is True or netinfo.cellular_up() is False:
            raise TaskError("The paired device did not answer. Reconnect the loopback VPN and verify pairing. Nothing was deleted.") from None
        # Some iOS versions refuse a new local session while cellular is active.
        # Only retry connection setup, never an uninstall or a device mismatch.
        app.on_mobile_data = True
        app.wait_for("airplane_on",
                     "The device did not answer. Briefly enable Airplane Mode and keep the loopback VPN connected.",
                     lambda: netinfo.cellular_up() is False or netinfo.wifi_joined() is True)
        app.vpn_back()
        try:
            current = local_device()
        except (Cancelled, session.NotPaired):
            raise
        except (session.OpenError, OSError, TaskError):
            raise TaskError("The local pairing service is unavailable. Reconnect the loopback VPN and verify pairing. Nothing was deleted.") from None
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
