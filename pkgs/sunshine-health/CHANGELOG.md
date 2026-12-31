# Changelog

## 2.1.0-8
- `restart-needed`: unit names with a colon (`dbus-:1.2-org.kde.kdeconnect@0.service`) are no longer cut off; units of a user's own manager are restarted through that manager (not the system one); desktop session units are only reported. One failed restart no longer stops the others, and each failure is listed.
- Questions: a short card with `d` for the full one (the log keeps the full one), typed-ahead input is discarded, default stays No.
- After a repair run in a terminal every item that is still open is offered again: retry, details (read-only commands, explained), or skip. Not with `--yes`, `--json`, `--non-interactive` or without a terminal. New command `followup REPORT` (used by `sunshine-doctor`).

## 2.1.0-7
- A confirmation card before EVERY repair rung (`cards.py`, the one place for risks, how to examine and how to roll back, plus a test that fails when a repair has no card): 1 the problem, 2 the exact commands, 3 the risks, 4 how it is fixed and the fallback rungs, 5 read-only commands to look at it first, 6 how to roll back (or "cannot be undone"). Then `[y/N]`. `--yes` is the explicit consent: no question, but the whole card is printed and written to `/var/log/sunshine-health.log`. With no terminal (or `--non-interactive`) and no `--yes` nothing is applied; the skip text "no terminal to ask on" appears only then.
- A plain `sunshine-health` in a terminal, as root, offers to go through the repairs it found (y/N); `--check`, `--json`, `--brief`, `--issues` never do. `sunshine-doctor --fix` (and the health step of `sunshine-update-run`) run sunshine-health un-captured in a terminal so the cards and questions are visible; `sunshine-doctor --yes` / `SUNSHINE_ASSUME_YES` consent to all.
- `fs-inventory` and the other filesystem checks ignore loop devices and mounts under /tmp, /var/tmp and /run (a scratch or test mount is not the system's storage); a real read-only filesystem is still high.
- `fs-btrfs-allocation`: the ladder starts with `balance -dusage=0 -musage=0` (drops only empty chunks, needs no scratch space), then `-dusage=10`, then `-dusage=30`; the old `-musage=10` step that failed with ENOSPC at about 1 GiB unallocated is gone.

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
