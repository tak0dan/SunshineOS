# SunshineOS candidate fa04988

## Artifact

- ISO: `out/sunshineos-2026.12.06-x86_64.iso`
- SHA-256: `fa04988d41b0758db1e27683f21fa7cd0164a5d5365128a985d9826f718b217e`
- Size: 4,870,694,912 bytes (4.6 GiB).
- ISO9660 bootable image with BIOS and UEFI El Torito entries and hybrid MBR/GPT metadata. SquashFS uses Zstandard level 15.
- The prior D528 image was preserved under `out/archive/20261206T132528Z.mxeguO`.

## Build and package verification

- Built from the current source/profile tree with `SUNSHINE_BUILD_JOBS=1` and Zstandard SquashFS capped at two workers and 1 GiB. One builder ran; the existing inspection VM was left running.
- Embedded package list and pacman database both report `sunshine-plasma-theme 4.1.5-6`.
- The embedded theme layout uses `org.kde.plasma.kicker`, assigns the `sunshine-menu` icon, and sets the Meta shortcut. The Kicker plugin and Sunshine menu icon are present in the SquashFS.
- `bash test/test_plasma_theme_staging.sh` and `bash test/build-package-sources.sh` passed. The full static suite had passed after this source change before the ISO build. Focused `git diff --check` passed.

## Runtime check and limits

- The ISO booted in the existing UEFI QEMU guest on workspace 5 and reached the live Plasma 6.8.4 / KWin Wayland desktop. I opened System Settings → Global Theme, selected Sunshine, enabled “Desktop and window layout”, and applied it in the live session. This only changed the disposable live user's overlay; the installed disk was not touched.
- The panel showed the Sunshine menu icon. Clicking it opened the native category-based Kicker menu on the desktop, with the application categories and search field visible. The menu did not use the Windows-like two-column Kickoff layout. Screenshot: `kicker-menu.png`.
- The previous D528 image's installation, Calamares partition plan, Xfce/COSMIC installed-session launches, online updater, Linux/LTS kernel and GRUB synchronization checks are documented in `test/reports/regression-2026-12-06-d528e4/REPORT.md`. D528 predates package version 4.1.5-6, so those results do not count as a runtime test of the Kicker change.

### Additional live session checks (2026-12-06)

- The live SDDM chooser listed COSMIC, GNOME, Plasma, Sunshine (Steam), Sway and Xfce. GNOME was selected and reached its desktop/overview. GNOME displayed a notice that screen locking requires the GNOME display manager; the session itself launched. Guest-only evidence: `gnome-session.png`.
- Sway was selected next in the same live guest. Login produced a black screen with an X cursor and no usable desktop. Waiting and a small set of keyboard recovery attempts did not restore the session. This is a failed Sway runtime check in this QEMU configuration, not a pass. Guest-only evidence: `sway-session-black.png`.
- After the failed Sway session, the same VM was reset through QMP and returned to the live Sunshine desktop. The VM remains visible on workspace 5. The installed D528 disk and its OVMF variables were not changed by these live-session checks.
- Still outstanding: diagnose/fix Sway's black-screen launch, test the installed Sway session, and perform the installer package-reinstall conflict case. These checks do not change the published ISO's contents.

### Sway profile diagnosis (source change is not in this ISO)

- The bundled Sway 1.12 package provides `/etc/sway/config` with terminal and launcher variables, keyboard/workspace/recovery bindings, and a status bar. The Sunshine visual profile previously replaced `~/.config/sway/config` with only colors, gaps, border and wallpaper settings, thereby suppressing those usable defaults. This is a concrete usability defect consistent with the black-screen session; it does not by itself prove it was the only cause of the runtime failure.
- Updated both visual-profile copies to include `/etc/sway/config` before applying Sunshine presentation overrides. Added a restore-visuals regression asserting that this default configuration is retained. The change is source-only and is **not** in the published ISO `fa04988`.
- Verification: `bash test/restore-visuals.sh` passed; `sway -C` passed with the profile wallpaper path redirected to the actual bundled wallpaper for the host check; the full `test/static.sh` suite passed when provided the existing cached sunshine-keyring and sunshineos-repo source paths. Runtime retest requires a rebuilt ISO.

## Host state

- QEMU PID 215428 remains running on workspace 5 with the D528 installed disk preserved; the current live ISO is attached. No builder process remains.
- Host check after restoring the live desktop: about 2.3 GiB MemAvailable and 64 GiB free on `/home`.
