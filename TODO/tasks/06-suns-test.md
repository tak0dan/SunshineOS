# Test the eight existing suns

**Owner decision:** Owner: "testing their work, installation and integrity and testing new ISO. For testing use the compression level of 1 or live boot of the filesystem with qemu."

## What

- Suns: sol, sirius, betelgeuse, capella, polaris, canopus, eirwen, eliz (`pkgs/sunshine-starmap/flavors/*.json`).
- Per sun: unit suites (`pkgs/sunshine-starmap/tests/run.sh`, `test/static.sh`), unattended install in QEMU (qcow2, KVM, OVMF), boots, features from its JSON present, no failed units, `sunshine-doctor`, `pacman -Dk` / `-Qkk`, update dry run.
- Use a FAST=1 ISO (compression level 1) or boot the filesystem directly (Canopus tooling); the NixOS suns need network.

## State

Test driver started; no results yet.

## Done when

A table sun x (installs, boots, features, integrity, update) with evidence, and every defect fixed or filed.

[← task hub](README.md)
