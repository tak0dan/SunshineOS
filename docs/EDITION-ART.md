# Edition art (logos and wallpapers of the suns)

Every sun has its own adapted PNG logo and its own five wallpapers. Since December 2026 the logo and wallpapers in use are painted art (flame-A logos; five scenes per sun: in your hands, the gate,
orbit, emblem, dawn). Colours: Sirius blue, Betelgeuse green, Capella yellow, Polaris white, Canopus purple. The earlier generated
art is kept in `classic/` and installed as the "(classic)" presets. The generator now writes only `classic/` and the fastfetch logo:

    tools/make-edition-art.py --sun all            # writes branding/editions/<sun>/
    tools/make-edition-art.py --sun capella --out /tmp/x --only logo   # logo | fastfetch | wallpapers
    tools/make-edition-art.py --sun all --pack     # also copies the result to pkgs/sunshine-art-<sun>/art/

Needs Python with Pillow and numpy; deterministic (fixed seeds), no external service. All 25 wallpapers take about ten minutes.

What is made per sun (Sol, Sirius, Betelgeuse, Capella, Polaris, Canopus, Eirwen and Eliz):

- `logo.png` (512), `logo-256.png`, `logo-mono.png`: `branding/logo.png` colour-graded with the `color` of the sun in
  `pkgs/sunshine-starmap/flavors/<sun>.json`, plus one motif: sirius a twin spark and ice glow, betelgeuse orbiting moons,
  capella a golden companion and `< >` brackets, polaris a pole star and compass ring, canopus a gear ring.
  No SVG: `branding/logo.png` is raster only (`branding/logo/sunshine-a.svg` is an older draft, not this logo).
- `fastfetch.txt`: the pixel sun of `sunshine_os.txt` recoloured, with the motif in the corners, same format (truecolor half blocks).
- `wallpaper-<n>-3840x2160.jpg` and `-1920x1080.jpg`, n = 1..5: horizon, star field, orbits, dunes, arch (Polaris: star trails,
  aurora, orbits, beam, horizon: a "polar star" series, different from the ASCII wallpapers of `sunshine-polaris-wallpapers`).

Use: package `sunshine-art-<sun>` installs `/usr/share/sunshine/editions/<sun>/`, KDE wallpapers `/usr/share/wallpapers/Sunshine-<Sun>-<n>/`
and `/usr/share/backgrounds/sunshine-<sun>/`. The flavor of the sun links `/etc/sunshine/edition-logo.png` to its image. Fastfetch defaults to that PNG through `/etc/skel/.config/fastfetch/logo/current`; if the edition PNG is unavailable during an offline or partial install, the shell repairs the link to Sol’s text fallback. `fastfetch --logo <sun>` uses the alias directory and selects that Sun’s PNG, while `fastfetch --logo SunshineOS` selects the installer ASCII art.
The images are under `LicenseRef-SunshineOS-Images` (`branding/IMAGES-LICENSE`).

## Sunshine Visuals: the logo of the terminal, the wallpaper and the Gate

- **Gate wallpaper**: scene 2 of every painted set (`sunshine-<sun>-2-3840x2160.jpg`: the arch). Sol's Gate is the original Gate Dawn art,
  `/usr/share/sunshine/wallpaper.png`. The wallpapers of all suns are installed for every user (`sunshine-base` depends on every
  `sunshine-art-*`); only the Gate of the sun the system was installed with is *set*: the default desktop wallpaper at the first login
  (`sunshine-visuals apply-default-wallpaper`, called by `sunshine-plasma-setup` and `sunshine-xfce-setup`) and the SDDM background
  (`sunshine-visuals default`, run for the target by `sunshine-flavor-install` in both installers). Hyprland dots keep their own wallpaper handling.
- **Terminal logo**: the system fastfetch config (`/etc/xdg/fastfetch/config.jsonc`) reads `~/.config/fastfetch/logo/current`, a link that new
  users get from `/etc/skel` and older accounts from `/etc/profile.d/sunshine-fastfetch-logo.sh` (fish: `conf.d`). By default it points to
  `/etc/sunshine/edition-logo.png`, the installed Sun’s PNG. If an offline or partial install is missing that image, login setup repairs the link to Sol’s always-shipped text fallback. `sunshine-visuals set-logo ID` re-points it; `set-logo --file PATH` copies your own
  text/ANSI file or converts a picture (half blocks) into `~/.config/fastfetch/logo/custom/`.
- **Shipped logos**: `/usr/share/sunshine/fastfetch/logos/` exposes `sol.png`, each other Sun PNG, and `sunshineos.txt` (installer ASCII art) as Fastfetch aliases. `/usr/share/sunshine/logos/fastfetch/sol.txt` remains the text fallback. The general `/usr/share/sunshine/logos/` collection includes the pictures `*.png`, with a `MANIFEST`
  (`sha256sum` format). If they were deleted, `sunshine-visuals fetch-logos` (or the GUI button) downloads the missing ones from
  `tak0dan/SunshineOS` (raw GitHub, 15 s timeout, checksums verified, files validated) into `~/.local/share/sunshine/logos`; `--system` as root
  restores the system directory. After editing a logo run `cd overlay/system/usr/share/sunshine/logos && sha256sum fastfetch/*.txt *.png > MANIFEST`.
- **OS line**: `OS: Sunshine OS x86_64 (Sirius)` comes from os-release (`PRETTY_NAME`, `VARIANT`, `VARIANT_ID`), written by `sunshine-identity apply`
  from `/var/lib/sunshine/flavor`; nothing is added in the fastfetch config. fastfetch always prints the variant before the architecture
  when it builds the name itself, so the exact text needs the architecture inside `PRETTY_NAME` (written from `uname -m`).
