# Follow-ups: database password, SDDM theme

## 1. The MariaDB user gets a password from the installation

What changed:

- `profile/airootfs/usr/lib/calamares/modules/sunshineapps/main.py`: the job hands the password over to the installed system
  (`hand_over_secret`) even when saving the app choice fails, so a hash cannot be left behind on the live system's memory file
  system; errors are logged without the value.
- `pkgs/calamares/sunshinedbpass/` (new Calamares view module, built by `pkgs/calamares/PKGBUILD`): asks for the password
  twice, only when a database app was ticked, and writes only the `mysql_native_password` hash to a root-only (`0600`) file.
  Nothing is written to Calamares global storage, the module log or the screen.
- `profile/airootfs/usr/share/sunshine/apps-setup/db-secret.py` (new): prompts on `/dev/tty` with echo off (for the deferred
  first-update path), hashes locally, and feeds SQL to `mysql` on stdin - the password never appears on a command line.
- `profile/airootfs/usr/share/sunshine/apps-setup/mariadb-user.sh`: creates the user `WITH` the hash, passes SQL via stdin,
  deletes the hash file after success, keeps it for a retry when the database is not running yet, and never echoes SQL errors
  that could contain the statement.
- `profile/airootfs/etc/calamares/settings.conf`: `sunshinedbpass` is shown after `sunshinestars`, so it can see the chosen apps.
- `profile/airootfs/usr/local/bin/sunshine-apps`: passes the root through for tests; the first update still runs the same scripts.

Offline installs (no MariaDB running) keep the root-only hash file and finish the database setup at the first update with
`sudo sunshine-apps apply`; if the hash file is gone the user is asked once more on the terminal.

Tests: `test/test_db_password.py` (fake `mysql` and PTY), run by `test/static.sh`.

## 2. `sunshine-converge` selects the Sunshine SDDM theme

`sunshine-converge` lives in the sibling repository `sunshineos-repo` (same task branch); it is not inside `src`. The change
there:

- `overlay/usr/bin/sunshine-converge`: `--convert` has a new step 6 that checks/selects the theme, and `--theme-only` runs just
  that step (used by the tests; `--root DIR` is a fake root).
- `overlay/usr/bin/sunshine-sddm-theme` (new; also shipped from `src/overlay/system/usr/local/bin/` and
  `src/profile/airootfs/usr/local/bin/`, and added to `scripts/stage-src.sh` so it is installed by `sunshine-base`): writes only
  `/etc/sddm.conf.d/zz-sunshine-theme.conf` with `[Theme]` / `Current=sunshine`, so it wins over the other drop-ins. The main
  file and every drop-in that set another theme are copied to `<file>.pre-sunshine` first; autologin, session and every other
  key are never rewritten. Re-running is a no-op, symlinked targets are refused, and `--dry-run`/`check`/`status` exist.

Undo (documented in the helper, `docs/TOOLS-README.md` and the `sunshineos-repo` README):

```
sudo sunshine-sddm-theme undo              # restore <file>.pre-sunshine, else remove the drop-in
sudo rm -f /etc/sddm.conf.d/zz-sunshine-theme.conf   # the same, by hand, when there was no backup
```

Tests: `test/test_sddm_theme.py` (fake root) in `src`, run by `test/static.sh`, and `sunshineos-repo/tests/test_sddm_theme.py`
for the `sunshine-converge` entry point. They cover: no prior theme, a theme in the main file or in another drop-in (backed up,
other keys kept), an existing Sunshine drop-in (other keys kept), idempotence, `--dry-run`, `check`/`status`, undo (restore and
remove), and a symlinked target.

## Not done

- Nothing was built or installed: no ISO, no Calamares/sunshine-base packages, no live system tests. `bash -n` and the unit tests
  are the verification.
- The theme step only runs for SDDM. A system whose display manager is GDM/LightDM keeps its login screen; `sunshine-converge`
  still only points that out for SDDM (`--convert` warns when another display manager is enabled).
- The Sunshine theme must be installed (it ships with `sunshine-base`/`sunshine-sddm-theme`); the helper only selects it.
- `src` and `sunshineos-repo` are two checkouts of the same installer work; the theme helper is duplicated on purpose (the repo
  copy is what `sunshineos-repo` tests use) and both must be kept in sync.
