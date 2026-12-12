# Test plan for ISO 13.4.7.1.16 (for the tester: a Copilot session on the laptop)

Rules: test VMs only (QEMU, one at a time, overwrite the disk each test, delete disks when done; free workspace, never 4/6/9 of the desktop). Never touch signing keys, never push to the AUR, never publish releases. Commit only the report (below) to GitHub as tak0dan, no AI attribution. Report honestly: what ran, the real output, what did not run. Fixes are NOT yours to make in the product: file each defect in the report with exact steps, expected, actual, log excerpt; the senior fixes.
Test disk: at least 40 GB sparse (Betelgeuse with all moons needs ~35 GB). Memory 4 GB minimum.

## 1. Install matrix (graphical installer = Calamares, then boot the installed system)
| # | Sun | Firmware | Notes |
|---|-----|----------|-------|
| 1 | Sol | UEFI | default choices; btrfs, erase disk |
| 2 | Sirius | UEFI | Nix tools present, `sunshine-declare` works |
| 3 | Betelgeuse, 0 moons | UEFI | Steam console session, read-only /usr, snapshots |
| 4 | Betelgeuse, all 7 moons | BIOS | luna io titan europa ganymede triton antares (passed on 1.15 unattended; repeat in the GUI) |
| 5 | Capella | UEFI | Titan/rust packages install |
| 6 | Polaris | UEFI | firewall rules |
| 7 | Canopus | UEFI | `sunshine-devvm`, `sunshine-hack`, docker present |
Per install check: installer window fits 1024x768 (Install button reachable), Summary page shows EFI/system/swap (BIOS note in BIOS), install completes, first boot reaches the login, `systemctl is-system-running` = running (list failed units), `sunshine-sanity`, `sunshine-doctor`, `sunshine-health --check`, `suspcheck status`, boot guard armed, `pacman -Dk`, `sunshine-update` runs to the end and leaves nothing pending.

## 2. Tools (each tool and each feature; one line of evidence each)
List with `ls /usr/bin/sunshine-* /usr/local/bin/sunshine-*`; run every tool with `--help` and its main safe action: update, snapshot (create/list/delete a restore point), rollback from the boot menu, kernel (list/switch), drivers, backup, readonly, secureboot status, identity, support report (check no personal data), factory-reset (only in a throwaway VM, last), rescue, fix-pacman, toolbox/GUI entries start, visuals, welcome. `suspcheck`: scan a clean recipe (pass), a recipe with `curl | sh` (block/ask), a source URL on a `.ru` host (block, sudo password to override), a maintainer address on a `.ru` domain (alert only), paru and yay hooks if installed; `suspcheck-gui` opens. `sunshine-health --check/--fix`; `--transform` ONLY in a throwaway Arch container/VM.

## 3. Update mechanism
From a 13.4.7.1.15 install: run the update against the real channel; and against a fake local repo (python -m http.server over a copy of the channel with a higher sunshine-base): result must be: installed, user-edited configs kept (`/etc/sunshine/snapshots.conf` with a custom line), `.pacnew` listed for review, `pacman -Dk` clean, no unit failed afterwards.
Merge-conflict analogue: edit a packaged config in /etc, ship a changed version in the fake repo, update: the user's file must survive and the new one must be `.pacnew` (or merged by the tool), never silently overwritten. Same for a file the user deleted.

## 4. Limits and extreme cases
Disk almost full during an update (fill with fallocate): clear error, no half-installed state. Network cut mid-download: update can be rerun. Kill the update with SIGTERM mid-transaction: lock cleared next run, `pacman -Dk` clean. Corrupt initramfs (random data): boot guard rolls back by itself after the configured failed boots WITHOUT manual reboots (fix under test on 1.16). The boot guard needs UEFI and btrfs: on ext4 and BIOS installs `sunshine-bootguard enable` must refuse with a reason ("the system is not on btrfs" / "it needs UEFI") and a corrupt initramfs is NOT rolled back automatically; those installs are recovered with the GRUB fallback initramfs entry, the repair-mode entry or the live medium's "Repair an installed system". The ext4 and BIOS installs are refused by design, so test them for the refusal and the manual recovery, not for the rollback. SSH is not enabled on an installed desktop: after the first boot log in on the display, then use `qvm.py user-ssh PASSWORD` (never type into the GRUB menu: the letter e opens its edit mode). Small screens 800x600 for the installer. 2 GB RAM VM: installer still completes or says clearly why not. Install onto a 20 GB disk with Betelgeuse + moons: installer must warn about space.

## Report
Write `reports/TEST-REPORT-1.16-<date>.md` in the SunshineOS repository on a branch named `test-report-1.16` (not main): table of every test above with PASS/FAIL/NOT RUN, evidence lines, and a numbered defect list (severity high/medium/low). Push the branch. Tell the owner the branch name.
