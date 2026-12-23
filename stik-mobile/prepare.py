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
info["CFBundleURLTypes"] = [{
    "CFBundleTypeRole":"Editor",
    "CFBundleURLName":"app.v0id.stikmobile.ares",
    "CFBundleURLSchemes":["stikmobile"]
}]
p.write_bytes(plistlib.dumps(info, sort_keys=False))
change("StikDebug.xcodeproj/project.xcproj", '"CURRENT_PROJECT_VERSION": "1"', '"CURRENT_PROJECT_VERSION": "2"')
change(settings, 'Text("StikDebug").font(.title2.weight(.semibold))','Text("Stik Mobile").font(.title2.weight(.semibold))')
change("StikDebug/Support/DeviceConnectionStatusView.swift", 'isStandalone ? "stikdebug" : "livecontainer"', 'isStandalone ? "stikmobile" : "livecontainer"')
tabs = "StikDebug/Views/MainTabView.swift"
home = "StikDebug/Views/HomeView.swift"
change(tabs, "struct MainTabView: View {", '''import CryptoKit

// ARES uses the unmodified Madeira resource from fbad430410b4075192166172447c859714726de9.
// Restrict the new scheme to this integration and require user confirmation on every request.
enum MobileRequest {
    static let expectedScript = "71887a1c6dc7549f0d3cef0272a42e8fa4c6678bac556a3eb2b4f24baa58b0e1"
    static func accepts(_ url: URL) -> Bool {
        guard url.absoluteString.utf8.count < 65536,
              let parts = URLComponents(url: url, resolvingAgainstBaseURL: false),
              parts.scheme?.lowercased() == "stikmobile", parts.host == "enable-jit",
              parts.user == nil, parts.password == nil, parts.port == nil,
              parts.fragment == nil, parts.path.isEmpty,
              let items = parts.queryItems, items.count == 3,
              let bundle = items.first(where: { $0.name == "bundle-id" })?.value,
              !bundle.isEmpty, bundle.utf8.count <= 255,
              bundle.allSatisfy({ $0.isASCII && ($0.isLetter || $0.isNumber || ".-_".contains($0)) }),
              let pidText = items.first(where: { $0.name == "pid" })?.value,
              let pid = Int32(pidText), pid > 0,
              let encoded = items.first(where: { $0.name == "script-data" })?.value,
              let data = Data(base64Encoded: encoded) else { return false }
        let digest = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
        return digest == expectedScript
    }
}

@MainActor final class MobileInbox: ObservableObject {
    static let shared = MobileInbox()
    @Published var incoming: URL?
}

struct MainTabView: View {''')
change(tabs, "    private func handleURL(_ url: URL) {", '''    private func handleURL(_ url: URL) {
        if url.scheme?.lowercased() == "stikmobile" {
            guard url.host?.lowercased() == "enable-jit" else { return }
            guard MobileRequest.accepts(url) else {
                showAlert(title: "Unsupported request", message: "Start Enable JIT from ARES 1.1.2 with the matching script.", showOk: true)
                return
            }
            detachedFeature = nil
            selection = AppFeature.home.id
            MobileInbox.shared.incoming = url
            return
        }''')
change(home, "struct HomeView: View {", '''struct HomeView: View {
    @ObservedObject private var mobileInbox = MobileInbox.shared''')
change(home, '''        .onOpenURL { url in
            handleExternalURL(url)
        }''', '''        .onChange(of: mobileInbox.incoming, initial: true) { _, value in
            guard let value, mobileInbox.incoming == value else { return }
            mobileInbox.incoming = nil
            guard pendingExternalURLAction == nil else { return }
            handleExternalURL(value)
        }
        .onOpenURL { url in
            if url.scheme?.lowercased() != "stikmobile" { handleExternalURL(url) }
        }''')
change(home, "            if confirmExternalJITRequests {", '''            if url.scheme?.lowercased() == "stikmobile" || confirmExternalJITRequests {''')
