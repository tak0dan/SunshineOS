# Test all suns

**Owner decision:** Owner: "testing their work, installation and integrity and testing new ISO. For testing use the compression level of 1 or live boot of the filesystem with qemu."

## What

- Suns and moons: enumerate the current catalogue in `pkgs/sunshine-starmap/flavors/`; include preview Suns and each supported Sun/moon/software combination, while recording unavailable combinations separately.
- Per sun: unit suites (`pkgs/sunshine-starmap/tests/run.sh`, `test/static.sh`), unattended install in QEMU (qcow2, KVM, OVMF), boots, features from its JSON present, no failed units, `sunshine-doctor`, `pacman -Dk` / `-Qkk`, update dry run.
- Use a FAST=1 ISO (compression level 1) or boot the filesystem directly (Canopus tooling); the NixOS suns need network.

## State (2026-12-16)

- Full source suite on the current published source (`344bb1c`): `python -m pytest -q` — 1,144 passed, 1 skipped, 242 subtests passed. The skip is the optional `sunshine-handoff` checkout integration; one upstream AnyIO deprecation warning remains.
- PQC tests: positive loopback TLS 1.3 negotiated `X25519MLKEM768`; the new negative test confirms a hybrid-only client fails against an X25519-only server. SSH `require-hybrid` unit tests prove classical-only capability is rejected before config writes. These results do not represent every application or peer.
- Fresh unpublished zstd 1 test ISO from pushed commit `217067f`: 5,368,082,432 bytes, SHA-256 `cdb745d6ef0ef95a673aaf61898ed0d7875c81dd15f4db40e182fc878ae0b8e9`; offline smoke suite passed 29/29.
- Targeted QEMU matrix: negative Sirius with missing password failed before disk writes as expected; encrypted UEFI Sol install reached `SUNSHINE_INSTALL_OK`. A fresh Sirius UEFI/ext4 install reached `SUNSHINE_INSTALL_OK` and passed independent target checks (`pacman -Dk`, flavor metadata, boot artifacts). The remaining six Arch Suns are running one-by-one.
- Negative QEMU checks now compare Linux block-device write-operation and sector counters for the whole target disk; regression tests cover writes beyond the first 4 MiB and unreadable counters. A new seven-Sun install sample is running; results are not yet available.
- Eirwen's installer clears the temporary Arch root before `nixos-install`; the Starmap resolver skips Arch package operations for its NixOS backend. Unit tests cover mount-safe cleanup, symlink safety, package-manager separation, and negative input. Calamares completed all 52 jobs in QEMU; the installed NixOS system booted, logged into KDE, and reported zero failed systemd units. This run exposed a Fastfetch default-logo config-path issue, fixed and pushed as `217067f`; a fresh install verification of that fix is still pending.
- The 301-case Calamares matrix is running against the zstd 1 test ISO: 160 expected-failure and 141 expected-success cases across seven Arch Suns, ext4/Btrfs, and UEFI/BIOS. Cases 1–24 have passed, including expected-failure cases that verified the target disk was not written. Positive installs include independent target checks for package database consistency, flavor/moon metadata, and boot artifacts. A large Polaris/BlackArch setup completed successfully in 1,144.9 seconds. The harness rejects malformed JSONL, inconsistent expected outcomes, duplicate IDs, and shell-hostile Sun/moon values before starting a VM. This matrix contains no Eirwen or Midra/Priorus install coverage, and only selected moon bundles.
- Earlier QEMU samples included six successful Arch installs (Betelgeuse + Triton, Capella, Polaris + swapfile, Canopus, Sol, Eliz), two expected failures (undersized disk and empty password), and one Sirius install. The current matrix supersedes these samples for the covered combinations, but it does not cover every Sun, moon, package choice, network condition, or firmware/storage combination. No official ISO release is approved until the matrix and remaining Sun-specific proofs are complete.

## Done when

A table sun x (installs, boots, features, integrity, update) with evidence, and every defect fixed or filed.

[← task hub](README.md)
