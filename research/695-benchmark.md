# 695 - Benchmark: Sunshine OS RC ISO vs EndeavourOS, CachyOS, Garuda, Artix (2026-12-23)

STATUS: INTERIM (written 15:50). Sunshine side and EndeavourOS static side are measured. Live QEMU runs of the competitors are waiting for the shared VM lock (`/var/tmp/sunshine-vm-slot.lock`), which other agents hold for 30-60 minutes per run (priorus-run, install matrix). Rows marked `n/m` are NOT MEASURED yet. Nothing in this file is estimated.

## Method (identical for every ISO)

- Host: 15 GB RAM, KVM. VM: `-enable-kvm -cpu host -smp 4 -m 4096 -machine q35`, OVMF UEFI, 40 GB blank virtio disk, `-vga virtio` (plain 2D), virtio-balloon, user-mode net.
- GPU acceleration NOT used: with `-device virtio-vga-gl -display egl-headless` the QMP `screendump` froze on the kernel's first console frame (see `695-evidence/sunshine-gl-attempt-ssh.txt` - the guest did boot, the screenshot did not update). Plain virtio is therefore the common setting.
- Boot to desktop: QMP `screendump` every 2 s from QEMU start (`qmp-poll-log.tsv`, brightness + frame difference per frame) and the first frame that shows a usable desktop is read by eye. Enter is pressed once at about 6 s to skip the boot-menu countdown. Time zero is QEMU start, so it includes about 4 s of OVMF.
- Idle RAM: guest memory from virtio-balloon stats (`total - available`, same definition as `free -m` "used" within 10 MB, checked on Sunshine over ssh: 1271 vs 1280 MB), read about 2 minutes after the desktop appeared, nothing opened.
- systemd-analyze: only where ssh into the live session works (Sunshine: yes; competitors normally have no sshd or a random password, so n/a).
- ISOs are only read (bsdtar listing, `arch/pkglist.x86_64.txt`, 7z listing of airootfs.sfs) and booted in QEMU. Nothing from an ISO ran on the host. Download checksums verified; one ISO at a time in `/var/tmp/bench-<distro>`, deleted after measuring.

## Raw table

| Metric | Sunshine OS 2026.12.23 RC (Sol, KDE Plasma) | EndeavourOS Titan Nova 2026.08.15 | CachyOS desktop 261123 | Garuda dr460nized 260819 | Artix plasma-openrc 20261104 |
|---|---|---|---|---|---|
| ISO size (bytes) | 3,876,421,632 (3.61 GiB) | 3,898,638,336 (3.63 GiB) | 3,230,695,424 (3.01 GiB) (HTTP header) | 3,559,471,104 (3.31 GiB) (HTTP header) | 2,469,974,016 (2.30 GiB) (HTTP header) |
| Checksum verified | sha512 in out/SHA256SUMS | sha512 OK, same value on 3 mirrors (alpix, gigenet, freedif); no checksum on endeavouros.com or GitHub release found | n/m | n/m | n/m |
| Init | systemd | systemd | systemd | systemd | OpenRC |
| Live desktop | Plasma 6.8.4 + Welcome app | Plasma 6.7.4 (pkglist) | n/m | n/m | n/m |
| Boot menu countdown | GRUB, "Starting in 6 seconds" | systemd-boot `timeout 10` | n/m | n/m | n/m |
| First desktop frame (s from QEMU start) | 24 s (Plasma + Welcome window up) | n/m | n/m | n/m | n/m |
| systemd-analyze | 2.29 s kernel + 22.26 s userspace = 24.55 s; graphical.target at 5.07 s of userspace | n/a | n/a | n/a | n/a (OpenRC) |
| Idle RAM used (MB of 3899) | 1271 balloon / 1280 `free -m` (plasmashell 543, kwin_wayland 484, Xorg 150) | n/m | n/m | n/m | n/m |
| Live packages | 1316 | 1139 | n/m | n/m | n/m |
| Executables in /usr/(local/)bin of live image | 4001 | 3545 | n/m | n/m | n/m |

(Package and binary counts are only a rough size indicator.)

## Installer features (Calamares)

| Feature | Sunshine (screenshots `695-evidence/sunshine/installer-*.png`, config `sunshine-static/`) | EndeavourOS (config files read from the ISO, `endeavouros-static/`; not yet seen on screen) |
|---|---|---|
| Pages | Welcome, Location, Keyboard, Partitions, Swap, Users, Your Sun (flavor), Main desktop, Additional desktops, Apps, (Database), Summary, Install, Finish | offline: welcome, locale, keyboard, bootloader chooser, partition, users, summary. online adds the netinstall package selection (18 groups incl. firewall, LTS kernel, printing) |
| Filesystems | ext4, btrfs, xfs (dropdown, observed) | ext4, btrfs only (`availableFileSystemTypes`) |
| Default filesystem seen on screen | ext4 (config says btrfs, the UI showed ext4 on a 40 GB disk: a mismatch to check, see losses) | ext4 |
| Encryption | "Encrypt system" checkbox + passphrase (LUKS1 for GRUB) | LUKS via Calamares partition page (luks1) |
| Swap | Swap page: none / same as RAM / twice RAM, swap file, zram always on | none / small / suspend / file |
| Desktop choice | 11 main desktops (KDE Plasma, Hyprland, Xfce, Cinnamon, MATE, GNOME, LXQt, COSMIC, Sway, i3, Niri) + additional desktops + app picker | online install only (netinstall); offline = Plasma live image |
| Flavors | 10 "suns" with a stability slider | none |
| Offline install | yes ("Only Online Installation" checkbox, off by default) | yes, separate offline settings |
| Bootloader choice | GRUB only | GRUB, systemd-boot or rEFInd (`eos_bootloader_offline.conf`) |
| Snapshots by default | snapper + grub-btrfs on btrfs, Timeshift on ext4 (packages in live image) | no snapper/timeshift/grub-btrfs in the live image |
| Requirements check | disk guard, preflight, network probe | storage 5.5 GB, RAM 1 GB, power, root, screen |

## Preinstalled tools (live ISO)

| Role | Sunshine | EndeavourOS |
|---|---|---|
| Welcome app | sunshine-welcome | eos-welcome / welcome |
| Update tool | sunshine-update (+ gui, notifier, run, space check) | eos-update, eos-update-notifier |
| Mirror tool | sunshine-mirrors, rate-mirrors, reflector | eos-rankmirrors, rate-mirrors, reflector-simple |
| Rescue tool | sunshine-rescue, sunshine-boot-repair, rescue GRUB entry, testdisk, ddrescue | none found (only arch-chroot, partclone, gparted) |
| Snapshot tool | snapper, snap-pac, grub-btrfs, timeshift, sunshine-snapshot | none |
| Driver installer | sunshine-drivers, sunshine-hwdetect, sunshine-live-nvidia | eos-hwtool, nvidia-inst |
| Log/support | sunshine-support, sunshine-diagnose, sunshine-doctor | eos-log-tool |
| Firewall | ufw | firewalld + applet |
| Accessibility | espeak-ng, espeakup, brltty, orca, "screen reader" boot entry | none found |
| AUR helper | paru | yay |

Full lists: `695-evidence/pkglists/`.

## Verdict so far

Written when all rows are filled. Preliminary, from the numbers above only:

- vs EndeavourOS: ISO size is a tie (Sunshine 22 MB / 0.6% smaller). Sunshine ships more tooling (snapshots, rescue, accessibility); EOS has the bootloader choice and a simpler default.
- vs CachyOS, Garuda, Artix: ISO size is a LOSS for Sunshine against all three by header sizes (+0.65 GB, +0.32 GB, +1.41 GB). Live numbers pending.
