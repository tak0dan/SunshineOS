# sunshine-health behaviour specification

Written for the clean-room rewrite of `sunshine-health` (version 2.0.0). It records what the tool must do for its callers and what it must report;
the implementation is original (the previous implementation was removed, together with its licence notice and package metadata).

## What the old tool was used for (areas only)
The previous tool covered: pacman database and lock, keyring, mirrors, `.pacnew` files, partial upgrades, orphan packages, missing package files,
kernel images and initramfs, boot loader files, microcode and firmware, NVIDIA/DKMS, disk space, memory/swap, time sync, SMART, services, and
converting an Arch system to Sunshine OS (`--transform`, `--rollback`, `--status`). It printed one summary line (`N/M checks run in S seconds`) and
a list of problems by severity, without saying what each check had examined or why a check was skipped.

## Contract for callers (kept)
* Command: `sunshine-health` (`/usr/bin`), package `sunshine-health`, pacman hook `97-sunshine-health-partial.hook` which keeps
  `/var/lib/sunshine/partial_upgrade` current (read by the checks, written by `sunshine-health-hook`; `sunshine-install-tidy` clears it).
* `--check` (default, read only), `--fix`, `--json`, `--only`, `--skip` (comma separated ids), `--ask`, `--yes`, `--forcetty`, `--ignore-live`, `--list-checks`.
* Exit codes: 0 healthy, 1 problems remain (an issue of severity above `info`), 2 wrong usage or refused, 3 something could not be verified, 130 interrupted.
* Files: writes `/var/lib/sunshine/health.json` (`problems`, `warnings`, `first`, `checked`) after `--fix`; log `/var/log/sunshine-health.log`;
  state `/var/lib/sunshine/health/` (`last-fix.json`, `fsck-scheduled.json`); lock `/run/sunshine-health.lock` during repairs.
* Callers: `sunshine-doctor` (before/after flow below), the health timer (`sunshine-health-scan` runs the doctor), `sunshine-install-tidy` (pacman.log marker),
  tests of the pacman HoldPkg list and mirror callers.
* Dropped on purpose: `--transform`, `--rollback`, `--status` (system conversion is done by the converge tooling, not by a health checker).
  `--cpu-temp` (unreliable) and `--optional` are gone.
* Environment for tests: `SUNSHINE_HEALTH_ROOT` (fake root), `SUNSHINE_HEALTH_PATH` (directory of command stubs: only these commands exist).

## Report format (new)
Every check is listed with: id and name, what it examines, why it matters, result (`ok`, `issue`, `not-applicable`, `could-not-run`),
the reasoning (what was looked at, the value found, the rule applied), evidence lines, and for issues: severity, cause, fix and whether `--fix`
can apply it. A `not-applicable` check states the exact reason (`no NVIDIA GPU detected`, `the root filesystem is ext4, not Btrfs`).
A check that crashes, times out or lacks permission is `could-not-run` and is never counted as healthy (exit 3). The summary gives counts by result, issues
by severity, time and the slowest checks. `--json` carries the same content (schema 1). Subcommands: `list`, `run ID...`, `explain ID`, `todo FILE`,
`compare BEFORE AFTER`, `doctor-lines FILE`; `--issues` and `--brief` shorten the text.

## Execution model
Checks are small functions with an applicability predicate that explains itself, a time budget and independent execution. At most 8 run in parallel;
a check that exceeds its budget is reported `could-not-run`, and command timeouts are capped by the remaining budget. Deep checks (`--deep`) are
reported `not-applicable` in a quick run and say so.

## Repairs
`--fix` makes a restore point (`sunshine-snapshot`) when possible, shows the commands, runs them (`--dry-run` only shows), logs each, runs the repaired
checks again and reports `fixed`, `failed` (with the error), `skipped` (needs `--yes`, a terminal, or typed text) or `manual`. Risky steps need `--yes`;
`btrfs check --repair` needs a typed confirmation and refuses a mounted device. Nothing destructive runs on a mounted filesystem.

## sunshine-doctor flow
1. With `--fix` the doctor first shows its own findings (a check-only pass) and runs `sunshine-health --json` (quick unless `--deep`); the issues become the to-solve list
   (severity and fix each) before anything is changed.
2. It repairs (its own repairs, then `sunshine-health --fix`; `--dry-run` shows the health commands only).
3. It runs `sunshine-health --json` again and prints the comparison: found, fixed, still open with the reason (reboot, rescue, user decision, the error of a failed fix),
   new issues, could-not-verify, and the time of both runs. What remains open becomes the doctor's findings, so the exit code (0 or 1, as before) reflects it.
4. `sunshine-doctor --json` keeps the v2 format (`status`, `counts`, `issues`, health merged in) and adds `health.comparison` (the before/after) when `--fix` is given. `sunshine-doctor fs [--deep] [--fix]` runs only the filesystem category.

## Filesystem category (deep checks with repair)
Per mounted filesystem (Btrfs, ext2/3/4, XFS, FAT) with LUKS/LVM awareness: Btrfs device counters, scrub (started in the background only with `--deep`, status and
result read later; errors found/corrected/uncorrectable and file names from the kernel log), allocation and profiles (single metadata is called out), quotas,
snapshot count; ext4 state/error count with a boot-time check scheduled by `tune2fs` and the old setting restored afterwards; ext4 `e4defrag -c` score; XFS
fragmentation factor; FAT dirty bit; fragmentation by `filefrag` on a bounded sample of large files with the share fragmented and the defragmentation risk
(no defrag offered on SSD/NVMe; on Btrfs with snapshots the step carries the space warning and needs confirmation); SMART/NVMe log; kernel log I/O,
checksum and filesystem errors; TRIM; offline read-only checks (`btrfs check --readonly`, `e2fsck -fn`, `xfs_repair -n`, `fsck.vfat -n`) only for unmounted
devices - when everything is mounted the check says it is not applicable and how to run it from `sunshine-rescue`.

## Check list (68 checks)
| id | category | name | applies when | repair |
|---|---|---|---|---|
| `pacman-lock` | packages | Package database lock | installed system with pacman | yes |
| `pacman-db` | packages | Package database files | installed system with pacman | no |
| `pacman-deps` | packages | Dependency consistency | installed system with pacman | no |
| `pacman-conf` | packages | pacman configuration and HoldPkg | installed system with pacman | yes |
| `pacnew` | packages | Unmerged configuration files | installed system with pacman | yes |
| `partial-upgrade` | packages | Partial upgrade | installed system with pacman | no |
| `orphans` | packages | Unused dependencies | installed system with pacman | no |
| `changed-files` | packages | Missing package files | installed system with pacman (deep only) | yes |
| `sunshine-base` | packages | sunshine-base version | installed system with pacman and sunshine-base | no |
| `aur-helper` | packages | AUR helper | installed system with paru or yay | no |
| `flatpak` | packages | Flatpak | installed system with flatpak | no |
| `package-cache` | packages | Package cache size | installed system with pacman | yes |
| `repo-order` | repositories | Repository order | installed system with pacman and sunshine-base's repo_order.py | yes |
| `sunshine-repo` | repositories | The [sunshine] repository | installed system with pacman | no |
| `keyring` | repositories | Package signing keys | installed system with pacman | yes |
| `mirrors` | repositories | Mirror list | installed system with pacman | no |
| `initramfs` | boot | Kernel images and initramfs | runs on an installed system (not the live medium, WSL or a container) | yes |
| `running-kernel` | boot | Running kernel matches installed modules | runs on an installed system (not the live medium, WSL or a container) | no |
| `bootloader-entries` | boot | Boot menu entries | installed system with a GRUB or systemd-boot configuration | yes |
| `grub-btrfs` | boot | Snapshots in the boot menu | installed system on Btrfs with grub-btrfs | yes |
| `bootguard` | boot | Boot guard | installed system with sunshine-bootguard | no |
| `esp` | boot | EFI system partition | installed UEFI system | no |
| `secure-boot` | boot | Secure Boot state | installed UEFI system | no |
| `microcode` | boot | CPU microcode | installed physical machine | yes |
| `fstab` | boot | fstab entries | always | no |
| `disk-space` | storage | Free disk space | runs on an installed system (not the live medium, WSL or a container) | no |
| `inodes` | storage | Free inodes | runs on an installed system (not the live medium, WSL or a container) | no |
| `readonly-root` | storage | Root filesystem writable | runs on an installed system (not the live medium, WSL or a container) | no |
| `restore-points` | storage | Restore points | installed system on Btrfs with snapper | yes |
| `fs-inventory` | filesystem | Filesystems and layers under them | installed system with a mounted vfat/ext3/ext4/btrfs/xfs/ext2 filesystem | no |
| `fs-btrfs-devstats` | filesystem | Btrfs device error counters | installed system with a mounted btrfs filesystem | yes |
| `fs-btrfs-allocation` | filesystem | Btrfs space allocation | installed system with a mounted btrfs filesystem | yes |
| `fs-btrfs-scrub` | filesystem | Btrfs scrub (data and metadata checksums) | installed system with a mounted btrfs filesystem | yes |
| `fs-btrfs-qgroup` | filesystem | Btrfs quota groups | installed system with a mounted btrfs filesystem | yes |
| `fs-btrfs-timers` | filesystem | Btrfs maintenance timers | always | yes |
| `fs-btrfs-snapshots` | filesystem | Btrfs snapshots | installed system with a mounted btrfs filesystem | no |
| `fs-fragmentation` | filesystem | File fragmentation | always | yes |
| `fs-ext-state` | filesystem | ext2/3/4 state and error counts | installed system with a mounted ext3/ext4/ext2 filesystem | yes |
| `fs-ext-fragmentation` | filesystem | ext4 fragmentation score | always (deep only) | yes |
| `fs-xfs` | filesystem | XFS fragmentation | always | yes |
| `fs-vfat-dirty` | filesystem | FAT (EFI partition) dirty flag | installed system with a mounted vfat filesystem | yes |
| `fs-offline-check` | filesystem | Offline filesystem check (btrfs check, e2fsck, xfs_repair, fsck.vfat in read-only mode) | always (deep only) | yes |
| `fs-drive-health` | filesystem | Drive health (SMART / NVMe log) | installed physical machine with smartctl and a disk | no |
| `fs-kernel-log` | filesystem | Kernel log: I/O and filesystem errors | always | no |
| `fs-trim` | filesystem | TRIM / discard | installed system with a mounted filesystem on a device that supports TRIM | yes |
| `fs-stack` | filesystem | LUKS and LVM layers | installed system with a LUKS or LVM layer | no |
| `memory` | memory | Available memory | always | no |
| `swap` | memory | Swap and zram | always | no |
| `hibernation` | memory | Hibernation consistency | installed system whose kernel command line has resume= | no |
| `failed-units` | system | Failed services | installed system with systemd running | no |
| `journal-errors` | system | Errors in the journal | always | no |
| `journal-size` | system | Journal size | always | yes |
| `time-sync` | system | Clock synchronisation | always | yes |
| `display-manager` | system | Display manager | installed system with a graphical default target | no |
| `sessions` | system | Desktop session files | always | no |
| `user-files` | system | User session files | runs on an installed system (not the live medium, WSL or a container) | no |
| `locale-host` | system | Locale and hostname | runs on an installed system (not the live medium, WSL or a container) | no |
| `coredumps` | system | Recent crashes | installed system with coredumpctl | no |
| `gpu-driver` | graphics | Graphics driver in use | installed system with lspci and a PCI GPU | no |
| `nvidia` | graphics | NVIDIA driver | installed system with an NVIDIA GPU | no |
| `hybrid-graphics` | graphics | Hybrid graphics | installed system with two GPUs | no |
| `dkms` | graphics | DKMS modules | installed system with dkms | yes |
| `network` | network | Network route and DNS | runs on an installed system (not the live medium, WSL or a container) | no |
| `sun-identity` | sun | Sun identity | installed Sunshine system | yes |
| `sun-moons` | sun | Moons (add-on sets) | installed Sunshine system | no |
| `sirius-nix` | sun | Nix (Sirius) | installed Sunshine system whose sun is sirius | no |
| `portage` | sun | Portage (Priorus, Midra) | installed Sunshine system whose sun is priorus or midra | no |
| `temple` | sun | Temple image | installed Sunshine system whose sun is temple or asmodeus | no |

## Rendering
The report is drawn through the shared `sunshine_ui` library (look of sunshine-update) when it is installed (`/usr/lib/sunshine`), otherwise by a small built-in renderer with the same content.
