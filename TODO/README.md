# SunshineOS diagnosis package — 2026-11-27

Complete change history and health diagnosis of the system installed on **2026-11-22**, covering all package, configuration and service changes through **2026-11-27 15:33 CET**.

| File | Purpose |
|---|---|
| `system-diagnosis-2026-11-27.md` | **Start here.** Timeline by day, package/config change details (including `pacman.conf` progress bar), health report and prioritised TODO list. |
| `config-changes-2026-11-27.diff` | Unified diff of every text-visible `/etc` change since the "Fresh install" snapshot #1. Secrets (SSH host keys, WiFi passwords, shadow/password files) are excluded. |
| `package-changes-2026-11-27.txt` | Every ALPM event with timestamps: 283 installs, 156 upgrades, 76 reinstalls, 2 removals, plus current package state and orphans. |
| `snapshots-2026-11-27.txt` | All 32 Snapper restore points and their descriptions. |
| `diagnosis-2026-11-27.log` | Raw output of a fresh `sunshine-diagnose` run (performance, disk, SMART-adjacent checks, package integrity, services, boot images, journal errors). |

## Headline findings

* Health: `sunshine-doctor` = **All good**, 3 notes; no failed services; all disks pass SMART; root filesystem 15% full.
* **Action 1:** reboot — kernel/firmware upgraded on 11-27 but the old `7.3.5-zen` kernel is still running.
* **Action 2:** review `/etc/nix/nix.conf.pacnew` (the one pending config update).
* **Action 3:** clean up the stale Timeshift pacman hook (31 harmless `execv` errors in 11-22…24), the incomplete Hyprland payload marker, the second AUR helper and 13 orphan packages.
* Config of note: `/etc/pacman.conf` had **`NoProgressBar` commented out on 2026-11-27 15:05:02**, enabling the package-install progress bar (`ILoveCandy` style kept). `[chaotic-aur]` was added on 2026-11-22 22:58:47.

No active system configuration was changed while producing this diagnosis; only diagnostic logs were read/generated.
