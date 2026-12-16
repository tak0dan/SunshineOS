# Test all suns

**Owner decision:** Owner: "testing their work, installation and integrity and testing new ISO. For testing use the compression level of 1 or live boot of the filesystem with qemu."

## What

- Suns and moons: enumerate the current catalogue in `pkgs/sunshine-starmap/flavors/`; include preview Suns and each supported Sun/moon/software combination, while recording unavailable combinations separately.
- Per sun: unit suites (`pkgs/sunshine-starmap/tests/run.sh`, `test/static.sh`), unattended install in QEMU (qcow2, KVM, OVMF), boots, features from its JSON present, no failed units, `sunshine-doctor`, `pacman -Dk` / `-Qkk`, update dry run.
- Use a FAST=1 ISO (compression level 1) or boot the filesystem directly (Canopus tooling); the NixOS suns need network.

## State (2026-12-16)

- Scoped source suite: `python3 -m pytest -q test` — 418 passed, 1 skipped, 35 subtests passed. One upstream AnyIO deprecation warning.
- PQC TLS integration: a loopback TLS 1.3 exchange negotiated `X25519MLKEM768` using OpenSSL's default on this build host; this does not represent every application or peer.
- Fresh unpublished zstd 1 test ISO: smoke suite passed 29/29.
- Targeted QEMU matrix: negative Sirius with missing password failed before disk writes as expected; encrypted UEFI Sol install reached `SUNSHINE_INSTALL_OK`. A fresh Sirius UEFI/ext4 install reached `SUNSHINE_INSTALL_OK` and passed independent target checks (`pacman -Dk`, flavor metadata, boot artifacts). The remaining six Arch Suns are running one-by-one.
- Negative QEMU checks now compare Linux block-device write-operation and sector counters for the whole target disk; regression tests cover writes beyond the first 4 MiB and unreadable counters. A new seven-Sun install sample is running; results are not yet available.
- Eirwen's installer now clears the temporary Arch root before `nixos-install`, and the Starmap resolver skips Arch package operations for its NixOS backend. Unit tests cover mount-safe cleanup, symlink safety, package-manager separation, and negative input. A Calamares QEMU install/reboot still must verify the live mount namespace and final filesystem.
- Six expected-success QEMU installs passed (Betelgeuse + Triton, Capella, Polaris + swapfile, Canopus, Sol, Eliz). Two expected-failure edge cases passed: undersized disk and empty password. This is a sample, not the full generated 300-case matrix. Sirius, Eirwen, Priorus, and Midra still need their own end-to-end proofs; Priorus and Midra remain disabled.
- These results do not establish that every Sun, moon, package choice, network condition, or firmware/storage combination works. No official ISO release is approved by this evidence.

## Done when

A table sun x (installs, boots, features, integrity, update) with evidence, and every defect fixed or filed.

[← task hub](README.md)
