# Desktop and window-manager visuals: isolation and coverage

**Rule:** one desktop or window manager (DE/WM) owns its own files; no tool writes another one's configuration.

## Why visuals used to overlap
- `sunshine-visuals apply-user` (autostart at every login) created `waybar/style.css` (hiding Waybar's own style),
  `sway/config` and `i3/config`, and changed Plasma/GNOME accents, whichever session was running. Now each part runs only
  when `XDG_CURRENT_DESKTOP` names that session (unknown session: as before), and a file is never created just to hold the accent.
- The shared `plasma-look` profile installs `environment.d/50-sunshine-look.conf` (`QT_QPA_PLATFORMTHEME=kde`), which every
  session of the user reads. It is now skipped when LXQt, Cinnamon, MATE, Sway, Niri or Hyprland is installed.
- `sunshine-restore-visuals` copied the assets repo's top-level `config/` and `share/` into the home regardless of desktop; that
  is now the `common` choice.
- Windfall (AUR, a weather overlay) installs `/etc/xdg/autostart/windfall.desktop` without `OnlyShowIn`, so it starts on every
  desktop, including those it does not support (GNOME) or that are tiling (niri, sway). `sunshine-restore-visuals --session`
  adds a user-level `~/.config/autostart/windfall.desktop` (same name wins over the system one) limited to `KDE;Hyprland;`.
  Never replaces a file the user already has.

## Choosing what is pulled
`sunshine-restore-visuals [--offline] [--all | --none | --select a,b] [--list]`
Choices: `plasma gnome xfce cosmic sway niri hyprland lxqt cinnamon mate common`. On a terminal without options a checkbox list
asks (Enter keeps the installed ones); without a terminal it applies the installed ones, as before. `--select` accepts a desktop
that is not installed yet. `/etc/xdg/autostart/sunshine-de-visuals.desktop` runs `--session`: once per desktop, it fills in only
the missing dotfiles of the running session from the profiles shipped in the ISO (`/usr/share/sunshine/visuals/profiles`).

## Coverage
| DE/WM | profile in ISO | state |
|---|---|---|
| Plasma (KDE) | skel + `plasma-look` + sunshine-plasma-theme | complete |
| Hyprland | skel `.config/hypr` + `hyprland/` | complete (the default) |
| GNOME | dconf.ini + plasma-look | complete |
| Xfce | xfce4 panel + plasma-look | partial (panel, GTK) |
| COSMIC | cosmic theme | complete |
| Sway | config | partial (borders, font, wallpaper; no bar) |
| Niri | config.kdl + waybar | complete |
| Cinnamon, MATE, LXQt | `tools/gen-de-profiles.py` (design-token colours) | first version: GTK/icon/cursor/wallpaper (+ LXQt panel qss) |
| i3, bspwm, awesome | none | only the accent block (`apply-user`) |
