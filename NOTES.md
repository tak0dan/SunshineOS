# Follow-ups: database password and SDDM login theme

Both are implemented in this checkout; the tests in `test/` cover the pieces that run on the live machine (fake `mysql`, fake root).

## 0. PACKAGING POLICY

Avoid packaging in wrappers - packages have to be pre-packaed from their original sources with version lowered to n-1.

## 1. The MariaDB user is created with a password asked during installation

- `pkgs/calamares/sunshinedbpass/` (new Calamares view module, `pkgs/calamares/PKGBUILD` copies it into Calamares' modules): asks for the
  database password twice, only when a database app (`sunshine-app-mysql-workbench`) was ticked, and writes only the `mysql_native_password`
  hash of the password to `/run/sunshine-installer/db-auth` (`0600`, directory `0700`). Nothing is written to global storage, the module log or
  the screen; the widget only ever holds the password with echo off and saves the hash.
- `usr/lib/calamares/modules/sunshineapps/main.py` (`hand_over_secret`): moves that hash into the installed system
  (`var/lib/sunshine/secrets/mariadb-user`, root-only) when a database app was ticked, and removes the live copy even when the handover fails.
- `usr/share/sunshine/apps-setup/db-secret.py`: the deferred ask (first update, no tty on the install flow) - prompt on `/dev/tty`, no echo, hash to a
  file, exit 75 when nobody is there to ask.
- `usr/share/sunshine/apps-setup/mariadb-user.sh`: creates the account `WITH` the hash (`IDENTIFIED BY PASSWORD '<hash>'`), SQL over stdin (never a
  command line), hash file deleted after success, kept for a retry when the server is not up yet, SQL errors redacted (`<hidden>`).

Offline installs: the root-only hash file survives until the first update, when the database setup runs and deletes it; without a hash the user is
asked again on the terminal.

Tests: `test/test_db_password.py` (hash, ask, handover into the root-only file, fake `mariadb`/`mysql`, PTY).

## 2. Converting an Arch system: the Sunshine SDDM login theme

- `sunshine-sddm-theme` (shipped from `overlay/system/usr/local/bin/` and `profile/airootfs/usr/local/bin/`, identical): `apply` writes
  `/etc/sddm.conf.d/zz-sunshine-theme.conf` with only `[Theme] Current=sunshine-sunrise` (package `sunshine-sddm-sunrise`; refused when
  the theme is not installed; our own drop-in naming the retired `sunshine` theme is replaced without a backup); the file that currently wins is backed up as
  `<file>.pre-sunshine` first, the rest of the login settings (autologin, sessions, other keys) are never rewritten,
  `check`/`status`/`--dry-run`/`undo` (restore the backup, else remove the drop-in) exist, re-runs are no-ops and symlinked drop-ins are refused.
- `sunshine-converge` (`--convert`, in the sunshineos-repo checkout; `--theme-only`, `--root` for tests) calls that helper as step 6.

Tests: `test/test_sddm_theme.py` (fake root), plus the same suite in the sunshineos-repo checkout.

## Not done

- No ISO, no package build, no live system or VM tests; `bash -n`, the unit tests and `test/static.sh` are the verification so far.
- The theme step only runs for SDDM; `sunshine-converge` warns when another display manager is enabled.
- The theme itself is the `sunshine-sddm-sunrise` package (`pkgs/sunshine-sddm-sunrise`); this selects it. The old `sunshine`
  theme directory is still shipped, unselected, so that upgraded systems that name it keep a login screen.
- `src` and the sunshineos-repo are two checkouts of the same work; the theme helper is duplicated on purpose and must be kept in sync.

## 3. WSL root filesystem builder

- `sunshineos-wsl-build.sh` reads package names from `profile/packages.x86_64`, filters packages that need bare-metal boot, kernel, installer, or hardware, and adds the Plasma/WSLg requirements.
- It builds through an Arch Docker container by default, stages the existing SunshineOS overlays, creates no preconfigured user/password, and writes a rootfs tarball plus checksum and package manifest.
- The first-run script asks for a user/password; `sunshine-wsl-plasma` starts Plasma through WSLg with KWin and fallback backends.
- `test/wsl-static.sh` checks shell syntax, unprivileged dry-run output, and `--packages-from`.

Not done: the dry-run test passes, but a full rootfs build and Windows WSLg session were not run. Docker access is unavailable in this environment.
