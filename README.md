# V0ID.ONLINE

iPhone app library, IPA signing, trusted device pairing, refresh and JIT preview for v0id-sys.

**Already installed?** Close the current session, run `voidonline` once and open the library. On subsequent launches enter `v0` to check GitHub and open Vault. If another command already uses that name, keep using `voidonline`.

**Install on iPhone** [One-command installation](signer/INSTALL.md) · [Copy the shell command](signer/BOOTSTRAP-COMMAND.txt) · [Releases](https://github.com/v0id-sys/void-vault/releases).

- One-command verified public release installation over Wi-Fi or cellular, with no GitHub token. Optional read-only private access can be configured in Settings.
- Original black/crimson, mobile-first app library, with featured NULL and ARES, search, local IPA imports, signing review and device settings.
- Discovers authorized v0id-sys repositories, IPA release assets, tracked IPA files and Actions build archives. Public discovery checks at launch and every fifteen minutes while foregrounded; optional private access provides authenticated Actions archive discovery.
- Automatic application update checking at every fresh launch; keeps local pairing and signing settings.
- Guided per-device pairing with support for importing your own existing trusted record over cellular. Fresh pairing still requires Wi-Fi with this engine. No shared pairing record, certificate or password is included.
- Signing requires your own valid Apple developer identity or explicitly authorized certificate and matching profile. JIT is for compatible development-signed apps only.
- **Install NULL** always checks for the newest published Tor IPA before signing review. Vault updates the local bundle automatically on launch and every five minutes while active. GitHub also checks twice an hour for a new browser release to include in the ZIP. No old relay build is offered.
- **Install ARES** on Home rechecks the newest published developer IPA, verifies its SHA-256, version and iPhone bundle, and opens the same signing review as NULL. Its cache checks automatically on launch and every five minutes while active. No separate IPA download or GitHub login; Steam login and commercial game execution remain in development.
- Optional Home Screen icon; local app interface runs through a-Shell mini, not a standalone native signer IPA.

The preview is not yet verified on a physical iPhone. It does not bypass iOS code signing, trusted pairing, registration or revocation. No default remote app sources, upstream updates or remote modules.

## Deletion and privacy

In My Apps, open a managed app, choose Delete app, and confirm. Deleting removes that app and its local data. Connect the loopback VPN. With Wi-Fi off, the signer tries an existing or new trusted session while cellular remains enabled. If iOS refuses the connection, follow the Airplane Mode prompt and reconnect the VPN. A stale pairing or changed device service can still require Wi-Fi to restore trust. Deletion checks the paired device and selected bundle locally. It is never retried automatically. Check the Home Screen if the connection is lost. New pairing still requires Wi-Fi. No phone has been tested in this preview.

Linux is the device nickname in the interface and on new device registrations. Existing Apple registrations remain unchanged. Device identity, pairing keys and provisioning data remain genuine. The signer retains setup, downloads, managed app records and optional private access on the device. It disables its activity log, removes its old log and device inventory on startup, and avoids saving dashboard navigation and state snapshots. These measures cannot guarantee memory erasure. The OS may retain copies.

Open Automatic updates and choose Pause automatic checks to stop future GitHub startup checks and periodic scans. Manual sync and downloads still work. Resume and relaunch to get new updates. GitHub, signing services and network providers may observe connection information and requests sent to them.

## Build

The signing engine lives in `engine/`. The fork was imported from our verified build 26 (original revision `2d7c10062bd03201439ece5b0ff2d84882d84435`). Its MIT license is in `engine/LICENSE`. The packaged Python directory retains its legacy name for existing updaters. The workflow builds the local source, runs local catalogue, bootstrap, discovery, update and package tests, then publishes verified release ZIPs. Upstream attribution is included. No device credentials are used in CI. The prior catalogue-only preview is documented in [LEGACY-VAULT.md](LEGACY-VAULT.md).
