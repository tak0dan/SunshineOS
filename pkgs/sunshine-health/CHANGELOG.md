# Changelog

## 2.1.0
- Fix registry (`fixes.py`): every issue has an ORDERED ladder of repair strategies. The engine tries a rung, runs the check again, and stops at the first rung that clears it; a rung that fails or does not verify hands over to the next. The last rung is always manual and prints the exact commands. `sunshine-health ladders`, `explain ID` and `--json` (`fix_id`, `ladder`) show them; `export-fixes DIR` writes the registry as `fixes.d` TOML for the care engine.
- Ladders for package database/lock/dependencies, pacman.conf, repositories, keyring (refresh, init, cache, rebuild beside the old), mirrors (rank, uncomment, static), partial upgrade, package cache, disk space, journal, time, kernel/initramfs (boot-rebuild, reinstall, mkinitcpio, boot-repair), boot menu, microcode, restore points, failed units, display manager, network, drivers.
- A rung that needs a command that is missing installs the providing package, or is skipped with the package's name; rungs that need the internet are skipped offline (`SUNSHINE_HEALTH_OFFLINE=1` forces it).
- Rungs not marked safe always ask (or need --yes). New `--domain packages|keyring|mirrors|boot|filesystem|services|drivers` (used by `sunshine-fix first-aid`).
- New checks: `restart-needed` (services using replaced libraries; login, session and bus services are only ever reported, never restarted under a desktop) and `reboot-pending` (kernel, systemd, glibc, dbus, microcode upgraded since boot).

## 2.0.0
- Rewritten from scratch. Every check is listed with what it examines, why it matters, the evidence, the reasoning and, for a check that does not apply, the exact reason; no more one-line summary.
- About 70 checks in ten categories, run in parallel with per-check time budgets (a quick run takes seconds).
- New FILESYSTEM category: Btrfs counters/scrub/allocation/quotas/snapshots, ext4/XFS/FAT state, fragmentation with defragmentation risk, SMART/NVMe, kernel-log errors, TRIM, LUKS/LVM, offline checks with guarded repairs.
- `list`, `run`, `explain`, `--issues`, `--brief`, `--json`, `--dry-run`; before/after comparison used by `sunshine-doctor`.
- Removed: `--transform`, `--rollback`, `--status`, `--cpu-temp`, `--optional`, the old licence notice. Licence: GPL-3.0-or-later, tak0dan.
