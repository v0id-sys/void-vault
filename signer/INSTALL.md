# V0ID.ONLINE — private on-device signer (preview)

**Built for iPhone 14 Pro Max running iOS 27.3, with a-Shell mini. Device validation remains pending.** 
No installed BariStore application is needed. Signing and local iPhone pairing code is bundled at a fixed, MIT-licensed upstream revision; the private catalogue, brand, state and launcher are separate.

## Install (no PC; mobile data supported)

1. Install **a-Shell mini** (or a-Shell) from the App Store. Turn on cellular access for it when using mobile data.
2. On your own GitHub account, create a **fine-grained personal access token** for the private repository owner v0id-sys. Select the repositories you are authorized to read. For automatic discovery of all future private repositories, select all repositories (only if you want this access); grant **Contents: Read-only** and **Actions: Read-only**. Metadata read access is implicit. Do not paste the token into chat, a URL or a shell command.
3. In a-Shell mini, paste the following single command. It requests the token with terminal echo disabled, checks the bootstrap SHA-256, downloads a verified private release, installs it, stores the read-only token in the app's private directory and opens V0ID.ONLINE.

```sh
python3 -c 'import getpass,warnings,http.client,json,base64,hashlib,sys; warnings.simplefilter("error",getpass.GetPassWarning); t=getpass.getpass("GitHub read-only token (hidden): ").strip(); c=http.client.HTTPSConnection("api.github.com",timeout=30); c.request("GET","/repos/v0id-sys/void-vault/contents/signer/bootstrap.py",headers={"Authorization":"Bearer "+t,"User-Agent":"V0ID-Bootstrap","Accept":"application/vnd.github+json"}); r=c.getresponse(); r.status==200 or sys.exit("GitHub access denied"); b=base64.b64decode(json.loads(r.read(65536))["content"]); hashlib.sha256(b).hexdigest()=="aab2170af05e7d5b7e4c5e45633e94f5a1ea05cb6aa58b255ad490fdce425445" or sys.exit("Bootstrap checksum mismatch; use the current command"); exec(compile(b,"<v0id-bootstrap>","exec"),{"__name__":"__main__","BOOTSTRAP_TOKEN":t,"BOOTSTRAP_LAUNCH":True})'
```

The bootstrap uses HTTPS and GitHub's authenticated release API; it does not need Wi-Fi. If the shell cannot hide password input, the command stops instead of echoing your token. Use the manual fallback below in that case. The token is never displayed in the main app, included in shell history, or sent to a CDN. This package remains private; users must have their own authorized GitHub access.

4. The first UI guides every user through **their own device trust** and signing identity. Enable Developer Mode when prompted, and connect a supported loopback VPN (Clash Mi or a compatible existing profile). **Already paired:** use the cellular setup to verify and reuse your own same-iPhone pairing or import your own RemotePairing plist; Airplane Mode may be needed briefly for verification, then turn it off to continue on 5G. **Never paired:** the local pairing engine requires Wi-Fi once; there is no shared trusted record or guaranteed cellular-only first pairing. Do not reuse another device's pairing keys.
5. Sign in with your own Apple developer account or import your authorized .p12 and matching .mobileprovision valid for your device. Apple sign-in uses Apple and a trusted anisette provider. No credentials or certificates are bundled.

### Manual fallback

Open [private releases](https://github.com/v0id-sys/void-vault/releases) while signed in; download **v0id-update.zip**, extract it in Files, and move the entire **v0id update** folder into **On My iPhone → a-Shell mini**. In a-Shell mini run:

```sh
python3 "$HOME/Documents/v0id update/install.py"
voidonline
```

Connect GitHub once in Settings using the masked token field. After that, release update checks and IPA discovery run automatically.

### Clean-install testing without destroying trust

Close V0ID.ONLINE and a-Shell's running session before testing. Back up any pairing, signing identity and data that you need. To reset the app's local state without irreversibly deleting it, use these commands in a-Shell:

```sh
mv "$HOME/Documents/.void-online" "$HOME/Documents/.void-online.backup"
rm -f "$HOME/Documents/bin/voidonline"
```

Choose a unique backup name if the destination already exists. Do not delete your only pairing record or certificate. Re-run the bootstrap to exercise the new-user setup. Existing same-device trust can be imported when appropriate.

## Home Screen
Options → Shortcuts → Add to Home Screen, or in Shortcuts create an a-Shell mini Execute Command action with `voidonline`, Open app = Yes, and optionally Set VPN = Connect before it. Name the Shortcut V0ID.ONLINE and Add to Home Screen. Choose V0ID-Icon.png in Files (or save to Photos if needed). This is an icon opening the local app, not a separately signed native IPA.
An optional locally generated Web Clip profile V0ID-Home.mobileconfig contains only a removable icon pointing to ashellmini://voidonline. Inspect it in Settings before installing; if Web Clips do not work on your iOS build, use Shortcuts.

## Private GitHub library

The home dashboard displays a bundled NULL build, discovered iPhone packages and local imports without revealing the token. The first launch and every three minutes while the UI is foregrounded, V0ID.ONLINE checks the authorized repositories owned by v0id-sys. It discovers direct `.ipa` release assets and tracked repository files on scanned branches. Actions artifacts with iOS/IPA-like names appear as candidates; other Actions archives appear under Other build archives, and are inspected on demand. GitHub does not expose individual files inside arbitrary Actions ZIPs in artifact metadata, so those packages cannot be identified as IPAs without downloading the archive. When an archive contains multiple IPAs, choose one to review. Expired artifacts need a fresh build.

The scanner bounds API pagination and branch count, marks partial scans, and caches the last catalogue. It uses no GitHub credential in the dashboard or URLs. New private repositories must be included in the token's repository access. Disconnect in Settings clears the saved token and cached discoveries. Downloaded files remain on your phone. GitHub release digests and immutable Git blob hashes are verified where available, and IPA bundle/architecture validation and explicit signing review happen before installation. Git LFS pointer files should be published as release assets instead.

NULL (bundled v0.2.1) is always available offline. New releases from null-browser automatically appear after sync; the latest build can be selected instead of the bundled one. NULL requires a trusted HTTPS CONNECT proxy configured by the user; no proxy or credentials are supplied.

## JIT and limits
JIT is for compatible, development-signed apps with appropriate debugging entitlements on your paired device. From My Apps, choose an app and its JIT action. On iOS 27 the debugging session may need a-Shell running in the background for the app's lifetime.
Free Apple accounts are limited to 3 installed apps per device and 7-day provisioning; larger authorized device distribution requires the appropriate Apple membership/profile. Airplane Mode does not bypass signatures, revocation or restrictions. No stolen, leaked or unauthorized certificates; no unlimited guarantee.

## Updates

The bootstrap enables automatic updates immediately. Every fresh normal launch of `voidonline` checks the private repository for a more recent checksum-verified release **before** opening the UI. The launcher keeps pairing and signing preferences intact and defers replacing a running app session. If the check fails, it opens the installed build. The GitHub library also refreshes when first opened, after connection, and periodically while foregrounded; iOS suspension prevents guaranteed background refresh or instantaneous push delivery.

Every successful main-branch signer build publishes a private release. Allow the Actions workflow to finish before testing a new version. Manual installation remains supported using the verified release ZIP.

This is a local app interface running through a-Shell rather than a standalone signed native IPA. The physical iPhone installation, mobile data pairing and signing flows still need device testing.
