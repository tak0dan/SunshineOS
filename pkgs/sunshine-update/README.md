# sunshine-update

This package owns `/usr/bin/sunshine-update` and installs the Evolution Engine
under `/usr/lib/sunshine/evolution-engine`:

- `src/` — Python Core (`src/engine.py`) and its declarative target/components;
- `bootstrap-rust/` — the std-only Stage A trust root, built from the vendored
  source with `cargo build --release --locked --offline` during `makepkg`;
- `docs/`, `fixtures/`, `tests/` — engine documentation, offline fixtures and
  the regression suite.

`scripts/stage-src.sh` builds `sunshine-update-src.tar.zst` from the files in
this directory; `scripts/build-repo.sh` discovers the PKGBUILD automatically and
installs `rust` in the builder container when `cargo` is missing.

`stage-a/` keeps the wrapper, polkit policy, provisioning tool, recipe and notes of the former standalone 0.9.0
package from the SunshineOS repository; it is not packaged. That package's public trust material (earlier key) stays
in the SunshineOS repository. `stage-a/engine.sha256` matches the engine as merged from
`SunshineOS_Development-Testing` commit `d0494f3`.

## Manual release steps (not automated in this repo)

The Stage A trust material is deliberately **not** committed here:

- `/etc/sunshine/trust/trust-policy.json` (pins the first root and the receipt
  signing key),
- `/var/lib/sunshine/trust/index.json` (signed index with artifact digests),
- `/usr/share/sunshine/trust/repository-root.gpg` (dedicated keyring),
- the 2026-11-20 OLD → NEW rotation record and the root-only receipt signing
  key.

Generate and sign these with the procedures in
`bootstrap-rust/README.md` and `bootstrap-rust/ROTATION.md` of the engine, then
publish the signed artifacts through the normal release pipeline. The repo
signing key and the GitHub Release upload stay manual
(`scripts/build-repo.sh` → `scripts/sign-repo.sh` → `scripts/publish.sh`, with
the key in `~/sunshineos-build/signing`).

Until that material is provisioned, `/usr/bin/sunshine-update` runs Python Core
directly (`python3 .../src/engine.py --apply`) and reports the result. When all
three Stage A files exist, the same command uses the Rust bootstrap's verified
`handoff` automatically. Partial trust material is a hard failure: the wrapper
refuses to transform the machine rather than silently skipping verification.

## Recovering from the 2026-C to 2026-D key rotation

Before a normal package update, `sunshine-update` runs the `sunshine-keyring` pre-update hook. If an older installation has
only the revoked 2026-C key and the 2026-D statement/database cannot yet be authenticated, the hook invokes
`sunshine-update --repair-current-repo-trust`. That path retrieves the public key over HTTPS, requires the full pinned
fingerprint `D529E172B85954614BE625CDA74372511A583EBA`, adds it to the local repository pins, then asks `repo-keys` to
validate the signed history and repository database. `repo-keys` imports and locally signs the accepted key into
pacman's keyring only after those signatures verify. If validation fails, the newly added local pin is removed and the
package update stops. The path never accepts a key merely because it was downloaded from the repository URL.

This recovery code must itself already be present on the machine (for example, in an ISO or a previously authenticated
`sunshine-update` package). There is no secure way for an older updater with no trusted path to authenticate a new
updater or signing key automatically; such systems need a trusted local recovery source.
