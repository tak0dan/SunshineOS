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
