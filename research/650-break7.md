# 650 - Break test round 7 (RC ISO sunshineos-2026.12.23, sha256 af36d384..., main e5de1e30/ef2c6d52)

Scope: what is new since round 6. Method: live VMs at 4 / 3 / 2 GiB, one installed Sol (UEFI, btrfs, 3 GiB), host-side adversarial tests with stubs, static review.
VM rules kept: shared slot lock per run, own port 2320/2321, disks deleted, /home free 116 GB. The lock was held for the whole 300-case matrix of another run for the first hour, so I did NOT repeat the install matrix: it already runs on this ISO (`research/440-results-1223.jsonl`, order file `440-order-1223.jsonl`); only my own installed Sol is in the table.
An interruption left four zero-byte objects in the shared git store; I deleted the empty files and rebuilt the branch from my intact commits (no data of anyone else touched).

## Findings (severity; whether the ISO must be rebuilt for the fix to reach users)

| # | Sev | Finding | Fixed in | Needs ISO rebuild |
|---|-----|---------|----------|-------------------|
| 1 | HIGH | Guided update window hangs for ever: `pacman -Su` still asks "Proceed with installation? [Y/n]" and the window has no keyboard (run reproduced: stuck > 3 min with 2 packages pending). With `CONFIRM=(--noconfirm)` in guided mode the same update finished rc=0 in 94 s. | sunshine-update-run | yes (tools update delivers it to installed systems through sunshine-toolsync/sunshine-base, ISO needed for new installs) |
| 2 | HIGH | `sunshine-doctor --before-update` (and `--json`'s health part in that mode) passed `--skip ...,outdated`; no such check exists (`outdated_system`), so sunshine-health failed with "unknown check" and every health finding was dropped: a critical one (damaged package db) printed nothing and exit 0 instead of 3, the pre-update gate could never stop an update. Reproduced with a broken `/var/lib/pacman/local/x-1-1`; after the fix exit 3. Also `partial_upgrade` (critical, fixed by the update itself) is now skipped before an update. A test now checks every skipped name against sunshine-health's registry. | profile sunshine-doctor | yes (doctor is in the ISO image) |
| 3 | MEDIUM | Secure Boot setup -> undo -> setup left `EFI/BOOT/BOOTX64.EFI` signed with the OLD keys (verified `sbctl verify`: not signed): `fallback_is_ours` was asked after grub-install had rewritten grubx64.efi. Boot path via the fallback loader would be refused with Secure Boot on. Fixed (ask first); verified in the VM. | sunshine-secureboot | yes |
| 4 | MEDIUM | `grub-install --target x86_64-efi` (two words) bypassed the Secure Boot wrapper and left an unsigned GRUB (verified in VM). Reviewers fixed the same on main (ef2c6d52); my tests are kept. | main already | covered by main |
| 5 | MEDIUM | Live session: guided update ended `finish 0`, so the window said "The system is up to date." although nothing was updated. Now exit 3 (needs you). | sunshine-update-run | yes |
| 6 | MEDIUM | Guided run lost its RESULT line after `trap _sun_report_timings EXIT` replaced the guided trap (window fell back on the exit code, so no wrong verdict, but the file contract was broken). Fixed. | sunshine-update-run | yes |
| 7 | LOW | `sunshine-interventions` conditions `pkg=foo>=1.0` / `<=` never matched (read as `>` with version `=1.0`): an intervention using them would be skipped for ever. (Fixed on main at the same time; tests merged.) | main | covered |
| 8 | LOW | `sunshine-downgrade` critical list lacked openssl, libarchive, util-linux, kmod, cryptsetup, btrfs-progs, e2fsprogs, gnupg, sudo, dbus, zstd, xz, ncurses, readline ... (a wrong version breaks pacman or the initramfs). Added. | sunshine-downgrade | yes (tool) |
| 9 | LOW | `sunshine-conflicts` ignored the last row of the replacements table when it has no trailing newline. | sunshine-conflicts | yes (tool) |
| 10 | LOW | `sunshine-health-scan` wrote invalid health.json when a finding contains a backslash or tab (tray widget reads it). Now escaped; state dir/doctor overridable for tests. | sunshine-health-scan | yes |
| 11 | LOW | `sunshine-fix <preset>` without a terminal printed the shell's "/dev/tty: No such device or address" above "Nothing was changed." | sunshine-fix | yes |
| 12 | LOW | Update window: when the helper never starts (no polkit agent) the verdict repeated "The update did not finish." twice. | sunshine-update-gui | yes |
| 13 | LOW | `sunshine-secureboot status` with signing set up and firmware off still told to run `setup`. | sunshine-secureboot | yes |

Open, not fixed (no rebuild decision needed, judgement calls):
- LOW: live session `sunshine-doctor` reports "core packages missing: sunshine-base" as a high problem ("1 problem found") although the ISO ships it as a file in /usr/share/sunshine/pkgs. False alarm only in the live image.
- LOW: `sunshine-downgrade` lists the installed version and newer ones as choices (nothing is "older than installed" filtered).
- LOW: right after a guided run a second run within seconds said "Another Sunshine update is already running." (a child of the first run briefly keeps the lock fd).
- LOW: guided runs print "[y/N] (no answer means no)" lines for questions that are never asked (pacman lock gate), confusing in the window log.
- LOW: Arch-news gate matches any of the last four news items from the last 21 days that mention "manual"/"intervention"; in guided mode there is no override (needs a terminal). Today's feed does not trigger it.
- LOW: GUI "disk too small": the Partitions page lets Next through on a 20 GiB disk; the refusal comes one page later on Swap, first with a swap message ("choose No swap") and after choosing it "The system does not fit ... needs about 30 GiB". Clear enough but one page late.
- LOW: `sunshine-fix reset-audio` exits 1 in a VM without sound card ("dependency job for wireplumber.service failed").
- MEDIUM (design): the preflights of Sirius/Eirwen run `pacman -Sy --needed nix` and Priorus `pacman -Sy` in the live session: a partial upgrade of the live system whose size grows with the age of the ISO. Fine on a fresh ISO, risky for an ISO months old. Ship nix on the ISO or use a throw-away root.
- Release labels: only Sol is `stable`; Sirius is `alpha`; Betelgeuse, Canopus, Capella, Eirwen, Eliz, Midra, Polaris, Priorus, Temple are `beta` in the live flavor metadata. The goal "all Arch suns stable" is therefore not met by metadata.

## Per-area results

| Area | Result |
|---|---|
| Live boot 4 GiB | Plasma up, systemd-analyze 26.6 s (kernel 2.5 + userspace 24.1), 3899 MB total, 1548 used, 2351 available, no failed units |
| Live boot 2 GiB | Plasma up, 26.7 s, 1951 MB total, 1295 used, 655 available, zram swap 975 MB (85 used), no failed units; cow 4 GiB tmpfs |
| Live 3 GiB | Calamares starts (installer launched from the desktop session; as root over ssh with wrong Wayland env it aborts "xcb", harness only) |
| Low-memory Plasma fallback (installed) | static + test_lowmem_session pass (threshold 2300 MB of MemTotal; Sol's session is Plasma so not exercised on the installed VM) |
| sunshine-doctor --json / --before-update | live and installed valid JSON; BUG 2 above; installed clean system: 0 high, 5 low, 1 info, notes duplicated between doctor and health |
| interventions / conflicts / downgrade | live + installed: list/run/dry-run rc 0, README only (no interventions shipped), table empty; downgrade lists archive versions, needs --force for bash; unknown option rc 2; bugs 7-9 |
| fix presets | keyring --yes OK, reset-snapper --yes-delete-snapshots deleted 12 points and set Snapper up again (config exists, snapshots work, GRUB menu still has snapshot entries), reset-audio rc 1 in a VM without sound; no preset acts without a yes or a terminal |
| Secure Boot (dry-run) | status/setup/undo --dry-run print the exact grub-install/sbctl commands; ESP not mounted in live -> exit 3 |
| Secure Boot (installed VM, firmware without SB) | setup --yes: keys, GRUB with modules, 3 files signed; kernel reinstall re-signs by hook; rebooted into SDDM with the signed GRUB; undo works; bugs 3, 4, 13 |
| Secure Boot OVMF script (`test/secureboot-vm.sh`) | setup/GRUB/sign/firmware-variable checks PASS (5/5); stage A (start under SB) failed with the host zen kernel as SB_KERNEL; rerun with the ISO's own kernel queued behind the matrix, see end of file |
| Live drivers | GRUB shows NVIDIA/open-driver entries only when an NVIDIA device is found (hidden in QEMU, by design); `sunshine-live-nvidia start` without a card: modprobe error, message, falls back to nouveau, desktop stays up; the BIOS menu always lists them |
| Guided update (installed Sol, online) | real run rc 0, 94 s, 18 STEP lines; offline rc 1 with ISSUE "not connected"; held pacman lock rc 1 "Another update or install is running"; damaged package db now stops via doctor (exit 3) |
| Install, Sol UEFI btrfs 40 GiB, text installer | PASS, installed disk boots to SDDM, login works (my case) |
| Installs for other suns / BIOS / ext4 / LUKS | not repeated here; use `research/440-results-1223.jsonl` (coordinator matrix on this ISO). 63 earlier PASS rows are for the 12-22 ISO |
| Preflight, offline (Calamares selection paths) | Midra: "Midra installs Gentoo over the network ... disk has not been changed" (1 s); Temple: same style for templeos.org (0 s); Sirius/Eirwen (nix preflight): "needs internet access" (0 s); Priorus: "package databases could not be refreshed" after 43 s (mirror timeouts); Sol: no-op |
| Install-time failures | disk too small: refused on the Swap page in the GUI (matrix covers the text installer); no network: see preflights; wrong password: not driven (matrix has empty-password) |

## Tests
Branch break7 (6 fixes + this file) on origin/main ef2c6d52; full suite: 1233 passed, 4 failed in the combined run: `test_visuals::test_manifest_matches_the_shipped_logos_and_the_branding` fails identically on origin/main (known); the other three (`test_desktop_tools` x2, `test_initcpio_dropins`) pass alone and on origin/main, they failed only under the parallel VM load of the full run.
