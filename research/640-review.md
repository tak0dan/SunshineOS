# 640 – Senior review of the 2026-12-23 merge (Teams A–D, Eirwen, Midra, Priorus, Temple)

Method: read the shell and Python tools changed since 2026-12-23 with a hunter's eye (injection, TOCTOU, privilege paths, fail-open, rm -rf on computed paths, bootloader/disk risk, partial upgrades, silent failures). Every fix test-first.

## Fixed
| # | Where | Problem | Fix / test |
|---|-------|---------|-----------|
| 1 | `sunshine-eirwen-install` cleanup trap | `umount -R "$install_root" \|\| true` then `rm -rf "$install_root"`: if the umount fails, the bind mount of the user's target is still there and `rm -rf` empties the installed system. | Leave a still-mounted root alone, remove only with `rmdir`. Two tests in `test_eirwen_esp_cleanup.py` (failed umount keeps data; clean unmount removes the dir). |
| 2 | `grub-install` wrapper | Only `--target=x86_64-efi` was recognised; `--target x86_64-efi` installed a plain, unsigned GRUB while signing is on (unbootable under Secure Boot). | Both forms matched; test in `test_secureboot.py`. |
| 3 | `sunshine-fix reinstall-native` / `fullfix` | `pacman -Syy` followed by reinstalling only *explicit* packages = partial upgrade (dependencies stay old). | Uses `pacman -Qqn` (all native packages). Test. |
| 4 | `sunshine-fix keyring` | `pacman -Sy archlinux-keyring` leaves the databases newer than the system with no hint. | Warns to run `sunshine-update` next. Test. |
| 5 | `sunshine-fix reset-snapper` | A failed `snapper delete` was ignored and the config was removed anyway. | Aborts with a message before `delete-config`. Test. |
| 6 | `sunshine-interventions` conditions | `pkg=foo>=1.0` / `<=` parsed as `>` with version `=1.0` (wrong result, silently). | `<=` and `>=` supported. Test. |
| 7 | `sunshine-doctor --before-update` | The doctor's own findings were never `critical`, so only sunshine-health could block an update; a pacman.conf without [core]/[extra] did not stop it. | New `crit()`; used for the missing [core]/[extra]. Tests. |

## Not fixed (and why)
- **Midra `sunshine-portage` tarball is fetched by short commit hash without SHA-256** (`midra-chroot.sh` `fetch_pinned … ""`). GitHub does not guarantee archive hashes per commit; needs the owner to pin a release tag + sha like `sunshine-tools-gentoo`. Also the temp dir of that fetch is not removed (cosmetic).
- **Eirwen deletes `EFI/SunshineOS` and the firmware entry before `nixos-install` succeeds.** The target root is already cleared at that point, so the Arch loader would not boot anyway; moving it later is a behaviour change for the owner to decide.
- **`sunshine-secureboot undo --yes` overrides the "Secure Boot is ON" refusal.** Documented use of `--yes`; changing it needs a decision.
- **`sunshine-downgrade`**: signature check is `pacman-key --verify` (fails closed); `--noconfirm` makes pacman answer conflicts with the default No. The CRITICAL list lacks e.g. `efibootmgr`, `shim`; it is a safety net, not a gate. Not changed.
- **`sunshine-update-gui` progress file** is a user-owned temp file written by the root updater; the user is already an administrator, so no privilege gain.
- **Duplication**: the `sec/ok/bad/loc` fallback stub and `SUDO=` boilerplate are repeated in ~10 tools; a shared helper would be a larger refactor, left alone.
- Full suite: 1214 passed, 1 failed (`test_visuals` manifest, known on main). A first baseline run also showed `test_desktop_tools` (2) and `test_initcpio_dropins` (1) failing; they passed in the final run (flaky).

## Publication
- `sunshine-base` 0.9-94 (was 0.9-93): changed files staged into it — `grub-install`, `sunshine-fix`, `sunshine-interventions`, `sunshine-doctor`, `sunshine-eirwen-install`. Needs publication; the ISO should be rebuilt with it.
