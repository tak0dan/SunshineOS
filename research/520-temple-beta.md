# 520 Temple beta: verification report (2026-12-23)

Branch `temple/beta` (worktree `senior/temple-wt`), local commits only: GitHub pushes hang on credentials.

## Already on main (not redone)
Converter and undo, RedSea CD, donor networking, `Spkg`, tiling WM, `temple/image.py`, Starmap flavor, Calamares shell steps, TOOM off by default.

## What this branch adds
- The live image can run the build: `qemu-system-x86`, `qemu-img`, `qemu-ui-gtk` in `packages.x86_64`; `build.sh` copies `temple/` into the image.
- `sunshine-temple-install` only acts when the chosen Sun is temple, builds the disk on the target (not RAM), no half image on failure, TOOM only with the marker file.
- `sunshine-temple` launcher (full-screen QEMU, `--net`, `--reset`, per-user copy, answers the TempleOS boot loader by QMP key, TCG fallback).
- The text installer refuses temple with a clear message.
- Starmap flavor: `available: true`, preselected primary desktop (the apps page blocked without it), 5 features, honest description.
- `vm.py wait` (screen-settle) replaces fixed sleeps; explicit disk formats; `TEMPLE_CACHE`.
- `pkgrepo`: versions ordered numerically (10.0 > 9.0).
- `payload/Home/Once.HC`: stock Once asks "Take Tour (y or n)?" on every boot and waits, which blocks an unattended hosted start. Replacement keeps `OnceExe`, tip of the day and the Customize doc. Undo removes it.
- `tl_trace` debug switch in Tile.HC.

## Verified in the VM (screenshots in `out/temple-evidence/beta*`, not committed)
- Full image build on KVM from the base ISO plus conversion CD: about 11 min.
- Converted disk: `C:/Sun`, `C:/Temple`, HomeSys installed.
- Network: `SunNet;` obtains 10.0.2.15 (pcnet, user NAT).
- Package manager against a local repo: search, install, list, remove all OK, hashes checked; host log shows the requests.
- Tiling: `SunDesktop("tiling")`, Ctrl+Alt+T opens tiled terminals; the choice survives a reboot.
- Launcher against the real image: boots with no key press (no boot-loader wait) in beta2.
- Re-conversion after Undo with the new payload: the tour question no longer appears (beta4 `00b`).

## NOT proven / open
- Tiling workspace switch, movefocus, movewindow and killactive: not visible on screen in three sessions. Terminals tile; the other binds show no change. Cause unknown: the shift binds may not reach the callback. Next step: log from `TlCB` to a file (`tl_trace`) and read it back. Treat as a beta defect.
- Real Calamares click-through and a real ISO build (docker `make-iso.sh`): not run.
- Real hardware: not tested. TOOM inside the hosted image: not rerun (milestone 1 proved it with `--with-toom`).

## TOOM
Off by default; never in a published ISO until its authors answer. The owner wants it preinstalled; the licence blocker stands, so the compromise stays: opt-in local flag only.

## Tests
`test.test_temple` 38 OK; `test/test_temple_installer.py` 14 passed; starmap 37 passed; full suite 1008 passed, 1 pre-existing failure (`test_visuals::...test_manifest_matches_the_shipped_logos_and_the_branding`, also fails on main). Not re-run after the Once.HC commit beyond test_temple.

## Versions to publish
Bump `sunshine-base` (0.9-89 → 0.9-90: new live scripts and packages) and `sunshine-starmap` (1.1.18-1 → 1.1.19: flavor). Signing is not mine.
