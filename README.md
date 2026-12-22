# V0ID.ONLINE

Private iPhone app library, IPA signing, trusted device pairing, refresh and JIT preview for v0id-sys.

**Start here:** [One-command installation](signer/INSTALL.md) · [Copy the shell command](signer/BOOTSTRAP-COMMAND.txt) · [Private releases](https://github.com/v0id-sys/void-vault/releases).

- One-command, verified private release installation over Wi-Fi or cellular in a-Shell mini. The one-time read-only credential is entered with terminal echo disabled and never appears on the library dashboard.
- Original black/crimson, mobile-first app library, with featured NULL, search, local IPA imports, signing review and device settings.
- Discovers authorized v0id-sys repositories, IPA release assets, tracked IPA files and Actions build archives. Checks at launch and every three minutes while foregrounded; archives are inspected on demand.
- Automatic application update checking at every fresh launch; keeps local pairing and signing settings.
- Guided per-device pairing with support for importing your own existing trusted record over cellular. Fresh pairing still requires Wi-Fi with this engine. No shared pairing record, certificate or password is included.
- Signing requires your own valid Apple developer identity or explicitly authorized certificate and matching profile. JIT is for compatible development-signed apps only.
- Built-in NULL iOS IPA (v0.2.1); newer browser releases appear automatically after sync. NULL's trusted relay is configured separately.
- Optional Home Screen icon; local app interface runs through a-Shell mini, not a standalone native signer IPA.

The preview is not yet verified on a physical iPhone. It does not bypass iOS code signing, trusted pairing, registration or revocation. No default remote app sources, upstream updates or remote modules.

## Build

The private workflow checks out the pinned MIT signing engine at `2d7c10062bd03201439ece5b0ff2d84882d84435`, runs local catalogue, bootstrap, discovery, update and package tests, then publishes verified release ZIPs. Upstream attribution is included. No device credentials are used in CI. The prior catalogue-only preview is documented in [LEGACY-VAULT.md](LEGACY-VAULT.md).
