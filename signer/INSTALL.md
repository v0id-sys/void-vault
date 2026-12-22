# V0ID.ONLINE — private on-device signer (preview)

**Built for iPhone 14 Pro Max running iOS 27.3, with a-Shell mini. Device validation remains pending.** 
No installed BariStore application is needed. Signing and local iPhone pairing code is bundled at a fixed, MIT-licensed upstream revision; the private catalogue, brand, state and launcher are separate.

## Install (no PC)
1. Download the private GitHub release **v0id-update.zip** in Safari while signed in to GitHub.
2. In iOS Files → Downloads, tap the ZIP to extract the **v0id update** folder. Move that entire folder into **On My iPhone → a-Shell mini** (not the raw ZIP, and not an IPA).
3. Open a-Shell mini and run `python3 "$HOME/Documents/v0id update/install.py"`, then `voidonline`.
4. Initial setup: connect the V0ID loopback profile in Clash Mi (or an existing LocalDevVPN). This is not an anonymity VPN. **Cellular-only:** choose Continue with cellular, then Use my previous local pairing if you previously paired this iPhone in the same a-Shell app, or choose your own RemotePairing .plist. The app asks for Airplane Mode and verifies the existing trust before saving it. Then turn Airplane Mode off to use 5G. A new trust record cannot be created with the current pairing engine over cellular alone. With Wi-Fi, use the usual Developer Mode pairing flow.
5. Use your own Apple developer account or import an authorized .p12 and matching .mobileprovision valid for your device. No certificate or Apple credential is included. An Apple login uses Apple and an anisette provider; select a trusted provider in the sign-in screen if needed. Keys and pairing information stay in the app's local directory; protect your device and backups.

## Home Screen
Options → Shortcuts → Add to Home Screen, or in Shortcuts create an a-Shell mini Execute Command action with `voidonline`, Open app = Yes, and optionally Set VPN = Connect before it. Name the Shortcut V0ID.ONLINE and Add to Home Screen. Choose V0ID-Icon.png in Files (or save to Photos if needed). This is an icon opening the local app, not a separately signed native IPA.
An optional locally generated Web Clip profile V0ID-Home.mobileconfig contains only a removable icon pointing to ashellmini://voidonline. Inspect it in Settings before installing; if Web Clips do not work on your iOS build, use Shortcuts.

## Private GitHub access
Open the dashboard's GitHub access panel. Create a fine-grained token on github.com → Settings → Developer settings → Personal access tokens → Fine-grained tokens. Select only v0id-sys/void-vault, null-browser, Quill and ipaios; read-only Contents and Actions permissions. Enter the token only on your iPhone in V0ID.ONLINE. By default it is memory-only. For automatic updates, explicitly select Remember token on this iPhone. The token is stored in a protected local file (not Keychain; protect your phone and backups), never uploaded to the repository. Disconnect removes the saved token. Never send a token or signing password in chat.
Your actual NULL iOS build is included: choose Browse your apps (during setup) or the Library tab, tap Install on NULL, and review the app and select your authorized signing identity. No GitHub token is required for the bundled IPA. The catalogue is already configured with your other available builds. Check builds, Download & review, then select your valid signing identity. Local IPA import uses the Files picker. Windows builds can be downloaded but not run on iOS. Builds with expired Actions artifacts need a fresh CI run.

## JIT and limits
JIT is for compatible, development-signed apps with appropriate debugging entitlements on your paired device. From My Apps, choose an app and its JIT action. On iOS 27 the debugging session may need a-Shell running in the background for the app's lifetime.
Free Apple accounts are limited to 3 installed apps per device and 7-day provisioning; larger authorized device distribution requires the appropriate Apple membership/profile. Airplane Mode does not bypass signatures, revocation or restrictions. No stolen, leaked or unauthorized certificates; no unlimited guarantee.

## Updates
On the initial connection page, choose **Automatic updates** (also available under Cellular setup / Private updates). Enter a fine-grained token scoped to the private void-vault repository with read-only Contents access, then select Enable automatic updates. The token is verified and saved only on this iPhone. For the other build catalogues, additionally select your other private repositories and read-only Actions access. Never send the token in chat or put it into your shell history.

After this one-time setup, every run of `voidonline` checks GitHub over your current connection, including mobile data, prints your local build and update status, and installs a newer completed, checksum-verified release before launching if your old app session is closed. Each push to main triggers the private release workflow; allow it to finish before relaunching. If you have an active session, the shell checks for updates but defers replacement until it is closed. If the network, access or verification fails, it opens the existing build. The .void-online directory preserves signing and pairing data. Manual fallback: download/extract v0id-update.zip, force-close a-Shell, then run the install.py command above. Older builds can use Cellular setup → Configure automatic updates, with Remember token selected.
