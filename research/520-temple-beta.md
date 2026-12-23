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
- Tiling workspace / movefocus / movewindow / killactive: **root cause not fixed.** Narrowed down in four more VM sessions (beta5..beta10):
  - The Ctrl+Alt callback DOES fire for shift binds: `sc=E17...` for Ctrl+Alt+Shift+I, `ch=73` ('I'), same as the plain bind. So "shift binds do not reach the callback" was wrong.
  - Config is parsed (14 binds) and `keydev.fp_ctrl_alt_cbs['I']` is set.
  - The dispatcher runs: with the debug markers, Ctrl+Alt+I gave `tl_ws=2` and Ctrl+Alt+U gave `tl_ws=1`, with the matching bind index and `done 1`.
  - What does not happen is the visible effect: after the workspace changes the same windows stay on screen, so the layout step (`TlLayout`: `WinHorz`/`WinVert`, clearing `DISPLAYf_SHOW`) has no effect from the Tiling WM task, or the moved window is not the managed one (`tl_n=2` while three windows show). Next step: call `TlLayout` and print `tl_win[i]->display_flags` and the window rectangles from the terminal to see which of the two it is.
  - One earlier session (beta8) showed `tl_ws` staying 1 after Ctrl+Alt+I with an earlier build of Tile.HC that logged from inside `TlCB`; the logging was the suspect, not confirmed.
  - Serial logging is not possible: this kernel has no `CommPutS` (Tile.HC failed to compile when it used it). `tl_trace=1` now logs to `C:/Sun/tl.log` instead (written, but not verified to produce output); `vm.py` takes `TEMPLE_VM_SERIAL` for a QEMU serial file (unit-tested, unused).
- Real Calamares click-through and a real ISO build (docker `make-iso.sh`): not run.
- Real hardware: not tested. TOOM inside the hosted image: not rerun (milestone 1 proved it with `--with-toom`).

## TOOM
Off by default; never in a published ISO until its authors answer. The owner wants it preinstalled; the licence blocker stands, so the compromise stays: opt-in local flag only.

## Tests
`test.test_temple` 38 OK; `test/test_temple_installer.py` 14 passed; starmap 37 passed; full suite 1008 passed, 1 pre-existing failure (`test_visuals::...test_manifest_matches_the_shipped_logos_and_the_branding`, also fails on main). After the last changes: 1013 passed, 2 skipped, with the one pre-existing failure deselected.

## Versions to publish
Bump `sunshine-base` (0.9-89 → 0.9-90: new live scripts and packages) and `sunshine-starmap` (1.1.18-1 → 1.1.19: flavor). Signing is not mine.

## sunshine-tools-temple pin
Not done: commit f932b60 exists in no repository I can reach and was never pushed, so there is nothing to pin. Steps stay in `TODO/tasks/16-temple.md`.

## Tiling fix (2026-12-23, branch temple/tile-fix, worktree senior/wt-temple2)

**Root cause found (from the TempleOS sources, `Adam/Gr/GrInitB.HC`, `Kernel/KTask.HC`, `Adam/AutoComplete/ACTask.HC`):** clearing `DISPLAYf_SHOW` in `display_flags` does nothing on screen by itself. The window manager draws from the z buffer, and the z buffer is rebuilt only by `WinZBufUpdate` (or when `SEMA_UPDATE_WIN_Z_BUF` is set). `TaskDerivedValsUpdate`, which `WinHorz`/`WinVert` call, only sets that semaphore for a task that is *shown*, so hiding a window never triggered a rebuild. `TlLayout` cleared the flag and moved on. (TempleOS's own code, e.g. AutoComplete, always calls `WinZBufUpdate` after `LBtr(...DISPLAYf_SHOW)`.) The callback and dispatcher were therefore right all along, which is what beta5..beta10 saw.

Changes in `temple/payload/Sun/Tile/Tile.HC`:
- `TlLayout` ends with `WinZBufUpdate;` and then `TlFixFocus` (focus goes to a window of the current workspace after a switch, a move or a kill). `TileStop` rebuilds the z buffer too.
- `TlSync` bumps `tl_gen` when a window closed, so the rest is tiled again after `killactive`.
- The Ctrl-Alt key callback now only queues the bind (ring of 16); `TlDrain` in the WM task runs it. Killing and raising windows, or file access, from the keyboard handler is not safe.
- `tl_trace` now fills a memory buffer; only the WM task writes `C:/Sun/tl.log` (`TlLogFlush`). Each layout logs every managed window: workspace, show flag, rectangle.
- Not an `Ed` problem: `Ed("C:/Sun/tl.log")` asks "Not Text File" because of the extension; press OKAY.

**Verified in the VM** (disk from the converted image, Undo then reconvert with the new payload, then reboot; screenshots in `out/temple-evidence/tile-fix/`, not committed; 3 GB limit not applicable to this QEMU, it runs the repo's 1 GB TempleOS VM; no network, disk is a scratch copy, deleted afterwards):
- three terminals tile (large pane on the left or top, two on the other half);
- Ctrl+Alt+I (workspace 2): the three windows disappear, the wallpaper (task list) shows; a new terminal opened there takes the full screen;
- Ctrl+Alt+U (workspace 1): the three windows are back and tiled.
- Not proven on screen with a log: movetoworkspace, movewindow, movefocus and killactive. The dispatcher side was proven in beta10; with the z-buffer rebuild they should now show, but my last log-reading runs were blocked by typing errors (the AutoComplete pop-up swallows long typed lines in the VM) and by a long wait for the shared VM slot, so I have no clean screenshot of them. Treat these four as untested until `vm.py` run with `tl_trace=1` is read back (`Ed("C:/Sun/tl.log")`, press OKAY). Also open: the AutoComplete pop-up is a window of its own and is not managed (that is the "third window" of the earlier report), and the first terminal's rectangle after `TileStart` was not checked.

Tests: `test.test_temple` 44 OK (new `TileWm`: z-buffer rebuild after hiding, key callback only queues, log written only by the WM task, functions defined before use). Full suite: no new failures; the flaky ones (`test_ui_anim`, `test_pacnew_merge`, `test_initcpio_dropins`, `test_desktop_tools`) pass when run alone, and the known `test_visuals` manifest failure is deselected.

No version bumps: `temple/` is copied by `build.sh` straight from the tree into the image, not staged through `sunshine-base` or `sunshine-starmap`, and no package file changed.

### Update: what the second VM sessions showed, and the SHIFT bug

Verified on screen after the z-buffer fix (shots `shots4`, `shots7` in `out/temple-evidence/tile-fix`, not committed):
- **workspace switch**: Ctrl+Alt+I hides all four tiled windows (wallpaper shows), Ctrl+Alt+U brings them back tiled. OK.
- **killactive**: Ctrl+Alt+Q closes the focused window (4 to 3) and the rest are tiled again. OK.
- **movetoworkspace / movewindow (SHIFT binds): did not work.** Cause found by reading `TlParseLine`: `bind = $mod SHIFT, I, ...` replaced the *whole* modifier field by the variable (`mods=tl_var`), so the SHIFT word was dropped and every SHIFT bind was stored as a plain Ctrl+Alt bind; the plain bind of the same letter comes first in the file and wins. Fixed in `ae071ce2` (variables expand per word); host test added. **This fix is not yet shown in the VM**: the run that would show it (`Undo`, reconvert, Ctrl+Alt+Shift+I, Ctrl+Alt+Shift+J) was still waiting for the shared VM slot at the 16:15 hand-back. Treat Shift binds as unverified.
- movefocus (Ctrl+Alt+J/K): not conclusively shown.
- The `tl_trace` log file could not be read back: `Ed` needs a text extension and asks "Not Text File"; the OKAY button did not accept a plain Return. Next time name the file `C:/Sun/Tl.TXT`.
- Typing long lines into the VM terminal is unreliable (the AutoComplete pop-up grabs keys); keep VM commands short.

### Final VM session (16:05): SHIFT fix confirmed
Undo, reconvert with `ae071ce2`, reboot, four tiled windows: Ctrl+Alt+Shift+I took the focused window out (4 to 3 windows), Ctrl+Alt+I showed it alone and full-size on workspace 2, Ctrl+Alt+U brought workspace 1 back with 3 windows; Ctrl+Alt+K/J changed the focused window (cursor); Ctrl+Alt+Shift+J reordered the layout; Ctrl+Alt+Q closed a window (kill was proven separately in the previous session with 4 to 3 and retiling). Evidence: `out/temple-evidence/tile-fix8/` (not committed). Still open: log read-back, asserting focus precisely, the unmanaged AutoComplete pop-up. Temple stays out of published ISOs.
