"""Compile the actual ownership code with counting FFI stubs before building."""
from pathlib import Path
import subprocess, tempfile

swift = Path("StikDebug/Device/JITEnableContext.swift").read_text()
start = swift.index("    private final class ConnectionOwner")
end = swift.index("    private let tunnelLock",start)
assert swift.count("activeOwner = owner") == 1
assert 'hostname == "StikDebugDebug" || hostname == "StikDebugHeartbeat"' in swift
assert 'tunnelConfiguration == configuration && tunnelAttempt == nil' in swift
assert 'let network = ConnectionDiagnostics.networkConditions(), !network.wifi' in swift
script = """
var freed:[Int] = []
func rsd_handshake_free(_ p: OpaquePointer) { freed.append(Int(bitPattern:p)) }
func adapter_free(_ p: OpaquePointer) { freed.append(Int(bitPattern:p)) }
final class Fixture {
""" + swift[start:end] + """
    func exercise() {
        let a = OpaquePointer(bitPattern:1)!, h = OpaquePointer(bitPattern:2)!
        activeOwner = ConnectionOwner(adapter:a, handshake:h)
        var debug = TunnelHandles(adapter:a,handshake:h,owner:activeOwner)
        var beat = debug
        activeOwner = nil
        debug.free()
        precondition(freed.isEmpty)
        beat.free()
        beat.free()
        precondition(freed == [2,1])
        var fresh = TunnelHandles(adapter:a,handshake:h)
        fresh.free()
        precondition(freed == [2,1,2,1])
    }
}
Fixture().exercise()
"""
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/"TunnelOwnership.swift"
    f.write_text(script)
    subprocess.run(["xcrun","swift","-swift-version","5",str(f)],check=True)

import plistlib
info=plistlib.loads(Path("StikDebug/Info.plist").read_bytes())
assert [row["CFBundleURLSchemes"] for row in info["CFBundleURLTypes"]] == [["stikmobile"]]
tabs=Path("StikDebug/Views/MainTabView.swift").read_text()
home=Path("StikDebug/Views/HomeView.swift").read_text()
assert 'if url.scheme?.lowercased() == "stikmobile" || confirmExternalJITRequests' in home
request = "import Foundation\nimport CryptoKit\n" + tabs[tabs.index("enum MobileRequest {"):tabs.index("@MainActor final class MobileInbox")] + """
let known = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
func link(_ scheme: String, _ host: String, _ data: Data, pid: String = "1234") -> URL {
    var c = URLComponents()
    c.scheme = scheme
    c.host = host
    c.queryItems = [URLQueryItem(name:"bundle-id",value:"io.v0idsys.play"),
                    URLQueryItem(name:"pid",value:pid),
                    URLQueryItem(name:"script-data",value:data.base64EncodedString())]
    return c.url!
}
precondition(MobileRequest.accepts(link("stikmobile","enable-jit",known)))
precondition(!MobileRequest.accepts(link("stikmobile","enable-jit",known,pid:"0")))
precondition(!MobileRequest.accepts(link("stikdebug","enable-jit",known)))
precondition(!MobileRequest.accepts(link("stikmobile","kill-process",known)))
precondition(!MobileRequest.accepts(link("stikmobile","enable-jit",Data([0]))))
precondition(!MobileRequest.accepts(URL(string:"stikmobile://enable-jit")!))
print("ARES request validation passed")
"""
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/"Receiver.swift"
    f.write_text(request)
    subprocess.run(["xcrun","swift","-swift-version","5",str(f),"../fixture/app/Madeira/madeira-jit.js"],check=True)
