# sunshine-upgrade

Upgrades an installed Sunshine OS in place, from the live system, keeping the user data. Used by the "Upgrade" page of the installer.

## The installer page

1. Upgrade or install from scratch, and which system. 2. The packages to keep. 3. The accounts (keep or merge) and the new account.

## What happens

1. `detect` finds installed Sunshine OS systems, mounting every candidate read-only.
2. Nothing is formatted or deleted. On btrfs the old `@`, `@cache` and `@log` subvolumes are renamed and new ones created; `@home` stays.
   On ext4 every top-level folder except `home` moves into `/.sunshine-old-DATE`.
3. The normal Sunshine installer installs the new system into that space. It never writes to `/home` except for the new account.
4. A new account is always created.
5. People of the old system are either **preserved** (same name, uid, password, groups, home) or **merged** into the new account:
   folders with the same name become one, every file gets the owner's name (`report (alice).pdf`), hidden settings go to
   `~/Merged settings/<name>/` unchanged.
6. Host name, time zone, language, keyboard, network connections, SSH host keys and your extra drives in `/etc/fstab` are carried over.
   The flavor (Sol, Sirius) stays what it was, and on Sirius your `/etc/sunshine/declarative.toml` is kept.
7. The packages you ticked are installed from the repositories; the rest (AUR, or no network) at the first update by `sunshine-sources`.
   Ticked `sunshine-app-*` apps are recorded in `/var/lib/sunshine/installer-apps.json`; the first update adds no other apps.

Every move is written to a journal on the upgraded disk first. If any step fails, the journal is replayed backwards and the old boot loader
reinstalled. `sunshine-upgrade rollback DEVICE` does the same later.

## Limits

* Encrypted systems are refused.
* Rolling back a *merge* on a separate `/home` partition is not automated (the journal lists every move).
* Other system-wide changes you made in `/etc` are not copied; they stay in the old system's folder or subvolume.
* This is not a backup. Back up what you cannot lose.

## Plan file

```json
{"device": "/dev/sda2", "users_mode": "preserve", "new_user": "neo", "password_file": "/run/secret", "packages": ["steam"]}
```

`calamares/sunshineupgrade/` is the installer page; it is compiled into the Sunshine build of Calamares. Tests: `tests/run.sh`.
