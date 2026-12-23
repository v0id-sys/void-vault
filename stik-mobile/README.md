# Stik Mobile

Unofficial iOS build of StikDebug 3.4.0, modified 23 December 2026.
Based on [StikDebug](https://github.com/StikDebug/StikDebug/tree/a70698fb4d720c8dfcbe98b444e28ebfb8fe2b36), licensed under GNU AGPL v3. The release includes the modified source tree, license and build scripts.

This build reuses the paired local connection for JIT and its heartbeat when Wi-Fi is absent. The adapter stays alive until its last borrower releases it. A foreground transition retains a connected local session with matching pairing, address and port settings. Settings includes an explicit Reconnect button. Build 2 registers only stikmobile://enable-jit for ARES 1.1.2. Use a standalone installation. The link accepts the matching bundled Madeira script, requires confirmation and leaves the original StikDebug URL schemes alone. Confirm only requests you started. The script digest checks the script contents, not the identity of the calling app.

Sign with your own identity, import your own pairing file and connect a compatible loopback VPN. Use the default local target. If a new connection fails on cellular, briefly enable Airplane Mode, check the VPN, and choose Settings → Reconnect. Restore cellular once connected, then select your app. The device must still accept the connection. A valid Developer Disk Image, Developer Mode and a debuggable target are required. No pairing files or credentials are distributed. No guarantee of an initial connection on cellular or of physical-device compatibility.

The workflow checks out the pinned upstream revision, runs prepare.py from the upstream root, then archives with Xcode 27.1. See .github/workflows/stik-mobile.yml on the build branch for commands. The source archive in the release is already patched. Do not apply the patch twice.
