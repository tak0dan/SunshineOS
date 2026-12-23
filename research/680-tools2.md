# 680 - Tools round 2 (senior/tools2): update notifier v2, scx, rescue entry, chroot detection, hooks audit

Date 2026-12-23. All on origin/main (fast-forward), full suite 1278 passed, only the known `test_visuals` manifest failure. Nothing published.
Upstream read (shallow clones in /var/tmp/tools2-up, untrusted, never run, deleted): cachy-chroot, CachyOS-PKGBUILDS (cachyos-hooks), garuda pkgbuilds (garuda-hooks), EndeavourOS PKGBUILDS (hooks).

## Done
| # | What | Files / tests |
|---|---|---|
| 8 | **One update notification**: pending updates, new release, Arch news that name an *installed* package (whole-word match, 14-day window, announced once, feed cached 6 h and kept for offline, no network on a metered link), orphans, `.pacnew` count, restart flag (ignored when the machine rebooted since). Waits while pacman holds `db.lck` and on battery under 15 %. Buttons Update / What's new / Later. `sunshine-update-notify` now just execs the notifier (it was a second copy). | `lib/sunshine/sunshine_notices.py`, `sunshine_news.py` (`arch_news(ttl=)`), `sunshine-update-notifier`, `test_update_notices.py` (10), uk/es/de/fr strings |
| 12 | **scx**: `sunshine-performance scx status|list|set NAME|off`. Needs `/sys/kernel/sched_ext` and the installed `scx-scheds`; only names the package ships (helpers like `scx_loader` excluded); writes `/etc/default/scx` between a `# SUNSHINE` marker, refuses a file the user edited (`pacman -Qii` modified); `on` never starts one; profile `off` removes ours. Status prints an honest note: **not measured by Sunshine** (can help frame times in some games, hurt others). | `sunshine-performance`, `test_performance_profile.py` (+9) |
| 15 | **Rescue entry** (spec 160-specs/cachyos-rescue-entry.md): image path is what the boot loader sees (btrfs `/@/...`, own subvolume or mount, separate /usr, LUKS), snippet and menu written beside, `sh -n` + `grub-script-check`, then renamed; grub.cfg only replaced by a checked file; ESP kernel/initramfs pair kept and restored on failure; second run changes nothing; snapshot/overlay boots refused. ESP staging adapted from cachyos-recovery (GPL-2.0-or-later) with notice. The generated entry was also accepted by the real `grub-script-check`. | `sunshine-rescue-boot`, `test_rescue_boot.py` (12) |
| 15b | **chroot auto-detect** (cachy-chroot, BSD-3, notice shipped in `/usr/share/licenses/sunshine-base/`): LVM and RAID brought up (before and after LUKS), systems found in any btrfs subvolume (snapshots skipped), fstab `/dev/mapper/NAME` resolved through `/etc/crypttab` to the container the tool opened. ZFS not ported. | `sunshine-rescue`, `test_rescue_detect.py` (6) |
| hooks | **Audit** (below), restart hook covers `linux-cachyos*/xanmod/lqx/tkg/mainline`, `systemd*`, `xorg-server*`, `xf86-video-*`, VirtualBox; new `98-sunshine-sync.hook` (Garuda syncs after a transaction; a power cut after an update must not leave a half-written kernel); lint test for every shipped hook. | `test_pacman_hooks.py` (5) |

## Hooks audit
| Hook idea | Garuda | EndeavourOS | CachyOS | Sunshine |
|---|---|---|---|---|
| reject transactions from a snapshot | 01-snapshot-reject | - | - | sunshine-pacman-guard (00-snapshot-reject) |
| snapshot before/after | grub-btrfs, snapper | - | - | sunshine-snapshot pre/post |
| orphans / foreign / pacnew notice | 3 hooks, always print, no de-dup | - | - | pacman-guard `report` (prints only new pacnew files) + desktop notice (new) |
| restart notice | - | eos-reboot-recommended | cachyos-reboot-required | 92 hook, only if the running system changes; list widened |
| os-release / lsb branding | yes | yes | yes | 90-sunshine-identity |
| sync after transaction | zzz_post | - | - | **new** 98-sunshine-sync |
| mirrorlist rank on mirrorlist package update | - | eos-rankmirrors.hook | rate-mirrors hook | not added: `sunshine-mirrors` keeps user lines on purpose; ranking is a user action |
| plymouth initramfs | - | - | yes | n/a (no plymouth) |
| nvidia initramfs fix | - | eos-nvidia-fix | - | 93-sunshine-nvidia-initramfs |

## Not done, and why
- **Kernel manager**: already exists (`sunshine-kernel` list/available/install/remove/default/rebuild with headers, driver modules, grub refresh); no `codex/*` branch touches it. Nothing duplicated. AUR-built kernel options (CachyOS Qt manager) not added.
- **chwd-style profiles**: `sunshine-hwdetect` is a separate repo (`repos/sunshine-hwdetect`, plan/apply with profiles.toml); a per-profile `list/remove` belongs there and removal of GPU drivers is boot-risky; not started.
- **VM test of the `/@/` GRUB loopback**: host tools (grub-mkstandalone, OVMF, mkfs.btrfs --subvol) were prepared in /var/tmp/tools2-vm, but the VM slot was busy; the claim "GRUB resolves `/@/...`" rests on the same convention as `sunshine-bootguard` plus unit tests, **not an emulated boot**. #14 bootloader choice untouched (Codex).
- No VM run of the notifier either (unit tests with stubs only).

## Versions to publish
- `sunshine-base` 0.9-95 -> **0.9-96** (stage-base now ships `sunshine_notices.py` and the cachy-chroot licence; rescue-boot, hooks, notifier, rescue, performance come with it)
- a new signed **tools release** delivers sunshine-rescue, sunshine-performance, sunshine-update-notifier and the lib to installed systems; the hooks and sunshine-rescue-boot are in base only.
