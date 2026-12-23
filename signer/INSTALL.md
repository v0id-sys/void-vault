# V0ID.ONLINE — on-device signer (preview)

**Built for iPhone 14 Pro Max running iOS 27.3, with a-Shell mini. Device validation remains pending.** 
No installed BariStore application is needed. Signing and local iPhone pairing code is bundled at a fixed, MIT-licensed upstream revision; the private catalogue, brand, state and launcher are separate.

## Quick launch

If you already have the public updater, close your session and run `voidonline` once. Open the library to install the short command. After that, run `v0` to check for new builds and launch. Both commands start the same updater. If another file already occupies `~/Documents/bin/v0`, the installer leaves it alone. Use `voidonline` in that case.

## Install over mobile data

1. Install **a-Shell mini** (or a-Shell). Enable cellular access if applicable.
2. Ensure the v0id-sys/void-vault repository is public and the latest release has finished publishing.
3. Paste this single command into the shell. It verifies the current bootstrap SHA-256 and downloads the checksum-verified public release. No GitHub login or token is needed.

```sh
python3 -c 'import urllib.request,hashlib,sys; b=urllib.request.urlopen("https://raw.githubusercontent.com/v0id-sys/void-vault/main/signer/bootstrap.py",timeout=30).read(65536); hashlib.sha256(b).hexdigest()=="324bf19ae88f5c6adb48d7249e6c93720bfeccafd6eb5ccc45fd7dacc7f99ab0" or sys.exit("Bootstrap checksum mismatch"); exec(compile(b,"<v0id-bootstrap>","exec"),{"__name__":"__main__","BOOTSTRAP_LAUNCH":True})'
```

The public mode accesses public GitHub releases and public repository IPA files. To access private repositories or authenticated Actions archives, optionally connect your own read-only credential from Settings after installing. Do not share credentials.

4. The first UI guides every user through **their own device trust** and signing identity. Enable Developer Mode when prompted, and connect a supported loopback VPN (Clash Mi or a compatible existing profile). **Already paired:** use the cellular setup to verify and reuse your own same-iPhone pairing or import your own RemotePairing plist; Airplane Mode may be needed briefly for verification, then turn it off to continue on 5G. **Never paired:** the local pairing engine requires Wi-Fi once; there is no shared trusted record or guaranteed cellular-only first pairing. Do not reuse another device's pairing keys.
5. Sign in with your own Apple developer account or import your authorized .p12 and matching .mobileprovision valid for your device. Apple sign-in uses Apple and a trusted anisette provider. No credentials or certificates are bundled.

### Manual fallback

Open [releases](https://github.com/v0id-sys/void-vault/releases) and download **v0id-update.zip**, extract it in Files, and move the entire **v0id update** folder into **On My iPhone → a-Shell mini**. In a-Shell mini run:

```sh
python3 "$HOME/Documents/v0id update/install.py"
v0
```

Public release checks and discovery run automatically; connecting GitHub is optional.

### Clean-install testing without destroying trust

Close V0ID.ONLINE and a-Shell's running session before testing. Back up any pairing, signing identity and data that you need. To reset the app's local state without irreversibly deleting it, use these commands in a-Shell:

```sh
mv "$HOME/Documents/.void-online" "$HOME/Documents/.void-online.backup"
rm -f "$HOME/Documents/bin/voidonline"
```

Choose a unique backup name if the destination already exists. Do not delete your only pairing record or certificate. Re-run the bootstrap to exercise the new-user setup. Existing same-device trust can be imported when appropriate.

## Home Screen

New Home Screen configuration profiles show **v0id**. To refresh the label use **Add to Home Screen** in the updated library and review the new icon profile in Settings. If necessary, remove only the previous Home Screen web clip for this app. Keep your developer identities and pairing records. Existing Apple-signed profiles, certificate names and developer trust entries retain the issuer's identity.

Options → Shortcuts → Add to Home Screen, or in Shortcuts create an a-Shell mini Execute Command action with `voidonline`, Open app = Yes, and optionally Set VPN = Connect before it. Name the Shortcut V0ID.ONLINE and Add to Home Screen. Choose V0ID-Icon.png in Files (or save to Photos if needed). This is an icon opening the local app, not a separately signed native IPA.
An optional locally generated Web Clip profile V0ID-Home.mobileconfig contains only a removable icon pointing to ashellmini://voidonline. Inspect it in Settings before installing; if Web Clips do not work on your iOS build, use Shortcuts.

## GitHub library

Home shows NULL, ARES and the local IPA tools. The former bottom GitHub list is available separately under Settings → Browse builds. The first launch and every fifteen minutes in public mode (three minutes with private access) while the UI is foregrounded, V0ID.ONLINE checks the authorized repositories owned by v0id-sys. It discovers direct `.ipa` release assets and tracked repository files on scanned branches. Actions artifacts with iOS/IPA-like names appear as candidates; other Actions archives appear under Other build archives, and are inspected on demand. GitHub does not expose individual files inside arbitrary Actions ZIPs in artifact metadata, so those packages cannot be identified as IPAs without downloading the archive. When an archive contains multiple IPAs, choose one to review. Expired artifacts need a fresh build.

Anonymous mode scans public releases and default-branch repository files, not Actions artifacts, which require authentication. The scanner bounds API pagination and branch count, marks partial scans, and caches the last catalogue. It uses no GitHub credential in the dashboard or URLs. New private repositories must be included in the token's repository access. Disconnect in Settings clears the saved token and cached discoveries. Downloaded files remain on your phone. GitHub release digests and immutable Git blob hashes are verified where available, and IPA bundle/architecture validation and explicit signing review happen before installation. Git LFS pointer files should be published as release assets instead.

**Install NULL** opens signing review for the newest published Tor IPA. Vault checks at startup and every five minutes in the foreground. Pausing automatic checks also pauses NULL downloads. The Install button always rechecks GitHub, including while automatic checks are paused. No signing, profile changes or installation happen in the background. If the newest release cannot be verified, review stays blocked. Keep a-Shell open on cellular during updates. The first download can take longer. Your installed copy changes only after you sign and install the refreshed IPA.

The bundle is selected by GitHub build number and attempt. Vault verifies file size, SHA-256, app identity, ARM64 package and Tor metadata. GitHub checks twice an hour for new releases and rebuilds the Vault ZIP when needed. For compatibility with the existing updater, IPAs over 17 MiB are fetched by Vault separately. No manual version choice is required.

**Install ARES** works the same way: its latest public developer preview is checked on launch, every five minutes while foregrounded, and whenever Install is pressed. The unsigned ARM64 IPA is downloaded and verified directly into your local signing review. There is no separate file download, GitHub login or old-version picker. The build includes Steam authentication and the Windows compatibility runtime, but physical-device gameplay and sign-in still need verification. ARES 1.1 keeps its embedded JIT helper, defaults to the main profile to save an App ID, and asks Apple for Memory+. The installer refuses a development profile if Memory+ or debugger attachment is unavailable.

## JIT and limits
JIT is for compatible, development-signed apps with appropriate debugging entitlements on your paired device. From My Apps, choose an app and its JIT action. On iOS 27 the debugging session may need a-Shell running in the background for the app's lifetime.
Free Apple accounts are limited to 3 installed apps per device and 7-day provisioning; larger authorized device distribution requires the appropriate Apple membership/profile. Airplane Mode does not bypass signatures, revocation or restrictions. No stolen, leaked or unauthorized certificates; no unlimited guarantee.

## Updates

The bootstrap enables automatic updates immediately, without a token in public mode. Every fresh normal launch of `v0` or `voidonline` checks the public repository for a more recent checksum-verified release **before** opening the UI. The launcher keeps pairing and signing preferences intact and defers replacing a running app session. If the check fails, it opens the installed build. The GitHub library also refreshes when first opened, after connection, and periodically while foregrounded; iOS suspension prevents guaranteed background refresh or instantaneous push delivery.

Every successful main-branch signer build publishes a private release. Allow the Actions workflow to finish before testing a new version. Manual installation remains supported using the verified release ZIP.

This is a local app interface running through a-Shell rather than a standalone signed native IPA. The physical iPhone installation, mobile data pairing and signing flows still need device testing.

