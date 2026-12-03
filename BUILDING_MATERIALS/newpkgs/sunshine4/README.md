# Sunshine4 2.0

Addons for [end-4's dotfiles](https://github.com/end-4/dots-hyprland) (illogical-impulse). Sunshine4 is a small addon manager. An addon
brings its own QML files, placed in `modules/sunshine4/<addon>/` of your end-4 shell, and a few **hooks**: marked blocks added to end-4's
own files. Everything runs inside end-4's shell, with its colours, fonts and services. There is no second shell and no second clock.

* Removing an addon takes its blocks out again; every file is then **byte for byte** what it was.
* If an end-4 update moved something an addon hooks into, `sunshine4 check` says so and nothing is written. Nothing is half applied.
* Sunshine4 never stops or restarts the shell. Quickshell reloads on its own when files change.
* Settings are kept in end-4's own `config.json` (`sunshine4`, `sunshineTaskbar`).

## Addons

**Sunshine Desktop**: right-click menu on the wallpaper; a snap grid (end-4's clock and weather can snap to it too); icons for
applications and for the files of `~/Desktop`, drag to move, two icons swap places; a widgets menu (end-4's own clock and weather as
switches, plus calendar, system monitor, notes, media player). Nothing is ever put on top of something else; when the grid is full
you are told.

**Sunshine Taskbar**: the dock on the top or bottom edge, drag pinned apps sideways to reorder them; the top bar's parts (resources,
media, clock, workspaces, tray, ...) can be moved between left, centre and right, taken off, or an open-apps part added. A page
"Sunshine" in end-4's settings holds all of it. Switched off ("Arrange the bar myself" off), end-4's own bar is untouched.

## Install

```
./install.sh                      # for your user: copies to ~/.local/share/sunshine4, links ~/.local/bin/sunshine4
sunshine4 check                   # do the hooks fit your end-4?
sunshine4 apply desktop
sunshine4 apply taskbar
```

`./install.sh --uninstall` removes every addon from the shell, then Sunshine4 itself. Tested against end-4 versions from 2025-12
to 2026-11 (the `ii` layout). Older layouts are refused.

## Managing addons

```
sunshine4 list                     applied (●), not applied (○), or partly applied (!)
sunshine4 check [ID]               would the hooks fit this end-4?
sunshine4 apply ID | remove ID | remove --all
sunshine4 repair                   after an end-4 update that replaced some files: put back what you had
sunshine4 install DIR|GIT-URL      add a third-party addon (an addon is a program: only ones you trust)
--shell DIR                        another shell folder (default ~/.config/quickshell/ii)
```

Removal finds its blocks by their markers, so it works even when Sunshine4's own state is lost. Files are backed up to
`~/.local/state/sunshine4/backup/` before each apply.

## Writing an addon

A folder `ID/` with `addon.toml` (`id`, `name`, `version`, `description`), a `files/` folder, and `[[hook]]` tables:

```toml
[[hook]]
file = "modules/ii/bar/BarContent.qml"      # a .qml file inside the shell
after = "import qs.modules.ii.bar.weather"  # or before = ..., or replace = ... (lines compared without indentation)
text = "import qs.modules.myaddon as Mine"
```

An anchor must match exactly one place and must not lie inside another addon's block, or the addon is refused.
Symbolic links inside an addon are refused.

## Limits

* Desktop files cannot be dragged onto folders; there is no multi-selection. Extra monitors get their own grid, `~/Desktop` files
  show on the first.
* Hooks hold for end-4's `ii` family. A theme family other than `ii` (waffle) is not touched.
* The "config files" bar part exists only in shells that have that popup; elsewhere it hides itself.

## Tests

`tests/run.sh`: manager (fake shell: every apply/remove order is byte-exact, rollback, lost state, repair, nesting, install script)
and the grid/reorder arithmetic (node). `END4=<clone of end-4> tests/run.sh` also applies, lints (Qt 6 `qmllint`) and removes on
real end-4 revisions (`END4_REVS="HEAD 2026.05.11"`). `e2e/` (Dockerfile, `run.sh`) is a started attempt at running the shell in a container with a copy of end-4 from its public repository; it does not work yet (Hyprland 0.57 aborts at backend creation without a GPU), so the interface is not covered by a screenshot test. Not covered by any automatic test: dragging a dock icon with a real pointer and the settings page by hand (the arithmetic behind both is).
