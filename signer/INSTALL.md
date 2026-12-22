# V0ID.ONLINE — private on-device signer (preview)

**Built for iPhone 14 Pro Max running iOS 27.3, with a-Shell mini. Device validation remains pending.** 
No installed BariStore application is needed. Signing and local iPhone pairing code is bundled at a fixed, MIT-licensed upstream revision; the private catalogue, brand, state and launcher are separate.

## Install (no PC)
1. Download the private GitHub release **V0ID.ONLINE.zip** in Safari while signed in to GitHub.
2. In iOS Files → Downloads, tap the ZIP to extract the V0ID.ONLINE folder. Move that entire folder into **On My iPhone → a-Shell mini** (not the raw ZIP, and not an IPA).
3. Open a-Shell mini and run `python3 ~/Documents/V0ID.ONLINE/install.py`, then `voidonline`.
4. Initial setup: Wi-Fi and a loopback VPN (Clash Mi with V0ID-Loopback.yaml, or an existing LocalDevVPN). This is not a privacy/anonymity VPN. Enable Developer Mode and explicitly approve pairing on your own device. On cellular the engine may prompt to temporarily use Airplane Mode for the local transfer, then turn it off for iOS verification.
5. Use your own Apple developer account or import an authorized .p12 and matching .mobileprovision valid for your device. No certificate or Apple credential is included. An Apple login uses Apple and an anisette provider; select a trusted provider in the sign-in screen if needed. Keys and pairing information stay in the app's local directory; protect your device and backups.

## Home Screen
Options → Shortcuts → Add to Home Screen, or in Shortcuts create an a-Shell mini Execute Command action with `voidonline`, Open app = Yes, and optionally Set VPN = Connect before it. Name the Shortcut V0ID.ONLINE and Add to Home Screen. Choose V0ID-Icon.png in Files (or save to Photos if needed). This is an icon opening the local app, not a separately signed native IPA.
An optional locally generated Web Clip profile V0ID-Home.mobileconfig contains only a removable icon pointing to ashellmini://voidonline. Inspect it in Settings before installing; if Web Clips do not work on your iOS build, use Shortcuts.

## Private GitHub access
Open the dashboard's GitHub access panel. Create a fine-grained token on github.com → Settings → Developer settings → Personal access tokens → Fine-grained tokens. Select only v0id-sys/void-vault, null-browser, Quill and ipaios; read-only Contents and Actions permissions. Enter the token only on your iPhone in V0ID.ONLINE. It is memory-only and not uploaded to the repo. Never send a token or signing password in chat.
The catalogue is already configured with your available builds. Check builds, Download & review, then select your valid signing identity. Local IPA import uses the Files picker. Windows builds can be downloaded but not run on iOS. Builds with expired Actions artifacts need a fresh CI run.

## JIT and limits
JIT is for compatible, development-signed apps with appropriate debugging entitlements on your paired device. From My Apps, choose an app and its JIT action. On iOS 27 the debugging session may need a-Shell running in the background for the app's lifetime.
Free Apple accounts are limited to 3 installed apps per device and 7-day provisioning; larger authorized device distribution requires the appropriate Apple membership/profile. Airplane Mode does not bypass signatures, revocation or restrictions. No stolen, leaked or unauthorized certificates; no unlimited guarantee.

## Updates
Quit V0ID.ONLINE; download and extract the new private release, then run its install.py again. The separate .void-online directory preserves your signed app records and pairing. It does not install, configure, update or run BariStore. Upstream MIT notice is included.
