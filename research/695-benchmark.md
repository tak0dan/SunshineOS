# 695 - Benchmark: Sunshine OS RC ISO vs EndeavourOS, CachyOS, Garuda, Artix (2026-12-23)

Measured 15:20-16:55 on the build host. One run per ISO (n=1: no variance known). Raw files, screenshots and package lists are in `research/695-evidence/` (about 12 MB, PNG screenshots 960 px wide or smaller).

## Bottom line

Sunshine's own measured advantages are **boot-to-desktop time** (24 s against 90-96 s for EndeavourOS, CachyOS and Garuda; only Artix is close at about 20-26 s) and **tooling/feature breadth in the live image** (snapshots, rescue, accessibility, edition picker). It **loses on ISO size** to CachyOS, Garuda and Artix (ties EndeavourOS), **loses on idle RAM** to CachyOS (-226 MB) and EndeavourOS (-116 MB), and **loses on installer choice** in three places: bootloader choice, filesystem list (no f2fs/zfs), and the default filesystem actually shown on screen (ext4, not btrfs). Nothing here supports "better than all four" as a blanket sentence; it supports "faster to the desktop and better equipped for recovery".

## Method (identical for every ISO)

- Host: 15 GB RAM, KVM. VM: `-enable-kvm -cpu host -smp 4 -m 4096 -machine q35`, OVMF UEFI, blank 40 GB virtio disk, `-vga virtio` (plain 2D), virtio-balloon, user-mode network, ISO as CD-ROM. Slot lock `/var/tmp/sunshine-vm-slot.lock` held for each run; ports 2360 only; disks deleted after each run.
- GPU acceleration was NOT used. With `-device virtio-vga-gl -display egl-headless` the QMP `screendump` stayed on the kernel's first console frame while the guest kept running (ssh to Sunshine worked, `695-evidence/sunshine-gl-attempt-ssh.txt`). Plain virtio is therefore the common setting for all five.
- Boot to desktop: QMP `screendump` every 2 s from QEMU start (`qmp-poll-log*.tsv`: brightness and frame difference per frame), first frame with a usable desktop (panel visible) read by eye. One Enter at about 6 s to skip the boot-menu countdown. Time zero is QEMU start, so it includes about 4 s of OVMF. Frames are 2 s apart: every time is +-2 s.
- Idle RAM: guest `total - available` from the virtio-balloon statistics, nothing opened by me. Validated on Sunshine against `free -m` over ssh (1271 vs 1280 MB). It is read at different times after boot (118-280 s, see the table) because the polling window differed per run; the live desktops were idle in all cases, welcome windows open.
- systemd-analyze: only possible where ssh works. Sunshine yes. EndeavourOS/CachyOS/Garuda: no login available (CachyOS ssh is up but the live user's password was not guessed; I did not try more than empty/`cachyos`/`live`). Artix runs OpenRC.
- ISOs were only read (bsdtar, 7z listing/extraction of config files from the squashfs images) and booted in QEMU. Nothing from an ISO ran on the host. No sudo, no mounts, no host change. One ISO at a time in `/var/tmp/bench-<distro>`, each deleted after its run; `/home` stayed above 73 GB free.

## Downloads and checksums

| Distro | File | Source | Checksum |
|---|---|---|---|
| EndeavourOS | EndeavourOS_Titan-Nova-2026.08.15.iso | mirror.alpix.eu | sha512 OK; the same sha512 value was published on 3 independent mirrors (alpix, gigenet, freedif). I did not find a checksum on endeavouros.com or in the GitHub release, so this is mirror-consensus, not first-party. |
| CachyOS | cachyos-desktop-linux-261123.iso | iso.cachyos.org (official host) | sha256 OK from `.iso.sha256` on the same host |
| Garuda | garuda-dr460nized-linux-garuda-260819.iso | iso.builds.garudalinux.org (official) | sha256 OK from `.iso.sha256` on the same host |
| Artix | artix-plasma-openrc-20261104-x86_64.iso | mirrors.dotsrc.org, checksum from iso.artixlinux.org/iso/sha256sums | sha256 OK. Init: OpenRC (systemd-free). |
| Sunshine | sunshineos-2026.12.23-x86_64.iso (RC, read-only) | local out/ | not re-checked, only read |

Versions are the newest official ones I could find. EndeavourOS is 4 months old (August ISO); Garuda is 4 months old (260819). They are what the projects currently publish, so the comparison is fair as "what a new user downloads today".

## Raw table

| Metric | Sunshine 2026.12.23 RC (Sol, Plasma 6.8.4) | EndeavourOS Titan Nova 2026.08.15 (Plasma 6.7.4) | CachyOS 261123 (Plasma 6.8.3) | Garuda dr460nized 260819 (Plasma 6.7.4) | Artix plasma-openrc 20261104 (Plasma 6.8.2) |
|---|---|---|---|---|---|
| ISO size, bytes | 3,876,421,632 (3.61 GiB) | 3,898,638,336 (3.63 GiB) | 3,230,695,424 (3.01 GiB) | 3,559,471,104 (3.31 GiB) | 2,469,974,016 (2.30 GiB) |
| Sunshine vs it | - | -22 MB (-0.6 %) | +646 MB (+20 %) | +317 MB (+8.9 %) | +1,406 MB (+57 %) |
| Boot menu | GRUB, 6 s countdown | systemd-boot, timeout 10 | GRUB, 10 s | GRUB, 10 s | GRUB, no autoboot seen: entry must be chosen (done by key at t=10 s) |
| First usable desktop, s from QEMU start | **24** (splash at 22, Plasma + Welcome window at 24) | **96** warm (wallpaper 88). First boot, cold: X started at 126 s, desktop later than 148 s (window ended) | **90** (wallpaper + Hello 84) | **90** (wallpaper 84) | **30** (menu entry chosen at 10 s, so 20 s after choosing) |
| Same, counted from Enter at about 6 s | ~18 | ~90 | ~84 | ~84 | ~20-26 |
| systemd-analyze | 2.29 s kernel + 22.26 s userspace = 24.55 s total; graphical.target at 5.07 s of userspace | n/a | n/a | n/a | n/a (OpenRC) |
| Idle RAM used, MB of ~3900 (read at s after boot) | 1271 (148 s) | 1155 (280 s, warm boot) | **1045** (118 s) | 1330 (148 s) | 1265 (260 s) |
| Sunshine vs it (RAM) | - | +116 MB (9 % more) | +226 MB (22 % more) | -59 MB (4 % less) | +6 MB (tie) |
| Biggest processes (Sunshine, ps) | plasmashell 543, kwin_wayland 484, Xorg 150, two python3 99 + 76 MB | - | - | - | - |
| Live packages / executables in /usr/bin | 1316 / 4001 | 1139 / 3545 | 1008 / 3173 | 1255 / 3550 | 1028 / 2776 |
| Kernel | linux 7.3.9 | linux 7.1.8 | linux-cachyos 7.3.5 (+LTS) | linux-garuda 7.2.0 | linux 7.2.14 artix |

## Installer (Calamares in every case)

Screenshots: `695-evidence/<distro>/installer-*.png` (Sunshine 14, EndeavourOS 10, CachyOS 8, Garuda 4, Artix 5). Config files read from the ISOs are in `*-static/`.

| Feature | Sunshine | EndeavourOS | CachyOS | Garuda | Artix |
|---|---|---|---|---|---|
| Pages seen | Welcome, Location, Keyboard, Partitions, Swap, Users, Your Sun, Main desktop, Additional desktops, Apps, (Database), Summary, Install, Finish | offline: Welcome, Location, Keyboard, Bootloader, Partitions, Users, Summary. Online adds Desktop and Packages | Welcome, Location, Keyboard, Bootloader, Partitions, Desktop, Packages, Users, Summary, Install, Finish | Welcome, Location, Keyboard, Partitions, Users, Summary, Install, Finish | Welcome, Location, Keyboard, Partitions, Users, Summary, Install, Finish |
| Partitioning | erase / manual, swap page | erase / manual, swap dropdown | erase / manual | erase / manual, swap dropdown (none, suspend) | erase / manual, swap dropdown (hibernate default) |
| Filesystems offered | ext4, btrfs, xfs | ext4, btrfs | btrfs, xfs, ext4, f2fs, zfs | btrfs only | dropdown, default ext4 (list not opened) |
| Default shown on screen | **ext4** (config file says btrfs, UI showed ext4) | ext4 | btrfs | btrfs | ext4 |
| Encryption | checkbox + passphrase (LUKS1) | checkbox (LUKS1) | checkbox (LUKS2) | checkbox | checkbox (LUKS1) |
| Desktop choice | 11 main desktops + additional bundles + app picker, 10 editions with stability slider | online only: 9 choices (none, Plasma, GNOME, Xfce, Cinnamon, MATE, LXQt, LXDE, i3) | 19 choices (Plasma, GNOME, Cosmic, Niri, Cinnamon, Budgie, MATE, Xfce, LXQt, LXDE, Hyprland, MangoWM, Sway, Wayfire, i3, Qtile, bspwm, Openbox, none) | none (dr460nized KDE only) | none (Plasma only) |
| Offline install | yes (checkbox "Only Online Installation" off by default) | yes (separate offline method, chosen in Welcome first) | online installer (netinstall packages) | offline | offline (switcher dialog says "Online is experimental, go with offline") |
| Bootloader choice | GRUB only | systemd-boot (default), GRUB, none (+rEFInd in config) | Limine (default), GRUB, rEFInd, systemd-boot | GRUB only | GRUB only |
| Snapshots by default | snapper+grub-btrfs on btrfs, Timeshift on ext4 (packages shipped) | none | btrfs install snapshot module + Btrfs Assistant path | snapper + snap-pac + grub-btrfs + btrfs-assistant | none |
| Requirement check | disk guard, preflight, network probe | storage 5.5 GB, RAM 1 GB, power, root, screen | n/m | n/m | n/m |
| Install time on 40 GB | not run | not run | not run | not run | not run |

Install times were NOT measured: the shared VM lock was held for 30-60 minutes at a time by other test jobs (waits of 15 minutes to 1 hour per run), and a Sunshine-only install time has no value without a competitor number from the same session. Only the manual pages are recorded, as the task allows.

## Preinstalled tools (live ISO, from the file lists in `pkglists/`)

| Role | Sunshine | EndeavourOS | CachyOS | Garuda | Artix |
|---|---|---|---|---|---|
| Welcome app | sunshine-welcome | eos-welcome | cachyos-hello | garuda-welcome (not in bin list; garuda-live, garuda-toolbox present) | none (desktop PDFs, README) |
| Update tool | sunshine-update (GUI, notifier, space check) | eos-update | (cachy-update not in the live list) | garuda-update | none (pacman) |
| Mirror tool | sunshine-mirrors, rate-mirrors, reflector | eos-rankmirrors, rate-mirrors, reflector | cachyos-rate-mirrors, rate-mirrors | rate-mirrors, reflector | none |
| Rescue tool | sunshine-rescue (LUKS, btrfs @, password reset, fsck, chroot), rescue GRUB entry, testdisk, ddrescue | none (arch-chroot, gparted) | cachy-chroot, testdisk, ddrescue | garuda-chroot (+GUI), testdisk, ddrescue | artix-chroot |
| Snapshot tool | snapper, snap-pac, grub-btrfs, Timeshift, btrfs-assistant, sunshine-snapshot | none | none in live (btrfs snapshot at install) | snapper, snap-pac, grub-btrfs, btrfs-assistant | none |
| Driver installer | sunshine-drivers, sunshine-hwdetect, live nvidia/wifi helpers | eos-hwtool, nvidia-inst | chwd | garuda-hardware-tool | none (nvidia packages only) |
| Health/diagnose | sunshine-doctor, sunshine-health, sunshine-support | eos-log-tool | none seen | garuda-health, garuda-diag | none |
| Accessibility | espeak-ng, espeakup, brltty, orca, screen-reader boot entry | none found | espeak-ng, orca, brltty | espeak-ng | none found |
| Secure Boot tool | sbctl + sunshine-secureboot (status only; README: not supported) | none | none | none | none |
| AUR helper | paru | yay | paru | paru | none |

## Verdict per competitor

Numbers are from the tables above; "win" means better by more than the measurement error (2 s, a few MB).

### EndeavourOS Titan Nova
- **Sunshine wins:** boot to desktop 24 s vs 96 s (warm) / more than 148 s (cold); live tools for rescue, snapshots, accessibility, health (EOS has none of the first three); filesystem count (3 vs 2); desktop and app choice offline.
- **Tie:** ISO size 3.876 vs 3.899 GB (-0.6 %).
- **Sunshine loses:** idle RAM 1271 vs 1155 MB (+116 MB); no bootloader choice (EOS: systemd-boot/GRUB/none); ISO and tooling are younger and less proven (README states the stability gaps itself).

### CachyOS 261123
- **Sunshine wins:** boot 24 s vs 90 s; rescue and snapshot tooling in the live image; edition picker with a stability slider (CachyOS has none).
- **Sunshine loses:** ISO +646 MB (+20 %); idle RAM +226 MB (22 % more); installer breadth: 4 bootloaders (default Limine) vs 1, 5 filesystems incl. f2fs and zfs vs 3, 19 desktops/WMs vs 11, btrfs as the on-screen default and an install-time btrfs snapshot; LUKS2 vs LUKS1.
- **Not measured:** CachyOS's performance claims (v3/v4 repos, BORE kernel). No benchmark was run; do not claim faster.

### Garuda dr460nized 260819
- **Sunshine wins:** boot 24 s vs 90 s; RAM 1271 vs 1330 MB (-59 MB, 4 %: small, treat as tie-to-slight-win); installer flexibility (3 filesystems, desktop and edition choice, swap page) vs Garuda's btrfs-only, no desktop choice; rescue tool breadth (sunshine-rescue vs garuda-chroot).
- **Tie:** snapshots. Garuda ships snapper + snap-pac + grub-btrfs + btrfs-assistant and defaults to btrfs, so snapshots are on by default on its only filesystem. Sunshine ships the same stack but the installer screen defaults to ext4 (Timeshift) unless the user picks btrfs.
- **Sunshine loses:** ISO +317 MB (+8.9 %); Garuda's health/update/hardware tools (garuda-health, garuda-update) are older and mature.

### Artix plasma-openrc 20261104
- **Sunshine wins:** features (snapshots, rescue, health, driver tools, accessibility, desktop/edition choice) and a Welcome app; Artix ships none of these in the live image.
- **Sunshine loses:** ISO 3.88 vs 2.47 GB (+1.41 GB, +57 %); boot 24 s vs about 30 s raw / 20 s after menu choice (tie within the 2 s step and my manual menu timing; do not claim a win); idle RAM tie (1271 vs 1265 MB); init: Sunshine is systemd only, Artix gives OpenRC (base ISOs also runit/s6/dinit); the Artix base ISO is about 1.2 GB (not downloaded).

## Which README claims the evidence supports

| README statement | Verdict |
|---|---|
| "the Standard ISO should come out near 3.8 GB" | Supported: 3.88 GB (3.61 GiB). The older README text "4.71 GB" and the audit's "5.0 GB" are obsolete for this RC. |
| "The live session starts in KDE Plasma and the Welcome window opens by itself" | Supported (screenshot `sunshine/boot-t24s-desktop.png`). |
| "pick btrfs to get restore points" | Consistent: the installer screen showed ext4 as the default on a 40 GB disk even though `partition.conf` says btrfs. Not supported as a default; README is fine only because it tells the user to pick btrfs. |
| Filesystems "btrfs (with snapshots) or ext4" | Understated: the installer also lists xfs. |
| "Secure Boot is not supported yet" | Not tested here; consistent with `sunshine-secureboot` shipping `status` only. |
| `sunshine-rescue`, snapshot stack, accessibility tools exist in the live image | Supported by the live file list (rescue, snapper, timeshift, btrfs-assistant, orca, espeak-ng, brltty, sbctl all present). |
| Any wording like "faster", "lighter" or "better than EndeavourOS/Garuda/Artix/CachyOS" | **Not supported** as a blanket claim. Supported: "reaches the desktop in about 24 s in QEMU, 3-4x faster than EndeavourOS, CachyOS and Garuda ISOs"; "idle RAM about 1.3 GB, 9-22 % above EndeavourOS and CachyOS, equal to Garuda and Artix". Not supported: smaller ISO, lighter, more installer choices. |

## Quick wins for the losses (many can be done after the freeze as doc or config only)

The 16:30 freeze had already passed when the measurements ended (about 16:55), so "quick" means small and low risk, to be judged by the owner:

1. **Default filesystem shows ext4 (2 min, verify in a VM):** reorder `availableFileSystemTypes` in `profile/airootfs/etc/calamares/modules/partition.conf` to `["btrfs","ext4","xfs"]` so Calamares preselects btrfs. Unverified fix: I could not re-test (VM lock). Gains: matches CachyOS/Garuda default and the snapshot claim.
2. **Idle RAM (-100 to -175 MB, 10 min):** two python3 processes of 99 and 76 MB run in the live desktop (likely the Welcome app and the Pet/updater autostart; not identified by name). Delay or disable live-session autostarts that are not needed (pet, update notifier). Check with `ps -eo rss,args --sort=-rss` in the live session. This alone would put Sunshine below EndeavourOS (1155 MB) if both go.
3. **ISO size (not quick):** 3.72 GB squashfs; the three smaller ISOs are 0.3-1.4 GB below. Only a package audit helps; do not claim "lightweight". Zstd level changes were already tried in earlier work (README lists Zstd 11/15/22).
4. **Honest claims (doc only, 10 min):** replace comparative adjectives in README/site with the measured sentences from the table above; add the filesystem xfs mention.
5. **Bootloader choice (not quick, 3+ h):** GRUB only against 3-4 choices. Document as "not offered" instead of hiding it.
6. **Installer filesystem/desktop breadth vs CachyOS (not quick):** f2fs/zfs and a wider WM list are installer module work.
7. **Re-measure after the fixes:** run `bench.py` (scratch copy in this session's scratchpad, QMP poll every 2 s + balloon stats) on the final ISO. The method is cheap: about 5 minutes of VM time per ISO once the lock is free.

## What was not measured or is uncertain

- Install time on a 40 GB disk: not run for any ISO (see above).
- GPU-accelerated boot: screenshots froze with `virtio-vga-gl` + `egl-headless`; all numbers are 2D `-vga virtio`.
- n=1 per ISO. The EndeavourOS cold first boot and warm second boot differed by more than 50 s, so cold/warm page-cache effects are large for it; the Sunshine number is from a first boot after earlier test runs had already touched the ISO, so it may be a warm-cache number too. I did not repeat Sunshine after a cache drop (no sudo allowed). Expect the Sunshine value to grow somewhat on a truly cold start.
- Idle RAM was read at different times after boot (118-280 s) and with each distro's own Welcome app open.
- CachyOS and Garuda ssh/systemd-analyze were not available. Garuda welcome app and CachyOS update tool were not found in the live file lists and may exist under other names.
- Artix: filesystem dropdown not opened; ISO is the Plasma+OpenRC one, not the 1.2 GB base ISO.
- Real hardware (Secure Boot, hybrid graphics, Wi-Fi): not part of this benchmark.
