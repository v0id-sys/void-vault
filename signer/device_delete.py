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


def managed_entry(bundle_id):
    """The local registry holds the actual signed ID, including any team suffix."""
    from .app import TaskError
    matches = [e for e in install.installed() if e.bundle_id == bundle_id]
    if not bundle_id or len(matches) != 1:
        raise TaskError("Select one app managed by V0ID.ONLINE.")
    return matches[0]


def remove(app, bundle_id):
    from .app import TaskError
    before = managed_entry(bundle_id)
    current = verified_session(app)
    # Connection prompts may take time. Recheck the exact entry rather than
    # relying on a separate Lookup response or enumerating unrelated apps.
    selected = managed_entry(bundle_id)
    if (selected.ipa_path, selected.cert_serial, selected.original_id) != (
            before.ipa_path, before.cert_serial, before.original_id):
        raise TaskError("The selected app changed. Open My Apps and confirm again.")
    app.step("Deleting the selected app")
    app.check_cancel()
    # Only the installation service's Complete response permits registry cleanup.
    # A disconnected response may follow a successful uninstall. Never replay.
    services.uninstall(current, selected.bundle_id)
    with app.lock:
        app.i["device_apps"] = [a for a in app.i.get("device_apps") or []
                                if a.get("bundle_id") != bundle_id]
        app.i["app_ids"] = None
