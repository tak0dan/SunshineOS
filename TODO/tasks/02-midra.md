# Midra: Gentoo stage3 sun, KDE Plasma, online-only

**Owner decision:** Owner: "Midra is based on stage 3 gentoo that will be pulled on installation and the system built with KDE plasma."

## What

- Installer pulls the amd64 stage3, verifies digest and signature from the official mirrors, unpacks, chroots.
- make.conf from detected CPU and RAM; Gentoo binhost enabled so KDE Plasma is hours, not days; kernel (gentoo-kernel-bin), firmware, GRUB (UEFI/BIOS), NetworkManager, KDE Plasma, SDDM with the Sunrise theme, Sunshine tools that fit.
- Update, snapshot-before-update and rollback path; negative tests: offline, mirror down, bad digest, full disk, interrupted emerge resumes.
- `pkgs/sunshine-starmap/flavors/midra.json`: stays `available: false` until the install test passes. Uses the interpreter of task 01. Art: task 04.

## State

Prototype only. The `midra` repository validates and extracts a caller-supplied Stage 3 archive but does not install a bootable system. There is no pinned Gentoo release trust, Calamares target installer, kernel/desktop/account setup, recovery/update path, or QEMU proof. Keep the Starmap entry disabled. See `TODO/suns-roadmap.md`.

## Done when

A QEMU disk installed from the live ISO boots to SDDM and Plasma, and the update path works.

[← task hub](README.md)
