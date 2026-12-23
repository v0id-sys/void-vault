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
