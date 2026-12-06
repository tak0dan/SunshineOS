# SunshineOS ISO regression — 2026-12-06 candidate d528e4

## Artifact and guest

- ISO: `out/sunshineos-2026.12.06-x86_64.iso`
- SHA-256: `d528e4eaa12f251c949e0b50cfdc5a48e6160a36b4669ac2067d267d50b1e083`
- Size: 4,870,694,912 bytes; ISO9660 with BIOS and UEFI El Torito, hybrid MBR/GPT, Zstandard SquashFS.
- Guest: one 4-vCPU/4-GiB QEMU, UEFI, 2D VGA, on workspace 5. The installed guest remains running and visible. Its user is `tester`; disposable test credential is stored in the ignored mode-0600 file `test/tmp/iso-d528e4-vm/test-credentials.private`.

## Calamares and installation

- UEFI erase-disk plan on an 80-GiB virtual disk clearly showed GPT, a 2-GiB FAT32 EFI System Partition mounted at `/boot/efi`, and a 78-GiB Btrfs system partition mounted at `/`. `/home` is a Btrfs subvolume, not a separate partition; the selected 4-GiB swap is a file in the Btrfs volume.
- Apps page listed GNOME, Xfce, Sway, and COSMIC. Xfce and COSMIC were selected. Calamares completed without a desktop-pruning/dependency error.
- Calamares displayed “All done.” The visible Done control did not respond to pointer/Enter input. After ejecting the ISO, the guest was reset to boot the installed disk; SDDM appeared. This verifies installation and installed-disk boot, while the final Calamares button remains a usability issue.
- Screenshots: `screenshots/d528-partitions.png`, `d528-swap.png`, `d528-apps-open.png`, `d528-apps-selected.png`, and `d528-summarydown*.png`.

## Desktop/session checks

- Sunshine (Hyprland) booted and logged in. Its II bottom dock Sunshine icon opened the overview/search; searching for Firefox found it and selecting Konsole launched it. The icon is a working app finder, not a traditional standalone application-list menu. `Super+Space` is the per-window float binding in this session, not the launcher shortcut; `Super+Tab` opens the overview.
- Xfce Session (X11) launched successfully. It showed the Sunshine wallpaper, top Applications panel, bottom dock, Breeze-Dark theme, Sunshine-orange-dark icons, and Adwaita cursor.
- COSMIC 1.12.0 / cosmic-comp Wayland launched successfully. Its first-run wizard appeared; screen reader was enabled by default and was turned off, timezone was set to Europe/Madrid, and the COSMIC Dark desktop loaded. The top Applications panel and bottom dock were visible.
- The Sunshine pet/Whiskers layer overlay autostarts and can cover the center of the desktop. It is not a normal Hyprland client and “Let it go” replaces the pet rather than closing the overlay. Record as a usability issue.
- GNOME, Sway, and Gamescope runtime were not tested in this guest.

## GRUB and kernel checks

- The live UEFI GRUB menu showed seven entries in the Sunshine theme; the boot title and option rows rendered without overlap in the initial screen (`screenshots/d528-live-grub.png`).
- The installed GRUB menu rendered cleanly with the third row selected (`screenshots/d528-grub-down3.png`). This installed menu had only four top-level choices, so it is not a stress test of a long scrolling list. The live menu's three-down QMP interaction did not yield a reliable screenshot; long-list scrolling remains a release gate.
- After the online system update, the guest rebooted successfully and fastfetch reported Linux `7.3.7-arch1-1`.
- Installed official `linux-lts 6.18.66-1` from the repository. The installed `/usr/share/libalpm/hooks/99-sunshine-kernel-grub.hook` ran and regenerated `/boot/grub/grub.cfg`; the generated file contained both `linux` and `linux-lts` entries, including the repair entry. The themed advanced menu showed the two kernels without overlapping text (`screenshots/d528-grub-advanced-lts.png`). Selecting LTS booted successfully; `uname -r` reported `6.18.66-1-lts` (`screenshots/d528-lts-booted.png`).

## Plasma launcher visual correction queued for next ISO

The live button opened Plasma Kickoff successfully, but the two-column favorites/categories layout reads as a Windows Start menu. In line with the user's instruction to keep Windows-derived artwork limited to a few icons, the later source candidate changes the launcher widget to Plasma Kicker while retaining the `sunshine-menu` icon, Meta shortcut and Breeze controls. The focused staging regression and full static suite pass. This source/package update (`sunshine-plasma-theme 4.1.5-6`) is **not included** in D528; it is included in candidate `fa04988`, documented separately at `test/reports/regression-2026-12-06-fa04988/REPORT.md`. Kicker runtime activation was not verified because this candidate booted into the XFCE live session.

## Installed updater

Ran `sunshine-update` online from the installed COSMIC session. It completed in about 7 minutes 9 seconds and showed “All done.” Preflight passed (network, repo keys/signature, free space, pacman lock/database, keyring, NVIDIA mismatch, power, and sudo). It reported three official updates and installed Linux 7.3.7, `nvidia-open` 620.85.02-2, and Pango 1:1.59.0-1. It created pre/post Snapper restore points (50 snapshots were enumerated during cleanup) and reported system packages current.

The updater declined the AUR `uni-pkg` recipe because that recipe awaits review; the preinstalled package was retained for retry on a later update. It then updated the preinstalled `zen-browser-bin` through its already-reviewed source flow and handed over the selected app packages, including `sunshine-app-zen` and `sunshine-app-libreoffice`. Hooks for ConditionNeedsUpdate, PackageKit, component handoff, Sunshine Doctor restore points and Snapper ran. Final health check completed. Screenshot: `screenshots/d528-update-complete.png`.

This validates one online repository update plus an approved AUR package handoff and source-app migration. Same-package reinstall/file-ownership conflicts, kernel switch/GRUB regeneration, and retry behavior for the held `uni-pkg` recipe remain untested.

## Host state

At the last check, QEMU PID 215428 remained on workspace 5; no build was running. Host had about 2.6 GiB MemAvailable and 85 GiB free on `/home`. Preserve the guest and disk for user inspection. Do not start a build concurrently with this guest at the current memory headroom.
