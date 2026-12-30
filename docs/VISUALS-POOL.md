# Visuals pool: one colour pool per Sun, one picker, one template per consumer (design, stage B)

Status: owner approved the design (decisions below). Stage A (isolation, `restore-visuals` choices) is merged (#88). Stage C core is implemented in `tools/visuals/` (picker, sway and xfce templates, `test/test_visuals_pick.py`); the pool is built on the fly from design-math for now, `pool.json` files and the other consumers follow.

## Goal (DRY)
Today each visual (GNOME dconf, Sway config, Waybar css, LXQt qss, GTK css, Spotify, btop, icons) holds its own hand-typed colours.
Instead: every Sun has **one pool of derived colours**; every consumer has **one template** with named *slots*; **one picker** fills the
slots from the pool by formula. A new Sun or a new DE/WM needs data or one template, never a new generator.

## 1. The pool (one data file per Sun)
`pkgs/sunshine-art-<sun>/art/pool.json`, generated (never edited) by `tools/gen-pool.py` from the Sun's base colour in
`pkgs/sunshine-starmap/flavors/<sun>.json`, using `designmath.py` / `tokens.py` (OKLCH):
- **ramps**: tonal ramp of the Sun hue, steps 50-950 (`designmath.ramp`), same for each harmony hue;
- **harmonies**: complement, split-complement, analogous ±30°, triad (`designmath.relations`), each with its ramp;
- **neutrals**: Sun-tinted greys (hue of the Sun, chroma capped);
- **roles per mode** (light/dark): surface, surface_raised, surface_overlay, text, text_muted, accent, on_accent, danger, warning, success, info
  (already produced by `tokens.palette_for_mode`; the pool embeds them so consumers read one file);
- every entry carries its OKLCH and hex, so the picker never converts twice.
The generator must reuse `tools/design-tokens.py` (it already reads every Sun and fits contrast); `docs/tools-style-tokens.json`
becomes a view of the pool, not a second source. The repo has only matugen references; the Spotify and wallust-to-btop generators live
outside this repo (~/Projects, see memory "Wallpaper theme generator"): **stage C step 0 is reading them and moving their common core
(extract palette from image, map to slots) into the picker's optional `--from-image` input.**

## 2. The picker (one small library)
`tools/visuals/pick.py` (later `/usr/lib/sunshine/visuals_pick.py`), pure functions, no I/O except reading the pool:
```
pick(pool, slots, mode) -> {slot: hex}
slot = {name, kind: surface|text|accent|status|decoration, on: <other slot>, min_contrast, hue_target, chroma_max}
```
Algorithm per slot (deterministic, ordered): candidates = pool entries of the right kind; drop those failing `min_contrast` against the
slot it sits `on` (`designmath.contrast`; text 4.5, large/UI 3.0); rank by OKLCH hue distance to the Sun accent (accents) or lightness
distance to the target step (surfaces); ties broken by pool order. If nothing passes, `fit_contrast` the nearest candidate (never invent a hue).
Output is the same for the same inputs.

## 3. Templates (one per consumer)
`tools/visuals/templates/<consumer>.tmpl` with `{{slot}}` markers plus a `.slots.json` declaring the slots above. Consumers: niri, sway,
hyprland, waybar, xfce (xfconf + gtk), lxqt (qss), cinnamon/mate (dconf + gtk), gnome (dconf), kde (colors file), gtk3/4 css, qt (kvantum), btop,
spotify, fastfetch. `tools/gen-de-profiles.py` (stage A, hand-wired to Sol dark) is the first thing replaced; the `plasma-look` colour file
becomes the `kde` template.

## 4. Per-Sun collections
```
pkgs/sunshine-art-<sun>/art/
  pool.json
  logo.png logo-256.png logo-mono.png fastfetch.txt         (as now)
  collections/<name>/manifest.json + wallpaper-*.jpg        (manifest: id, sun, tags, resolutions, licence, palette-check)
```
Wallpaper roles are mapped in `tak0dan/sunshineos-wallpapers/roles.json` (flower = `wallpaper-4`, minimal / professional / abstract = `collection/<role>-<res>.jpg`, Sol's flower = its own file); the collection manifest is generated from it. Collection names: `minimal` (flat, low-chroma: work), `flower` (floral: beauty/minimal), `abstract`, `gate` (the Gate scenes now numbered 1/2/…),
`professional` (between minimal and abstract), `dark-calm` (everyday). Existing `wallpaper-N-*.jpg` migrate into `gate`. `sunshine-visuals list wallpapers` gains `collection`.
Fallback when a Sun lacks the collection: Sol's, then the Gate wallpaper (never none).

## 5. DE/WM tags -> layout + wallpaper collection
`/usr/share/sunshine/visuals/desktops.toml`: `[xfce] tags=["work"] layout="panel-bottom" collection="minimal"` etc.
| DE/WM | tags | collection | one-line reason |
|---|---|---|---|
| xfce | work | minimal | owner: work desktop |
| cinnamon | work, everyday | minimal | owner's example |
| mate | work, everyday | minimal | same family as Cinnamon/Xfce |
| lxqt | work, light | minimal | light desktop: calm, low-chroma |
| kde (plasma) | everyday, visuals | gate | the flagship look |
| gnome | everyday | dark-calm | few controls, big surfaces |
| hyprland | visuals | flower | owner: minimalism brought to beauty |
| niri | visuals | flower | same user as Hyprland, scrolling layout |
| sway | work, tiling | abstract | owner's example |
| cosmic | everyday, visuals | dark-calm | modern, rounded |
| i3, bspwm, awesome | tiling | abstract | tiling default |
`sunshine-restore-visuals --session` and `sunshine-visuals apply-default-wallpaper` read this table; an owner choice of wallpaper always wins.

Seriousness ladder (used with the user's interests: how serious the visuals of a desktop should be): `minimal` > `professional` > `abstract` > `flower`.
Reason: minimal is flat and quiet (work); professional keeps structure with some character; abstract is expressive but not figurative; flower is the most decorative.
Table updates: xfce, mate, lxqt = minimal; cinnamon = professional (the owner called it work, but it is also an everyday desktop); gnome = professional; sway and tiling WMs = abstract; hyprland, niri = flower; cosmic = abstract; kde = the Sun's gate scene.

## 6. Migration (delete the duplicates)
1. `gen-pool.py` + pool.json for Sol (tests first). 2. `pick.py`. 3. Move `plasma-look` colours and `gen-de-profiles.py` onto templates.
4. Port sway, xfce (stage C proof), then niri/waybar/gnome/cosmic one PR each. 5. Delete each hand-typed colour table once its
template passes its golden test. 6. Fold the Spotify/btop generators in as consumers. `sunshine-visuals.apply_user_palette` calls the picker
instead of a single accent hex.

## 7. Tests
Property tests (no VM): every slot's chosen colour meets its `min_contrast`; the picker is deterministic and order-independent; the pool is
in gamut and ramps are monotonic in lightness; each Sun x mode produces zero contrast failures (as `design-tokens.py --check` does now);
golden files for each template; "no hex literal outside pool/templates" lint over `profiles/`.

## Owner decisions
- Wallpapers: which collections to make for each Sun and who supplies the flower/abstract/minimal art (art is not generated).
- Decided (owner): an image-derived palette MAY override a Sun's pool (`--image palette.json` adds `image:*` entries to the candidates; the formulas still enforce contrast).
- Windfall on Xfce/Cinnamon/LXQt (its README claims support; stage A limited its autostart to KDE and Hyprland).
