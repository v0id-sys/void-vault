# V0ID.ONLINE

Private, on-device iPhone app library, IPA signing, device pairing, refresh and JIT preview for v0id-sys.

**Start here:** [Installation guide](signer/INSTALL.md) · [Private releases](https://github.com/v0id-sys/void-vault/releases).

The release workflow packages a complete MIT-licensed local signing engine from a pinned upstream commit, together with a distinct V0ID.ONLINE dashboard, isolated credentials, local IPA importer and private GitHub build catalogue. No installation of BariStore is required. Cellular setup can explicitly import and verify a pre-existing same-device pairing; fresh pairing still needs Wi-Fi. Black/crimson interface and opt-in private-release checking at each fresh launch. a-Shell mini and a loopback VPN are required for this architecture. The build is not yet verified on a physical iPhone.

- Local signing with the user's Apple developer account or a personally owned/explicitly authorized PKCS#12 and matching provisioning profile.
- Bundled NULL iOS browser (v0.2.1, trusted HTTPS relay required): tap Install to review the IPA and choose an authorized signing identity, without a separate download or GitHub token.
- Private GitHub Actions/Release package catalog: NULL iOS and Windows, V0ID Sign Rust, V0ID Sign and V0ID iOS. Checksums and bundle validation before the IPA review.
- On-device pairing and JIT for compatible development-signed apps; no promise of arbitrary JIT or unlimited installs.
- Home Screen Shortcut or removable icon-only Web Clip.
- No bundled third-party private keys. No automatic upstream updates, default third-party app sources or remote modules. Apple ID sign-in still needs Apple and a trusted anisette provider; GitHub access needs a read-only token entered on-device.
- The preview does not evade Apple code signing, device registration, or certificate revocation.

The prior catalogue-only preview is documented in [LEGACY-VAULT.md](LEGACY-VAULT.md); it is not the new signer and does not satisfy the independent-signing requirement. `vault.py` is retained as the tested catalogue backend source; its old UI is excluded from the V0ID.ONLINE package.

## Build

The private workflow `.github/workflows/signer.yml` checks out upstream commit `2d7c10062bd03201439ece5b0ff2d84882d84435`, runs tests, assembles the release, checks Python and JS syntax and ZIP contents, then publishes v0id-update.zip (extracts to the folder `v0id update`), the backward-compatible V0ID.ONLINE.zip auto-update asset and SHA-256 file to this private repository. Upstream attribution and MIT license are included in the package. No device credentials are required or used in CI.
