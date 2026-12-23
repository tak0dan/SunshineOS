# Temple: a Sunshine OS sun that converts TempleOS

TempleOS V5.03, converted in place. Status: **beta, tested in QEMU only.** Design: `docs/superpowers/specs/2026-12-16-temple-sun-design.md`.

| Part | What it is | State |
|---|---|---|
| Conversion CD (`build_cd.py`, `cd/`) | adds components to a fresh TempleOS, backs up what it overwrites, writes its own `Undo.HC` | tested (milestone 1 and again here with the Sun payload) |
| Temple DE | the stock desktop; nothing is added to it until you ask. `SunDesktop;` shows the saved choice, `SunDesktop("temple")` returns to it | tested: converted system boots to the stock screen |
| Networking (`payload/Sun/Net`) | Shrine's TCP/IP stack and PCNet driver, loaded only by `SunNet;` | tested: DHCP and an HTTP GET from a host server in QEMU user networking |
| Package manager (`payload/Sun/Pkg`, `pkgrepo.py`) | `Spkg("install"\|"remove"\|"search"\|"update"\|"list",name)` and the paru-style `-S -R -Ss -Syu -Q`; sources in `C:/Sun/Pkg/Sources.TXT` | tested: search, install, update with an overwritten file, hash mismatch refused, remove restores the old file; SHA-256 checked against the "abc" vector |
| Tiling WM (`payload/Sun/Tile`) | `SunDesktop("tiling")`; dwindle layout of the TempleOS windows, workspaces 1-4, binds from `C:/Sun/Tile/hyprland.conf` (a subset of Hyprland: `bind`, `gaps_in`, `gaps_out`, variables; dispatchers `exec killactive movefocus movewindow workspace movetoworkspace`) | layout and new-window tiling tested by screenshot; **key binds only partly** (see below) |
| Hosted install (`image.py`, installer hooks) | the installed system opens the converted disk image full-screen in QEMU | written, **not run** end to end |

## Use

    python3 temple/build_cd.py out/temple-convert.iso          # TOOM is left out
    python3 temple/build_cd.py out/temple-convert.iso --with-toom   # local tests only: TOOM has no licence

In TempleOS: `#include "T:/Convert.HC";`, reboot, then `SunNet;` (network on), `Spkg("search","");`, `SunDesktop("tiling");`.
Undo: `#include "C:/Temple/Undo.HC";`. A repository is a folder made by `python3 temple/pkgrepo.py SRC OUT` (see `test/testrepo`) and served over http.

## Key binds

TempleOS hands a window manager only Ctrl+Alt+letter, so in the config SUPER means Ctrl+Alt and every key is a letter. Ctrl+Alt+T (stock) opens a terminal that the manager tiles. Shown working in QEMU (2026-12-23): workspace switch (windows of the other workspace are hidden), killactive (the rest is tiled again). After commit ae071ce2 (SHIFT in bind variables) a third session showed `movetoworkspace` (window leaves workspace 1, appears alone on 2) and `movewindow` (layout order changes) on screen. **Known defects:** `movefocus` is only visible as a cursor change, not asserted; the `tl_trace` log (`C:/Sun/tl.log`) could not be read back (`Ed` wants a text extension); the AutoComplete pop-up is an unmanaged window that stays on every workspace. See `research/520-temple-beta.md`.

## Not tested

Real hardware; the Calamares install path and `image.py` (about 15 minutes, needs KVM); hiding windows of another workspace (they are parked as a small box in the corner); `movefocus`, `movewindow`, `killactive` on screen; the tiling choice surviving a reboot; Sunshine tools repo beyond what its own suite shows; TOOM after the new layout (TOOM itself was tested in milestone 1); a disk that fills up mid-copy; power loss. Empty directories stay after `Spkg("remove")`.

## Donor code and licences

`DONORS.md` lists every transplanted file with origin and pinned commit. TOOM and Freedoom are never in a repository or ISO: `--with-toom` fetches TOOM from its author's repository on the user's machine.

## Tests

    python3 -m unittest test.test_temple      # host: builder, repo builder, HolyC pitfalls (DolDoc $, no ternary/continue)
    python3 temple/e2e.py                      # VM (needs a clean install, INSTALL.md)

## Tiling key binds (checked on screen, `temple/tilekeys.py`)

Workspace switch, move window to workspace, movefocus, movewindow, killactive and `exec` (terminal, or a HolyC statement from
the config) were each run in QEMU with `tl_trace=1` and the screenshots and `C:/Sun/tl.log` read; windows on other workspaces
are hidden (z buffer rebuilt) and return; the saved "tiling" choice starts the manager after a reboot. Fixed on the way:
`$mod SHIFT` lost SHIFT (shift binds never matched); the manager was compiled in the terminal that ran `SunDesktop`, so closing
that terminal freed its code and crashed it (now compiled in Adam); `exec` ignored its argument.
Not covered: movefocus direction other than `r`, `u`/`d` and `l` variants, gaps other than 0, more than 9 workspaces.
