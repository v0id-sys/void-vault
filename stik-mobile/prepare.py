"""Apply the Stik Mobile changes to the pinned StikDebug 3.4.0 source."""
from pathlib import Path
import plistlib

def change(name, old, new):
    path = Path(name)
    data = path.read_text()
    if data.count(old) != 1:
        raise ValueError(f"Unexpected upstream in {name}: {old[:60]}")
    path.write_text(data.replace(old,new))

ctx="StikDebug/Device/JITEnableContext.swift"
# A lease keeps the original adapter alive through a concurrent reconnect. It
# never holds tunnelLock across a debug callback or a main-queue handoff.
change(ctx, """    private struct TunnelHandles {
        var adapter: OpaquePointer?
        var handshake: OpaquePointer?

        mutating func free() {""", """    // Stik Mobile, 2026-12-23. Borrow only this device's authenticated tunnel.
    private final class ConnectionOwner {
        let adapter: OpaquePointer
        let handshake: OpaquePointer

        init(adapter: OpaquePointer, handshake: OpaquePointer) {
            self.adapter = adapter
            self.handshake = handshake
        }

        deinit {
            rsd_handshake_free(handshake)
            adapter_free(adapter)
        }
    }

    private struct TunnelHandles {
        var adapter: OpaquePointer?
        var handshake: OpaquePointer?
        var owner: ConnectionOwner?

        mutating func free() {
            if owner != nil {
                adapter = nil
                handshake = nil
                owner = nil
                return
            }""")
change(ctx, """    private var adapter: OpaquePointer?
    private var handshake: OpaquePointer?""", """    private var activeOwner: ConnectionOwner?
    private var adapter: OpaquePointer? { activeOwner?.adapter }
    private var handshake: OpaquePointer? { activeOwner?.handshake }""")
change(ctx, """    deinit {
        stopSyslogRelay()
        if let handshake {
            rsd_handshake_free(handshake)
        }
        if let adapter {
            adapter_free(adapter)
        }
    }""", """    deinit {
        stopSyslogRelay()
    }""")
change(ctx, """            let tunnel = try openLocalTunnel(hostname: "StikDebug", configuration: configuration)
            tunnelLock.lock()
            if let handshake { rsd_handshake_free(handshake) }
            if let adapter { adapter_free(adapter) }
            adapter = tunnel.adapter
            handshake = tunnel.handshake""", """            var tunnel = try openLocalTunnel(hostname: "StikDebug", configuration: configuration)
            guard let newAdapter = tunnel.adapter, let newHandshake = tunnel.handshake,
                  tunnel.owner == nil, configuration == .init() else {
                tunnel.free()
                throw CancellationError()
            }
            let owner = ConnectionOwner(adapter: newAdapter, handshake: newHandshake)
            tunnelLock.lock()
            activeOwner = owner""")
change(ctx, """        var retries = 0
        while true {
            guard configuration == .init() else { throw CancellationError() }""", """        guard configuration == .init() else { throw CancellationError() }
        if (hostname == "StikDebugDebug" || hostname == "StikDebugHeartbeat"),
           configuration.targetIPAddress == DeviceConnectionContext.defaultTargetIPAddress,
           let network = ConnectionDiagnostics.networkConditions(), !network.wifi {
            tunnelLock.lock()
            let owner = tunnelConfiguration == configuration && tunnelAttempt == nil ? activeOwner : nil
            tunnelLock.unlock()
            guard configuration == .init() else { throw CancellationError() }
            if let owner {
                return TunnelHandles(adapter: owner.adapter, handshake: owner.handshake, owner: owner)
            }
        }
        var retries = 0
        while true {
            guard configuration == .init() else { throw CancellationError() }""")

scene="StikDebug/App/StikDebugApp.swift"
change(scene, "            let shouldRefreshConnection = shouldAttemptTunnelReconnect", """            // Preserve an existing local session across Control Center / VPN switches.
            let manager = TunnelManager.shared
            let config = DeviceConnectionContext.Configuration()
            let reusable = manager.isConnected && manager.connectedConfiguration == config &&
                config.targetIPAddress == DeviceConnectionContext.defaultTargetIPAddress
            let shouldRefreshConnection = shouldAttemptTunnelReconnect && !reusable""")
change(scene, "            if shouldRefreshConnection || pairingFileRemoved {",
              "            if shouldAttemptTunnelReconnect || pairingFileRemoved {")
jit="StikDebug/Services/JITExecution.swift"
change(jit, "            if let error = state.error { throw error }", """            if let error = state.error {
                if configuration.targetIPAddress == DeviceConnectionContext.defaultTargetIPAddress,
                   error.localizedDescription.localizedCaseInsensitiveContains("device socket io failed") {
                    throw NSError(domain: "StikMobile", code: error.code, userInfo: [
                        NSLocalizedDescriptionKey: "The local tunnel did not open. Keep the loopback VPN on, enable Airplane Mode briefly and use Settings → Reconnect. Once connected, turn Airplane Mode off and select the app again."
                    ])
                }
                throw error
            }""")
settings="StikDebug/Views/SettingsView.swift"
change(settings, '                Section("Pairing File") {', '''                Section("Stik Mobile · Unofficial") {
                    Button("Reconnect") {
                        TunnelManager.shared.restart()
                    }
                    Text("Keep your loopback VPN on. If the first connection fails on mobile data, connect in Airplane Mode first, then return to cellular.")
                        .font(.footnote)
                    Link("Source and license", destination: URL(string: "https://github.com/v0id-sys/void-vault/tree/stik-mobile-340/stik-mobile")!)
                }
                Section("Pairing File") {''')
change("StikDebug.xcodeproj/project.xcproj", '"STIKDEBUG_BUNDLE_IDENTIFIER": "com.stik.stikdebug"', '"STIKDEBUG_BUNDLE_IDENTIFIER": "app.v0id.stikmobile"')
p=Path("StikDebug/Info.plist")
info=plistlib.loads(p.read_bytes())
info["CFBundleDisplayName"]="Stik Mobile"
# Avoid stealing the original app's URL handlers on a side-by-side install.
info.pop("CFBundleURLTypes",None)
p.write_bytes(plistlib.dumps(info, sort_keys=False))
