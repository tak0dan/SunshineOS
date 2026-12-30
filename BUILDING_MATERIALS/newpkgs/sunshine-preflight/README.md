# sunshine-preflight

Read-only checks that must hold before a system update: not booted from a restore point, free space, pacman lock, package database, keyring
age, a kernel that would update without its prebuilt NVIDIA module, battery, internet over HTTPS (never ping only), sudo lockout.

```
sunshine-preflight                    # 0 fine, 1 warnings, 2 blocker
sunshine-preflight check --json       # for the toolbox and the updater, with the time each check took
sunshine-preflight run -- CMD ...     # check, then run CMD with sleep and shutdown held back (systemd-inhibit)
```

The free-space and NVIDIA checks follow the idea of the EndeavourOS updater; the sleep inhibitor follows another distro Update. The code is new.
Tests: `tests/run.sh`.

## Only what exists on this machine

Every check is registered with an `applies` function (`@registered(name, applies)`; leaving it out is a `TypeError`, and a test covers it). A check that does not apply (no battery, no prebuilt NVIDIA module, root not Btrfs, no keyring package ...) is not shown and never counts as ok. `sunshine-preflight -v` adds one dim line naming the skipped checks and why; `--json` reports them with state `na`. Facts (installed packages, root filesystem, pending updates) are read once per run.
