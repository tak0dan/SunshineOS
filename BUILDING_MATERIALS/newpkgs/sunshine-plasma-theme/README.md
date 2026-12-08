# sunshine-plasma-theme

The Sunshine Plasma 6 Global Theme 4.1.0, a standalone theme (its own SVGs for every widget, no fallback art from another Plasma style): Plasma style, colour scheme, Aurorae window decoration, the Sunshine widgets (start menu, updates,
graphs), the flower wallpaper and the desktop layout (top bar in three solid parts with the clock exactly centred, weather and user on the
left, graphs on the right; bottom bar with the start menu and launchers). Apply: `lookandfeeltool --apply com.sunshineos.sunshine`.

Colours: applications use `SunshineDark.colors` (pastel selection, dark text). The Plasma shell uses the theme's own `colors` file,
whose Selection group is white on deep orange, because stock applets draw selected text on translucent tints.

The theme ships the `sunshine-menu` icon in hicolor (scalable). The application widget style stays Breeze; no icon or cursor theme is set.

The start-up splash plays the website's hero animation (nine rays). It loads `splash/images/intro-sheet.png` and `loop-sheet.png`
(the website's sheets: 80 x 80 pixel frames, 12 per row). Earlier releases loaded other files; they stay at their old paths, in the layout
those versions expect, with the current art, so an older `Splash.qml` copy still shows the nine-ray logo: `logo-sprite.png`, `background.jpg`,
`kde.svg`, `rectangle.svg`. `tools/make-compat-art.py` draws them. `tests/run.sh` fails if any retired file (by content) is back.

Extra wallpapers (`usr/share/wallpapers/SunshineOS-*`: watermarked, ASCII, black and red, logo) are selectable in Plasma; the Hyprland
picker finds them under `Pictures/Wallpapers/SunshineOS` (a link in `/etc/skel`, so for accounts created after installing) and in
`/usr/share/backgrounds/sunshineos`. Their licence (SunshineOS Image License: no profit use, except in FOSS forks) is in `usr/share/licenses/sunshine-plasma-theme/WALLPAPERS-LICENSE`.
The "Voyage" set (`SunshineOS-Voyage-Dunes`, `-Ringed`, `-Ascent`, `-Orbit`, `-Nebula`) is original artwork drawn by `tools/make-wallpapers.py` in the
SunshineOS repository (deep navy night, gold and ember light, the flame emblem). Its ideas (flowing curves, a ringed planet, a launch, an eclipse,
a nebula) are common space-art themes; no image from another distribution is used or traced. The default wallpaper is unchanged.

The version in the `[sunshine]` repository can be older than the newest tag until its next publish. The start-up splash has not
yet been confirmed on screen in a test boot.

Tests: `tests/run.sh`.

## Licences

* Code and theme files: GPL-3.0-or-later, see [LICENSE](LICENSE) (the Plasma style's SVGs carry their own `NOTICE`).
* Images and other graphic elements: [SunshineOS Image License](usr/share/licenses/sunshine-plasma-theme/WALLPAPERS-LICENSE): personal
  non-profit use, sharing by link, free platforms that earn nothing, and forks licensed GPL-3.0 or AGPL-3.0. Read the file for the
  exact terms.
