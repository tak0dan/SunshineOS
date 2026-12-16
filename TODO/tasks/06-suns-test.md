# Test all suns

**Owner decision:** Owner: "testing their work, installation and integrity and testing new ISO. For testing use the compression level of 1 or live boot of the filesystem with qemu."

## What

- Suns and moons: enumerate the current catalogue in `pkgs/sunshine-starmap/flavors/`; include preview Suns and each supported Sun/moon/software combination, while recording unavailable combinations separately.
- Per sun: unit suites (`pkgs/sunshine-starmap/tests/run.sh`, `test/static.sh`), unattended install in QEMU (qcow2, KVM, OVMF), boots, features from its JSON present, no failed units, `sunshine-doctor`, `pacman -Dk` / `-Qkk`, update dry run.
- Use a FAST=1 ISO (compression level 1) or boot the filesystem directly (Canopus tooling); the NixOS suns need network.

## State (2026-12-16)

- Full source suite on the current working tree: `python -m pytest -q` — 1,160 passed, 1 skipped, 246 subtests passed. The skip is the optional `sunshine-handoff` checkout integration; one upstream AnyIO deprecation warning remains.
- PQC tests: local SSH negotiated `mlkem768x25519-sha256` and authenticated; a hybrid-only client failed against a classical-only SSH server. TLS 1.3 negotiated `X25519MLKEM768`, and a hybrid-only client failed against an X25519-only TLS server. The SSH manager now rejects duplicate effective algorithms, verifies hybrid preference order, and rejects any classical fallback in `require-hybrid`. The toggle is SSH-client-only; TLS follows installed OpenSSL policy and is not changed by the package.
- Fastfetch: the Arch package now uses a CLI adapter around untouched upstream source. Alias and boundary tests passed against actual Fastfetch 2.15.0, 2.30.0, 2.45.0, 2.50.0, 2.60.0, and 2.72.0. Full-dependency package build passed upstream CTest 21/21, wrapper tests 7/7, and alias integration. Eirwen's retained C patch applies, builds, and resolves a configured alias against its pinned upstream 2.72.0; the local Nix daemon is unavailable, so its derivation and a fresh Eirwen install remain unverified.
- `tools/check-sources.sh` now requires a detached database signature from the pinned 2026-D key before reading Sunshine repository versions; positive, missing-signature, invalid-signature, and unreadable-database tests pass. Live release database signature verification passed.
- Fresh unpublished zstd 1 test ISO from pushed commit `217067f`: 5,368,082,432 bytes, SHA-256 `cdb745d6ef0ef95a673aaf61898ed0d7875c81dd15f4db40e182fc878ae0b8e9`; offline smoke suite passed 29/29.
- Targeted QEMU matrix: negative Sirius with missing password failed before disk writes as expected; encrypted UEFI Sol install reached `SUNSHINE_INSTALL_OK`. A fresh Sirius UEFI/ext4 install reached `SUNSHINE_INSTALL_OK` and passed independent target checks (`pacman -Dk`, flavor metadata, boot artifacts). The remaining six Arch Suns are running one-by-one.
- Negative QEMU checks now compare Linux block-device write-operation and sector counters for the whole target disk; regression tests cover writes beyond the first 4 MiB and unreadable counters. A new seven-Sun install sample is running; results are not yet available.
- Eirwen's installer clears the temporary Arch root before `nixos-install`; the Starmap resolver skips Arch package operations for its NixOS backend. Unit tests cover mount-safe cleanup, symlink safety, package-manager separation, and negative input. Calamares completed all 52 jobs in QEMU; the installed NixOS system booted, logged into KDE, and reported zero failed systemd units. This run exposed a Fastfetch default-logo config-path issue, fixed and pushed as `217067f`; a fresh install verification of that fix is still pending.
- The 301-case Calamares matrix has 160 expected-failure and 141 expected-success cases across seven Arch Suns, ext4/Btrfs, and UEFI/BIOS. Cases 1–24 passed, including negative cases that checked the whole target disk for writes. Case 25 hit an equal 1,800-second host/guest timeout; the test harness was corrected to allow a 3,600-second guest timeout plus 120 seconds for SSH return and to capture per-case logs instead of aborting the matrix. The corrected runner has not yet been rerun. Positive installs include independent target checks for package database consistency, flavor/moon metadata, and boot artifacts. A large Polaris/BlackArch setup completed successfully in 1,144.9 seconds. This matrix contains no Eirwen or Midra/Priorus install coverage, and only selected Moon bundles.
- Earlier QEMU samples included six successful Arch installs (Betelgeuse + Triton, Capella, Polaris + swapfile, Canopus, Sol, Eliz), two expected failures (undersized disk and empty password), and one Sirius install. The current matrix supersedes these samples for the covered combinations, but it does not cover every Sun, moon, package choice, network condition, or firmware/storage combination. No official ISO release is approved until the matrix and remaining Sun-specific proofs are complete.

## Done when

A table sun x (installs, boots, features, integrity, update) with evidence, and every defect fixed or filed.

[← task hub](README.md)
