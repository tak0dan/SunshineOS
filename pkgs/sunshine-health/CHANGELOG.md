# Changelog

## 2.0.0
- Rewritten from scratch. Every check is listed with what it examines, why it matters, the evidence, the reasoning and, for a check that does not apply, the exact reason; no more one-line summary.
- About 70 checks in ten categories, run in parallel with per-check time budgets (a quick run takes seconds).
- New FILESYSTEM category: Btrfs counters/scrub/allocation/quotas/snapshots, ext4/XFS/FAT state, fragmentation with defragmentation risk, SMART/NVMe, kernel-log errors, TRIM, LUKS/LVM, offline checks with guarded repairs.
- `list`, `run`, `explain`, `--issues`, `--brief`, `--json`, `--dry-run`; before/after comparison used by `sunshine-doctor`.
- Removed: `--transform`, `--rollback`, `--status`, `--cpu-temp`, `--optional`, the old licence notice. Licence: GPL-3.0-or-later, tak0dan.
