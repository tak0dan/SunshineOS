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
