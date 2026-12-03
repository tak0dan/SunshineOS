# What makes SteamOS solid, and what SunshineOS takes from it (2026-12-03)

## 1. Evidence
Image: Valve's recovery image `steamdeck-oobe-repair-20260707.10-3.8.14.img.bz2` from steamdeck-images.steamos.cloud/recovery/
(`steamdeck-repair-latest` redirects to it), sha256 `4254ee02ec34ae8add9aceef1881a2ce675a9d0176171df92e0eaa1bf014c594`.
Read unprivileged (sfdisk, btrfs restore/dump-tree, debugfs, mtools). Not booted.
Sources: public mirrors gitlab.com/evlaV/{steamos-customizations (LGPL-2.1+, 2025-05), steamos-efi (GPL-2.0+ per COPYING, 2025-05),
steamos-atomupd (LGPL-2.1, 2022)}. No code or branding copied; the SunshineOS tool is written from scratch.

| Decision in SteamOS | Evidence |
|---|---|
| Two complete systems (A/B): own efi, rootfs, var each; shared esp and home | repair_device.sh partition table: esp 256M, efi-A/B 64M, rootfs-A/B 5120M, var-A/B 256M, home (rest). The image itself carries only the A set (esp 64M, efi-A 128M) |
| Root is one read-only btrfs of 5 GiB; /var small ext4; /home ext4 with casefold | FS_TREE of rootfs-A has flag RDONLY; steamos-readonly toggles `btrfs property set / ro` |
| /etc is an overlay (upper in /var/lib/overlays/etc), mounted in the initrd | initrd/steamos-etc-overlay.ash |
| Updates are whole images into the inactive slot, delta-downloaded using the old image as seed, signed | /etc/rauc/system.conf: custom bootloader backend, casync via desync with `--seed ... --in-place`, `activate-installed=false`, keyring trusted_keys, verity slots |
| What survives an update is an explicit keep list; the new slot gets a fresh var | rauc/post-install.sh: reformat other var, rsync, keep only atomic-update-keep.conf files of /etc, tar.xz backup of /etc (5 kept) and a "previous" copy |
| The server chooses the update; the client reports variant, version, branch | client.conf: Variants=steamdeck; Branches=stable;rc;beta;bc;preview;pc;main; manifest.json carries version + buildid |
| Boot success is measured, not assumed | steamos-efi chainloader increments boot-attempts per attempt; steamos-boot.service (After/Requisite=graphical.target) runs `bootconf set-mode booted` which zeroes it; MAX_BOOT_FAILURES 3 opens the failsafe menu, 6 preselects the other image; bootconf files live on the shared ESP (SteamOS/conf/A.conf) |
| Repair = write the known image again, at three depths | recovery desktop: all (wipe), system (reinstall OS, keep home), home (delete user data), chroot; "imaging" is dd of the running recovery rootfs into A and B + new UUID |
| Factory reset is a request executed by the initrd | steamos-factory-reset(-config) writes request files, initrd mkfs's var and home |
| One tool to enter either slot | steamos-chroot --partset A/B/self/other |

What makes the state of the product good is less any one tool than four rules: the running system is never modified in place;
the previous system stays bootable; "it works" is decided by the next boot, with an automatic consequence; every machine runs
a combination that was tested as one image.

## 2. SunshineOS today (branch dev/anesthesia-1130)
btrfs @, @home, @root, @srv, @cache, @log, @tmp; /boot inside @; ESP on /boot/efi (Calamares). sunshine-snapshot + snap-pac
(or Timeshift on ext4/xfs), grub-btrfs menu, sunshine-update-run (pacman in place with retries and preflights), sunshine-state
(journaled transaction with a /boot + ESP copy), sunshine-rescue, sunshine-upgrade.
Gap: every way back needs a person who notices the failure, opens a menu and chooses well. Nothing records whether a boot worked.

## 3. Adopt

| SteamOS rule | SunshineOS | When |
|---|---|---|
| boot counting + automatic fallback | sunshine-bootguard (implemented, opt-in) | now |
| previous system stays bootable | writable copy @sunshine-rollback, its own kernel + initramfs | now (same change) |
| explicit success mark | graphical.target + 45 s + display manager active | now |
| "reinstall system, keep my data" as one button | sunshine-upgrade already does it; name it so in rescue and the ISO | next, small |
| factory reset | request file + early-boot unit that recreates @home or restores a post-install snapshot of @ (needs such a snapshot to be kept) | next, needs owner decision |
| update into the inactive slot | snapshot @ -> @next, pacman inside it (arch-chroot), switch with the same atomic exchange; a failed or cancelled update then never touches the running system. Same layout | later; hooks and DKMS in a chroot need VM testing |
| tested sets, channels | pin mirrors to a dated snapshot per channel (stable/beta) published with the tools release; sunshine-mirrors is the place | later, needs hosting decision |
| read-only root, /etc overlay with keep list, image updates (rauc/casync), dm-verity | needs a new layout and an image build pipeline, and gives up plain pacman. Only as a separate "Sunshine Atomic" edition for new installs | not now |
| own EFI chainloader | no: GRUB can count on the ESP | no |

Existing installs never need repartitioning for the "now" and "later" rows. The atomic edition would be a reinstall
(sunshine-upgrade keeps /home).

## 4. Implemented: sunshine-bootguard
States in a GRUB environment block `/boot/efi/sunshine/bootstate` (GRUB cannot write btrfs):
`armed -> try1 -> try2 -> try3 -> rollback -> swapping -> rolledback`; a good boot of @ sets `good`.
- `enable`: adds /etc/grub.d/06_sunshine_bootguard and sunshine-bootguard.service, rebuilds and checks grub.cfg, undoes itself on failure.
- `arm` (called by sunshine-update-run before installing): snapshots @ to @sunshine-rollback; records the running kernel, initramfs
  and command line. While an update is unconfirmed the older copy is kept.
- GRUB counts by redefining `load_video`, which only grub-mkconfig's Linux entries call (Windows boots are not counted). `arm` refuses
  if the menu does not call it (GRUB_GFXPAYLOAD_LINUX=text).
- 4th start: GRUB preselects the copy (10 s menu). Once it reaches the desktop, the service exchanges @sunshine-rollback and @ in one
  atomic rename, keeps the broken one as @sunshine-failed, moves nested subvolumes (.snapshots) back. No reboot needed.
- Refuses: not UEFI, not btrfs, root not @, separate /boot, ESP not on /boot/efi, fstab by subvolid, odd command line.

Known limits: needs the person to power off a hung boot (no watchdog; `panic=30` could be added to counted boots); a boot that
reaches the login screen but is broken after login counts as good; boot loader damage on the ESP, or a grub.cfg broken by the
update, is not covered; /home, /var/log, /var/cache are not rolled back; @sunshine-failed and the copy hold disk space until the
next update; no desktop notification after a rollback (journal, and a line at the next update); LUKS untested.

## 5. Migration for existing installs
Both changed files are under usr/local/bin, so the signed tools release (sunshine-toolsync) delivers them. Nothing changes until
`sudo sunshine-bootguard enable`. Off again: `sudo sunshine-bootguard disable`.

## 6. Verification
- test/bootguard.sh: 46/46 on a fake root (fake btrfs/findmnt, real grub-editenv and mv --exchange).
- test/bootguard-grub.sh: 13/13 in grub-emu 2.12 (counting, submenu, Windows entry, 4th boot picks the copy, word splitting, save to FAT).
- By hand, unprivileged, on real btrfs: snapshot leaves an empty stub for a nested subvolume; `mv --exchange` swaps two subvolumes;
  stub removal + move of .snapshots works.
- NOT verified (needs a VM, on the main session's go): real UEFI + GRUB writing the ESP; exchange while / is mounted from the
  swapped subvolume; `btrfs subvolume list -o` on a real top level (needs root); real grub-mkconfig output on an installed system;
  LUKS; hibernation resume.
- VM plan: install, enable, arm, break /etc/fstab or remove /usr/lib/systemd/systemd in @, reset 3 times, check 4th boot, findmnt,
  snapper list; repeat with a broken initramfs; cut power during commit.

## 7. Decisions for the owner
1. Enable by default on new btrfs UEFI installs (after the VM test)? Existing installs: offer through sunshine-doctor?
2. Three failed starts (Valve's number) or fewer?
3. Also arm from a pacman hook (covers plain `pacman -Syu`, UNI, the store), or only sunshine-update?
4. Next step: factory reset, or update-into-@next?
5. Channels with dated mirror snapshots: where to host?
6. A separate image-based edition at all?
