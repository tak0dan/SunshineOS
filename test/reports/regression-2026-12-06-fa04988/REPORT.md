# SunshineOS candidate fa04988

## Artifact

- ISO: `out/sunshineos-2026.12.06-x86_64.iso`
- SHA-256: `fa04988d41b0758db1e27683f21fa7cd0164a5d5365128a985d9826f718b217e`
- Size: 4,870,694,912 bytes (4.6 GiB).
- ISO9660 bootable image with BIOS and UEFI El Torito entries and hybrid MBR/GPT metadata. SquashFS uses Zstandard level 15.
- The prior D528 image was preserved under `out/archive/20261206T132528Z.mxeguO`.

## Build and package verification

- Built from the current source/profile tree with `SUNSHINE_BUILD_JOBS=1` and Zstandard SquashFS capped at two workers and 1 GiB. One builder ran; the existing inspection VM was left running.
- Embedded package list and pacman database both report `sunshine-plasma-theme 4.1.5-6`.
- The embedded theme layout uses `org.kde.plasma.kicker`, assigns the `sunshine-menu` icon, and sets the Meta shortcut. The Kicker plugin and Sunshine menu icon are present in the SquashFS.
- `bash test/test_plasma_theme_staging.sh` and `bash test/build-package-sources.sh` passed. The full static suite had passed after this source change before the ISO build. Focused `git diff --check` passed.

## Runtime check and limits

- The ISO booted in the existing UEFI QEMU guest on workspace 5. The live desktop reached the Sunshine welcome window; after dismissing it, the displayed session was XFCE. Its blue Applications button is XFCE's launcher and does not exercise the Plasma Kicker change.
- Plasma Kicker's live visual activation and icon appearance are therefore **not runtime verified** on this candidate. The embedded package contents and focused staging tests were verified.
- The previous D528 image's installation, Calamares partition plan, Xfce/COSMIC installed-session launches, online updater, Linux/LTS kernel and GRUB synchronization checks are documented in `test/reports/regression-2026-12-06-d528e4/REPORT.md`. D528 predates package version 4.1.5-6, so those results do not count as a runtime test of the Kicker change.

## Host state

- QEMU PID 215428 remains running on workspace 5 with the D528 installed disk preserved; the current live ISO is attached. No builder process remains.
- Last host check: about 4.9 GiB MemAvailable and 64 GiB free on `/home`.
