# Edition art (logos and wallpapers of the suns)

Every sun except Sol has its own adapted logo and its own five wallpapers. Since December 2026 the logo and wallpapers in use are painted art (flame-A logos; five scenes per sun: in your hands, the gate,
orbit, emblem, dawn). Colours: Sirius blue, Betelgeuse green, Capella yellow, Polaris white, Canopus purple. The earlier generated
art is kept in `classic/` and installed as the "(classic)" presets. The generator now writes only `classic/` and the fastfetch logo:

    tools/make-edition-art.py --sun all            # writes branding/editions/<sun>/
    tools/make-edition-art.py --sun capella --out /tmp/x --only logo   # logo | fastfetch | wallpapers
    tools/make-edition-art.py --sun all --pack     # also copies the result to pkgs/sunshine-art-<sun>/art/

Needs Python with Pillow and numpy; deterministic (fixed seeds), no external service. All 25 wallpapers take about ten minutes.

What is made per sun (sirius, betelgeuse, capella, polaris, canopus):

- `logo.png` (512), `logo-256.png`, `logo-mono.png`: `branding/logo.png` colour-graded with the `color` of the sun in
  `pkgs/sunshine-starmap/flavors/<sun>.json`, plus one motif: sirius a twin spark and ice glow, betelgeuse orbiting moons,
  capella a golden companion and `< >` brackets, polaris a pole star and compass ring, canopus a gear ring.
  No SVG: `branding/logo.png` is raster only (`branding/logo/sunshine-a.svg` is an older draft, not this logo).
- `fastfetch.txt`: the pixel sun of `sunshine_os.txt` recoloured, with the motif in the corners, same format (truecolor half blocks).
- `wallpaper-<n>-3840x2160.jpg` and `-1920x1080.jpg`, n = 1..5: horizon, star field, orbits, dunes, arch (Polaris: star trails,
  aurora, orbits, beam, horizon: a "polar star" series, different from the ASCII wallpapers of `sunshine-polaris-wallpapers`).

Use: package `sunshine-art-<sun>` installs `/usr/share/sunshine/editions/<sun>/`, KDE wallpapers `/usr/share/wallpapers/Sunshine-<Sun>-<n>/`
and `/usr/share/backgrounds/sunshine-<sun>/`. The flavor of the sun links `/etc/sunshine/edition-logo.txt` (read by the default fastfetch
config) and `edition-logo.png` to it; Sol uses the default `/etc/sunshine/edition-logo.txt` from `overlay/system`.
The images are under `LicenseRef-SunshineOS-Images` (`branding/IMAGES-LICENSE`).

## Sunshine Visuals: the logo of the terminal, the wallpaper and the Gate

- **Gate wallpaper**: scene 2 of every painted set (`sunshine-<sun>-2-3840x2160.jpg`: the arch). Sol's Gate is the original Gate Dawn art,
  `/usr/share/sunshine/wallpaper.png`. The wallpapers of all suns are installed for every user (`sunshine-base` depends on every
  `sunshine-art-*`); only the Gate of the sun the system was installed with is *set*: the default desktop wallpaper at the first login
  (`sunshine-visuals apply-default-wallpaper`, called by `sunshine-plasma-setup` and `sunshine-xfce-setup`) and the SDDM background
  (`sunshine-visuals default`, run for the target by `sunshine-flavor-install` in both installers). Hyprland dots keep their own wallpaper handling.
- **Terminal logo**: the system fastfetch config (`/etc/xdg/fastfetch/config.jsonc`) reads `~/.config/fastfetch/logo/current`, a link that new
  users get from `/etc/skel` and older accounts from `/etc/profile.d/sunshine-fastfetch-logo.sh` (fish: `conf.d`). By default it points to
  `/etc/sunshine/edition-logo.txt`, the logo of the sun. Keeping the stock link on this always-present text logo prevents Fastfetch from
  falling back to Arch when an optional edition PNG is absent. `sunshine-visuals set-logo ID` re-points it; `set-logo --file PATH` copies your own
  text/ANSI file or converts a picture (half blocks) into `~/.config/fastfetch/logo/custom/`.
- **Shipped logos**: `/usr/share/sunshine/logos/` (`fastfetch/<sun>.txt` for the six suns, plus the pictures `*.png`), with a `MANIFEST`
  (`sha256sum` format). If they were deleted, `sunshine-visuals fetch-logos` (or the GUI button) downloads the missing ones from
  `tak0dan/SunshineOS` (raw GitHub, 15 s timeout, checksums verified, files validated) into `~/.local/share/sunshine/logos`; `--system` as root
  restores the system directory. After editing a logo run `cd overlay/system/usr/share/sunshine/logos && sha256sum fastfetch/*.txt *.png > MANIFEST`.
- **OS line**: `OS: Sunshine OS x86_64 (Sirius)` comes from os-release (`PRETTY_NAME`, `VARIANT`, `VARIANT_ID`), written by `sunshine-identity apply`
  from `/var/lib/sunshine/flavor`; nothing is added in the fastfetch config. fastfetch always prints the variant before the architecture
  when it builds the name itself, so the exact text needs the architecture inside `PRETTY_NAME` (written from `uname -m`).
