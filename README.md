# V0ID Vault

Your private app library for iPhone. A single-file Python application with its own mobile interface, designed for a-Shell or a-Shell mini on iOS 27, and ordinary Python on Windows/macOS/Linux. No new app slot, no public hosting, no analytics, no dependency installation.

## Install once
1. Download **vault.py** from the [private Releases page](https://github.com/v0id-sys/void-vault/releases). Sign in to GitHub if asked.
2. In iOS Files, move the downloaded file to **On My iPhone → a-Shell mini** (or **a-Shell**, if that is where BariStore lives).
3. In the same a-Shell app, run:

       python3 ~/Documents/vault.py

   The local mobile UI opens in a-Shell's own browser. If it does not, use the printed local address with the internalbrowser command.
4. Create a GitHub **fine-grained personal access token** at https://github.com/settings/personal-access-tokens/new. Resource owner: v0id-sys. Select only these repositories: **void-vault** and **null-browser**. Repository permissions: **Contents: Read-only**, **Actions: Read-only**. Choose a limited expiration. GitHub may include read-only Metadata automatically.
5. Enter the token directly in Vault. Do not paste it in ChatGPT or commit it to a repository. Vault holds it in memory until you disconnect or stop Vault; it does not save the token in a file, URL, logs, or browser storage.
6. Select **Check for updates**. NULL's iPhone and Windows builds are already linked. Download your IPA.
7. In BariStore, choose Add IPA from Files and locate **On My iPhone → a-Shell mini → VoidVault** (or a-Shell, depending on your installation). Select the downloaded IPA and approve the normal signing/install prompts with your account or valid certificate. The Open BariStore button attempts to open the local a-Shell command, but you can always run baristore yourself.

This is a standalone **catalog and verified download client**, not a reimplementation of Apple's signing protocols. It deliberately uses your existing BariStore for device installation and refresh. BariStore's required loopback VPN may be needed when it signs/installs; it is not required to browse the Vault catalog or use NULL afterward. Keep a-Shell foregrounded while a download runs.

## Publishing builds
- For a project with GitHub Actions: upload its IPA as an Actions artifact and put its repository, branch, artifact name, IPA filename, and original bundle ID into catalog.json. Add its repo to your read-only token. Every **Check for updates** finds the newest available artifact. You do not need to rebuild Vault.
- For manually uploaded IPAs: use the [private releases page](https://github.com/v0id-sys/void-vault/releases) and upload the .ipa as a release asset (not the automatic source ZIP). Add a catalog entry using releaseAsset instead of artifact and branch. The asset filename must match package. Use a new release/tag for each version, with a consistent asset filename. Vault fetches the newest published stable release containing that asset.
- **Import IPA** in Vault is local-only, accepts a file from Files, and puts it into the library after checking its bundle metadata. This does not upload it to GitHub.
- Only upload apps you own or have permission to distribute. Keep the repositories private and never include Apple certificates, Apple account data, pairing files or tokens.

### Example for future private release

    {
      "id": "my-app",
      "name": "My App",
      "description": "Personal iOS app.",
      "platform": "iOS",
      "repo": "v0id-sys/void-vault",
      "releaseAsset": "MyApp.ipa",
      "package": "MyApp.ipa",
      "bundle": "personal.myapp"
    }

Download status distinguishes an update from a previously saved package. It cannot see which apps your phone actually has installed, so it never labels a saved package "installed". GitHub build artifacts may expire; rebuild them or publish IPA release assets for durable storage. Windows artifacts remain ZIPs because they may contain supporting DLLs; download and transfer to your PC.

## Security boundaries
- Local listener is bound to loopback with a random per-run URL, same-origin controls, and no remote assets. It is not reachable from your LAN.
- Source repos must belong to v0id-sys. GitHub credentials are only sent to the official HTTPS API and stripped from CDN redirects.
- Artifact digest and size are checked when supplied; IPA SHA-256 from the package is checked when provided. IPA structure and original bundle ID are checked before saving. ZIP members are streamed to fixed filenames, not broadly extracted. An unsigned IPA still needs signing; a valid structure/hash is **not an independent security audit**.
- Imported files are local and do not leave your device. GitHub receives private build and catalog requests; Apple/BariStore handle signing separately.
- This implementation is not tested on a real iPhone. Desktop unit tests and localhost smoke tests do not prove a-Shell WebView or file-picker compatibility.

## Develop
Python 3.10+ standard library only.

    python3 -m unittest -v test_vault.py
    python3 vault.py

Use --data, --files, or --no-open for controlled test sessions.

V0ID Vault is original source intended for your private use; it integrates with BariStore through its existing user-driven import workflow, not by copying its interface or accessing its signing secrets.
