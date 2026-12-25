# Midra: Gentoo stage3 sun, KDE Plasma, online-only

**Owner decision:** Owner: "Midra is based on stage 3 gentoo that will be pulled on installation and the system built with KDE plasma."

## What

- Installer pulls the amd64 stage3, verifies digest and signature from the official mirrors, unpacks, chroots.
- make.conf from detected CPU and RAM; Gentoo binhost enabled so KDE Plasma is hours, not days; kernel (gentoo-kernel-bin), firmware, GRUB (UEFI/BIOS), NetworkManager, KDE Plasma, SDDM with the Sunrise theme, Sunshine tools that fit.
- Update, snapshot-before-update and rollback path; negative tests: offline, mirror down, bad digest, full disk, interrupted emerge resumes.
- `pkgs/sunshine-starmap/flavors/midra.json`: was `available: false` at first; it is now `available: true` with `stability: beta` (commit 0d760cc2, made selectable after the installed system booted in QEMU; the Calamares install test below is still open). Uses the interpreter of task 01. Art: task 04.

## State

Installer written on `feat/midra-installer` (see `research/410-midra.md`). Signed stage3 (pinned keys, signed-text parsing, signed DIGESTS bound to the file name, minimum build date), dry run, resumable live-side installer, binary-first package plan with a source-build guard, `verify` step, snapshot-before-update and rollback script, 39 unit tests. The whole chroot install (kernel, dracut, GRUB packages, NetworkManager, KDE Plasma 6.7, SDDM, user, pinned sunshine-portage) ran to completion in a throwaway Docker container on the real stage3 and binary host; the resulting tree is booted in QEMU (see the research file for the exact result). Not proven yet: a Calamares install from the ISO, `grub-install`/`grub-mkconfig` on a real block device (impossible in a container), UEFI and BIOS boot through GRUB, LUKS, and the update path on a booted system. Update 2026-12-24: Midra is selectable (`available: true`, beta, online-only). The installed system boots to the Plasma login in a VM; a Calamares install from the ISO through GRUB, UEFI and BIOS boot, LUKS and the update path on a booted system are still to be verified.

Update 2026-12-25: the text installer (`sunshine-install`, `SUNSHINE_FLAVOR=midra`) no longer refuses Midra: it runs the same preflight as Calamares, refuses encryption (no crypttab in the text installer) and a disk under 27 GiB plus swap before any change, unpacks the Arch base as for every Sun and then runs `sunshine-midra-install`. `SUNSHINE_DRY_RUN=1` stops it after all checks, before the disk is touched. Logs: `/var/log/sunshine-install/midra.log` (live, copied to the new system). Queued, not run: matrix cases `ready-11` (UEFI btrfs) and `ready-12` (BIOS ext4), install timeout 4 h. `tools/midra-e2e/first-steps.sh` repeats the signed-stage3 + binhost `--pretend` steps in one container.

## Done when

A QEMU disk installed from the live ISO boots to SDDM and Plasma, and the update path works.

[← task hub](README.md)
