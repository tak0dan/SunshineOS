# Profile: the system that knows its user (design, not built yet)

Status: **design only**. Nothing here exists in the image. Owner idea (2026-12): a profile step in the installer (interests, Linux level, palette) that unifies the store, the visuals, the Starmap hints and later a few personal statistics, so the system feels like it knows the user from the first boot.

Rules this design follows: the smallest maintainable base; every number from design-math, never invented; local only; **everything is prompted, nothing is mandatory**: a user who skips every page gets exactly today's Sun defaults.

## 0. What already exists and is reused

| Need | Reused mechanism |
|---|---|
| An installer page | A Calamares `viewmodule` like `pkgs/calamares/sunshinestars` (Starmap) and `sunshineappsview`: C++ plugin, `module.desc`, one `.conf`; page order is pinned by `test/test_calamares_page_order.py` |
| Running something after install | `shellprocess@<name>` with `dontChroot: true` and `${ROOT}` (as `shellprocess-flavor.conf`); data between pages through Calamares `globalStorage`, and to the shell steps through a file in `/run/sunshine-installer/` (as `desktop-primary.json`) |
| Texts | `i18n/<lang>.tsv` word lists (`English<TAB>translation`) for shell/Python; `QLocale().name()` plus data files with English fallback for the Qt page (docs/localisation.md); the Qt `tr()` gap noted there applies here too |
| Colours | `~/Projects/design-math` (`designmath.py`, `tokens.py`) driven by `tools/design-tokens.py`; seeds = each Sun's `color` in `pkgs/sunshine-starmap/flavors/<sun>.json` |
| Sun/Moon history | `/var/lib/sunshine/care/journal/migration.jsonl` and `/var/log/sunshine/migration.log` written by `sunshine-migration`; marker `/var/lib/sunshine/flavor`; `/etc/sunshine/look` |
| Applying the look per user | `sunshine-visuals apply-user` (autostart `sunshine-user-palette.desktop`) and `sunshine-restore-visuals` |
| Store catalogue | `catalogue/apps.toml` (one list for installer, store, first update; groups System, Development, Internet, Media and games, Notes and AI, Everyday) |

Dependency on a teammate: the per-Sun colour pool, the DE/WM tags ("working", "everyday use", "visuals") and the collection selection belong to the de-visuals work. `docs/VISUALS-POOL.md` is **not in the repo yet** (checked main and the de-visuals clone). This document only fixes the *interface* it needs (3.3 and 4.2); for pool and tag details that document wins, for the profile this one.

## 1. The Calamares module `sunshineprofile`

One viewmodule, one page with three short steps inside it (not three Calamares pages: fewer `settings.conf` entries, one order test). Placement: **right after `sunshinestars`** (the Sun is known, so the palette step can offer "the colours of <Sun>") and before `sunshineappsview@primarydesktop` (the desktop page can already read the seriousness). Test: extend `test_calamares_page_order.py` with `sunshinestars < sunshineprofile < primarydesktop`.

Skippable by design:
- The page opens with one line, "Tell the system about you (optional, 1 minute, stays on this computer)", and a **Skip** button next to **Next**; Skip leaves every field unset.
- Each step has its own "Skip this step". Next is never disabled by a missing answer.
- Nothing is sent anywhere; the installer log only gets "profile: skipped" or "profile: N fields".
- The module never blocks the install: any error writes one warning to the Calamares log and the install continues with defaults.

Screen flow:

1. **Interests** (multi-select chips, none preselected) from the fixed list in 2.2. Hint: "Used to tune the store and how decorated your desktop is. Change later in Settings."
2. **Level** (one of four, or skip): *New to Linux*, *Comfortable*, *Advanced*, *I build my own system*. Only wording and defaults (4.4).
3. **Palette** (section 3): "Colours of <Sun>" (selected by default, equals skipping) and a grid of 20 presets; a preview tile shows accent, text sample and button with the contrast figure; "Adjust" opens two sliders clamped as in 3.4.

Export: on Next/Skip the module writes `/run/sunshine-installer/profile.json` (answered fields only) and sets globalStorage `sunshineProfile*`. A new `shellprocess@profile`, placed after `users` (it needs the new user's name from `users` globalStorage, as `shellprocess-usershell` does), runs `sunshine-profile install ${ROOT}`: validate, then write `${ROOT}/home/<user>/.config/sunshine/profile.toml` owned by that user, and record the install-time Sun as the first journey entry (5.4).

Strings: shell-side messages of `sunshine-profile` go in `overlay/system/usr/share/sunshine/i18n/<lang>.tsv`; the page chrome in `pkgs/calamares/sunshineprofile/i18n/<lang>.json` (same pattern as the Starmap's `flavors/i18n`), chosen by `QLocale().name()`, English fallback. Interest and level names are **ids** in the file; texts exist only in the i18n data. `test_i18n_coverage` is extended to the new keys for uk, es, fr.

## 2. The profile data file

Location: `~/.config/sunshine/profile.toml` (per user: it is the user's own data, hand-editable, needs no root). One versioned TOML (the repo already uses TOML for the catalogue and tools.conf; `tomllib` reads it, a 30-line serializer writes it, no dependency). Absence of a field means "use the Sun".

### 2.1 Schema (`format = "sunshine-profile-1"`)

```toml
format  = "sunshine-profile-1"      # reader refuses a higher major, ignores unknown keys of the same major
created = "2026-12-30"              # date only, no time, no machine id
interests = ["development", "gaming"]   # ids from 2.2; empty or missing = unset
level   = "comfortable"             # new | comfortable | advanced | builder; missing = unset
visuals = "auto"                    # auto | calm | balanced | expressive (seriousness, 4.2)

[palette]
source = "preset"                   # sun | preset; missing = sun
preset = "P07"                      # id from 3.2 when source = preset
hue_shift    = 0                    # -30..30 degrees (3.4)
chroma_scale = 1.0                  # 0.6..1.2

[store]
preselect = ["development"]         # defaults to interests

[stats]
enabled = false                     # opt-in (5.1)
```

Rules: an unknown interest id is ignored (fail soft); a corrupt file is renamed `profile.toml.bad` and defaults are used, with one line in `sunshine-doctor`; writes are atomic (temp file + rename) through one writer, `sunshine-profile set`. There is **no free-text field**, so nothing personal can be typed into it.

### 2.2 Interest list (fixed ids, extended only by adding)

`development`, `gaming`, `design`, `video-audio`, `office`, `science-math`, `security`, `server-admin`, `ai-ml`, `hardware-electronics`, `reading-writing`, `social-web`, `minimalism`, `customisation`. They live in one data file `/usr/share/sunshine/profile/interests.toml` (id, i18n key, store groups/tags, visuals nudge, Starmap associations). Installer page, store, Starmap and Settings all read it: **one source**.

### 2.3 Tool

`sunshine-profile`, one small Python script in `sunshine-base` (same `ui.sh`/`i18n.py` conventions): `show`, `set KEY VALUE`, `edit` (small GUI/TUI, also opened from Welcome), `reset`, `export`, `install ROOT`, `validate`. No daemon.

## 3. Palette: 20 presets from design math

### 3.1 Principle

No hex value is typed by hand. A preset is `(hue, chroma class, lightness class)` and its colour is **computed** with `designmath.oklch(L, C, h)`; `tokens.py` then derives surfaces, text roles, accent fill and semantic colours exactly as for the Suns. The table is *generated* into `/usr/share/sunshine/profile/palettes.json` by `tools/gen-palettes.py` (a sibling of `design-tokens.py`), and a test regenerates it and fails on drift (same rule as `docs/tools-style-tokens.json`).

### 3.2 The 20 presets

12 hues at 30 degree steps anchored on Sol's own hue, `h_k = h_Sol + 30*k`, k = 0..11, at the accent lightness/chroma `tokens.py` uses: P01..P12. Eight more by two multipliers, not by taste: 4 **muted** (chroma x 0.35, hues h_Sol + 0/90/180/270; the calm/work look) and 4 **deep** (L - 0.12, chroma x 1.1, same four hues; dark rooms): P13..P20. Names are i18n keys from a nearest-colour-name lookup over a fixed OKLCH anchor table (computed, no per-preset literal). The 12+4+4 split is open question 3.

"Colours of <Sun>" is not one of the 20: it is `source = "sun"`, the seed from the Sun's flavour file (later its colour pool). A Sun may ship extra presets in its pool; the picker lists `palettes.json` plus the pool.

### 3.3 Interface to the per-Sun colour pool (teammate)

The profile asks the pool one question: `pick(sun, seed_or_preset, role) -> hex` (roles: accent, surface, wallpaper tint). With `source = "sun"` the Sun's pool answers; with a preset the same formulas run on the preset seed. A preset is a seed, so every consumer that accepts a seed works unchanged (custom looks in `sunshine-visuals` already take `--primary/--accent` and derive the rest). Without the pool, stage 1 uses only the Sun's `color`.

### 3.4 Adjustments and their limits

Two sliders, both multiplicative on OKLCH, never free hex: `hue_shift` in [-30, 30] degrees (one hue step) and `chroma_scale` in [0.6, 1.2]. The result always goes through `designmath.fit_contrast` against the surface it sits on (targets from `tokens.CONTRAST`: text 7, muted 4.5, UI 3, on-accent 4.5) and must pass `in_gamut`; the page shows the ratio, and an adjustment that cannot reach the targets is clamped, not refused. Tests: for the 20 presets, the Suns and 500 random (hue_shift, chroma_scale) pairs every role meets its target in light and dark (the style of `design-math/test_tokens.py`).

## 4. Consumers

### 4.1 Store (stage 1)

`interests.toml` maps each interest to catalogue groups and tags (`development` -> Development; `gaming` -> Media and games; `office` -> Everyday ...). The store reads `[store].preselect` (default `interests`) and (a) opens with those categories first as filter chips, (b) in the installer's `sunshineappsview` page ticks nothing by itself (installing is a bigger act than sorting) but sorts those groups first with "suggested for you". **The store only grows** (owner rule): the profile reorders and highlights, never hides a source or function; "Show everything" is one click. Tests use a scratch `HOME` with a profile fixture (store tests once emptied a real queue): assert order, and that the full list stays reachable.

### 4.2 DE/WM visuals seriousness

| Level | Tag used | Collection | Example |
|---|---|---|---|
| calm | working | minimal / work | XFCE, Cinnamon |
| balanced | everyday use | mixed | KDE, GNOME |
| expressive | visuals | flowers, abstract | Hyprland, sway, niri |

`auto` = the DE's own tag (owner mapping: XFCE work, Hyprland minimalism brought to beauty, sway abstract). Interests nudge `auto` by one step at most, from a deterministic table in `interests.toml`: `design`, `customisation` toward expressive; `office`, `server-admin`, `reading-writing` toward calm. An explicit `visuals = "calm"` beats everything. Consumers are `sunshine-visuals` and `sunshine-restore-visuals`: they pre-check the matching collection in the existing all/none/selected asset checkboxes and never apply without that consent flow.

### 4.3 Starmap hint marks

The Starmap (`sunshinestars` page and the on-system map) draws a small ring over a Sun or Moon associated with one of the user's interests. Table in `interests.toml`: `[[hint]] interest, kind = "sun"|"moon", id, text_key`. Illustrative rows (final table is a content task; a test requires every id to exist in `flavors/*.json`):

| Interest | Hint |
|---|---|
| security | Asmodeus |
| development | Sol, Sangvinius; Moons shipping toolchains |
| gaming | the gaming Moon |
| minimalism | light Suns |
| level builder | Sirius (declarative), "Compose a Sun" |

Marks are decoration: they never change which Suns are available; the tooltip gives the reason ("because you chose Security"). Level `new` hides marks on `preview`-stability Suns (stability is in each flavour file). A missing id is no mark, not an error.

### 4.4 Level

`level` changes wording and defaults only: `new` gets fuller explanations and Welcome's first-update guidance; `advanced` and `builder` get terse text, the compose screen link and `sunshine-doctor` details. No feature is locked behind a level.

## 5. Usage statistics and the journey

### 5.1 Privacy design (gates everything below)

1. **Off by default, opt-in**, asked once in plain words with "no" highlighted (installer page or `sunshine-profile stats on`). `enabled = false` means no collector runs and nothing is stored.
2. **Local only.** No network code in the collector; its user unit sets `IPAddressDeny=any`, and a test scans the sources for socket/http use.
3. **Aggregated durations only**: rows `(day, category, seconds)`. No keystrokes, window titles, file names, paths, command lines, content, sub-day timestamps or session lists.
4. **One command to inspect and delete**: `sunshine-profile stats show` prints the whole database as stored; `stats wipe` deletes it; `stats off` stops collection. Deleting `~/.local/share/sunshine/stats/` is equivalent. `sunshine-doctor` and the care journal report only on/off and size.
5. **Exportable** as plain JSON; **excluded** from `sunshine-converge`, health reports and bug-report bundles (a test lists what the bundles collect and asserts the stats directory is absent).
6. Per user, never system-wide; the collector is a `systemd --user` timer, no root, no daemon of its own.

### 5.2 "Language use": two meanings, defined honestly

**A. Programming languages (the card the owner described).** Data sources, cheapest first:

| Source | Tells | Cost / limit |
|---|---|---|
| Process sampling every 60 s by a user timer: map interpreter/compiler names (`python`, `cargo`/`rustc`, `gcc`, `node`, `go`, `javac`, `php`, `blood` ...) to a language | time a toolchain was running | a `/proc` scan, about 1 ms per tick; misses time spent only reading or typing code |
| Shell hook (the `sunshine-prompt-*` packages already run per command): count only the first word mapped to a language, never the command line | commands per language | free where our prompts are used |
| Editor activity: file extension at save time, only for editors we ship configuration for | languages written | one small plugin per editor; **stage 5, optional** |
| Git file-extension histogram (`git log --numstat`, run by the user on request) | languages committed | pull model: only when the card is requested |

Never read: contents, repository names, paths. The name-to-language map is one extendable data file.

**B. Human languages.** Facts available everywhere and for free: configured locale and keyboard layouts. Time per *active* layout needs one backend per compositor (Hyprland `hyprctl`, KDE D-Bus, GNOME `gsettings`): optional and later. Where a desktop has no backend the card says "not available on this desktop" instead of guessing.

### 5.3 Personalised card

Shows: top 5 programming languages as bars (30-day and all-time share), total tracked hours, longest day streak, the Sun the user is on and for how long (5.4), the palette colours. No project names or paths. Rendering: one SVG made by `sunshine-profile card` from a template whose colours all come from the palette tokens (so it matches the visuals); written to `~/Pictures/sunshine-card.svg` (PNG via `rsvg-convert`/`magick` when present). Shown in a Welcome tile and optionally one `sunshine-fastfetch` line (top language). The user previews it before it is written and can strip bars; the system never uploads it.

### 5.4 Starmap journey (no new tracking)

Read from what is already logged: `migration.jsonl` (care journal) and `/var/lib/sunshine/flavor`, plus the install-time Sun recorded once by `shellprocess@profile` as the first entry. `sunshine-profile journey` lists `(date, from, to, kind: install|migrate|moon|custom)`; the Starmap draws the visited Suns as a connected path, a custom Sun as its own final star. It needs no stats opt-in because it only reads logs the system already keeps. Gap to verify: if care retention prunes the migration journal, the profile keeps a small append-only `~/.local/share/sunshine/journey.jsonl` (date and ids only), open question 9.

## 6. Staged plan (value / size)

| Stage | Content | Size | Reuses | Tests |
|---|---|---|---|---|
| **1** | `profile.toml` schema; `sunshine-profile` (`show/set/reset/validate`); `interests.toml`; store reads `preselect` (reorder/highlight only); palette = the Sun's own colour only; asked once on first login via Welcome (no installer page yet) | smallest | store, Welcome, `design-tokens` seed, tools i18n | schema/validate, corrupt file falls back, store order with scratch HOME, full list reachable, i18n coverage |
| 2 | Calamares `sunshineprofile` page (interests, level, skip everything) + `shellprocess@profile` | medium (one viewmodule modelled on `sunshinestars`) | sunshinestars/appsview code, globalStorage, `/run/sunshine-installer`, shellprocess | page-order test; skip path leaves defaults unchanged; built only by the normal Calamares build |
| 3 | 20 presets + adjustments (generated `palettes.json`), seriousness mapping to the de-visuals tags/collections, Starmap hint marks | medium | `designmath`, `tokens`, `sunshine-visuals` seed input, de-visuals pool, starmap drawing | generation drift test, 500-pair contrast property test, hint ids exist |
| 4 | Journey view (read-only, from logs) | small | care journal, starmap | journey from a fixture journal |
| 5 | Opt-in stats collector (process sampling + prompt hook), `stats show/wipe/off`, card SVG | medium-large | `sunshine-prompt-*`, user timers, fastfetch | privacy tests (no network, no paths in db, wipe removes all, absent from bundles), card golden render |
| 6 | Optional: editor plugins, human-language time per compositor, Moon hints | open | | per backend |

Design-time work needs no VMs or ISO builds; stage 2 is verified through the normal Calamares build and the existing matrix, not a new framework.

## 7. Open questions for the owner

1. Profile per user in `~/.config/sunshine/profile.toml` (proposed) or system-wide in `/var/lib/sunshine`?
2. For Suns where visuals do not apply (NixOS, TempleOS), hide the palette step?
3. The 20 presets: 12 hues + 4 muted + 4 deep (proposed), or 20 equal hues at 18 degrees?
4. Seriousness words: "calm / balanced / expressive" or exactly the DE tags ("working / everyday / visuals")?
5. Stats scope: is process and prompt sampling enough for the card, or also editor and git data (more code, more privacy surface)? Is the human-language side wanted?
6. Card sharing: file only (proposed) or an opt-in publish button (breaks 5.1 rule 2, needs its own decision)?
7. Is the 14-item interest list right, and who writes the interest -> Sun/Moon association table (content, not code)?
8. Confirm levels never hide features.
9. May the profile keep its own journey list if care retention prunes the migration journal?
10. Stage 1 asks at first login in Welcome before the installer page exists: acceptable, or wait for stage 2?
