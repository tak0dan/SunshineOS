# The look of the Sunshine tools: design system v2

One look for every `sunshine-*` tool, terminal, window, notification and report. Version 2 (2026-12-24) adds a full token system on top of the
v1 look (sections further down, still the reference for the existing terminal output). **Every number below is derived, none is chosen:**
`tools/design-tokens.py` reads `~/Projects/design-math` (`tokens.py`, `designmath.py`), writes `docs/tools-style-tokens.json` and fails when any
contrast pair misses its target. Re-run it after any seed or base change; consumers read the JSON, never copy a value into code.
Side-by-side review page: `docs/tools-style-preview.html` (built by `tools/build-style-preview.py`).

## 1. Inputs and rules of derivation

| Input | Value | Why |
|---|---|---|
| seed | the sun's own colour from `pkgs/sunshine-starmap/flavors/<sun>.json` (Sol `#ffc46b` is the default) | the tool wears the sun the system is on |
| base | 16 px (GUI), 1 cell = 8 x 16 px (terminal) | body size; a cell is `2u` wide and `base` tall |
| grid `u` | 4 px = gcd(base, 4) | every size is a whole multiple |
| ratio `rho` | sqrt(2) | spacing and radii double every 2 steps; type uses sqrt(rho), doubles every 4 steps |

## 2. Type (GUI px; line height `lh(s) = ceil_grid(s*(1.2+0.4*base/s))`)

| Step | -1 | 0 | 1 | 2 | 3 | 4 | 5 | 8 |
|---|---|---|---|---|---|---|---|---|
| size / line | 12/24 | 16/28 | 20/32 | 24/36 | 28/40 | 32/48 | 40/56 | 64/84 |
| role | caption, badges | body, step list | step title | card title | status hero sub | status hero title | big number | splash only |

The floor is 0.75 x base (12 px): nothing smaller. Roles: hero title step 4, card title step 2, body step 0, evidence/log text step -1 in the
system monospace. Weights: regular and bold only (two weights, no more). Terminal: one size; hierarchy is bold, dim and colour, never size.

## 3. Spacing, radii, controls

Spacing `s(n) = snap(16 * sqrt2^n)`: -3: 4, -2: 8, -1: 12, 0: 16, 1: 24, 2: 32, 3: 44, 4: 64, 5: 92, 6: 128.
Radii (same law): 4, 8, 12, 16, 24, 32, 44, 64 for steps -3..4. Nested shapes: `r_inner = r_outer - pad` (`design-math` `inner_radius`), so a
button (12) inside a card (24, pad 12) keeps concentric corners.
Control height `lh(base) + 2*pad(-2)` = 28 + 16 = **44 px** (also the minimum touch/click target). Window padding step 1 (24), gap between cards
step 0 (16), inside a card step -1 (12), icon-to-label step -2 (8).
Terminal mapping (cell = 8 x 16 px): step -2 (8 px) = 1 column; step 0 (16 px) = 2 columns (item indent and table gutter, as in v1:
`layout.item_indent=2`, `layout.table_gap=2`); step 1 (24 px) = 3 columns (card inner padding); one blank row between sections.

## 4. Elevation (shadow law: `y = snap(u*rho^e)`, `blur = 2y`, `alpha = 0.30/sqrt(blur/u)`, colour = seed hue at L 0.15)

| Level | y | blur | alpha | used for |
|---|---|---|---|---|
| 1 | 4 | 8 | 0.212 | cards at rest, buttons |
| 2 | 8 | 16 | 0.150 | hovered card, drawer |
| 3 | 12 | 24 | 0.122 | popovers, notification |
| 4 | 16 | 32 | 0.106 | dialogs (restart-needed, restore point) |
| 5 | 24 | 48 | 0.087 | the window over the desktop |

In dark mode elevation is carried by surface lightness (next section); the shadow stays but is not relied on. Terminal: no shadows; a card is
a rule line (`─`) top and bottom, an inset is a 2-column indent.

## 5. Colour roles (per sun, light and dark, all in `docs/tools-style-tokens.json`)

Surfaces are the sun's hue at chroma `min(C_seed*0.15, 0.02)`; dark base L 0.17, light 0.98, each level moves 0.04 away from it.
`surface` window, `surface_raised` card, `surface_overlay` popover/drawer, `surface_inset` log/evidence well.

| Role | Target contrast | Rule |
|---|---|---|
| `text` | >= 7 (AAA) on every surface | seed hue fitted to the worst surface |
| `text_muted` | >= 4.5 | hints, timestamps |
| `ui` | >= 3 | borders, dividers, icons, focus ring |
| `accent` + `on_accent` | >= 4.5 | filled button/badge; text on it is black or white, whichever is better |
| `accent_ui` | >= 3 on `surface` | the sun colour as a shape (progress bar, sun rays, hero) |
| `success` `warning` `danger` `info` (+`on_*`) | >= 4.5 | fills (badges, banners); hues 145, 85, 25, 250 |
| `*_text` | >= 4.5 on all three text surfaces | status words and icons on plain surfaces |

Decision: status colours are derived once from Sol's seed and shared by every sun, because a sun with no chroma (Polaris, white) cannot carry
meaning and "green means done" must hold everywhere. Only surfaces, text tint and accent change per sun. The 14 suns (sol, sirius, betelgeuse,
capella, polaris, canopus, eirwen, eliz, midra, priorus, temple, asmodeus, ferruginea, sangvinius) x 2 modes = 644 role values, all checked by `tools/design-tokens.py --check`
(0 failures at this commit). **Never put colour alone on a state:** every state also has a glyph and a word.
Terminal colours are the same roles: truecolor (`COLORTERM=truecolor`) uses the hex; 256-colour uses `ansi256` (nearest in OKLab, computed
into the JSON); 8/16-colour maps `text` -> default, `accent`/`warning` -> yellow, `success` -> green, `danger` -> red, `info` -> cyan, muted -> dim.
Dark/light in the terminal: follow `COLORFGBG` or the OSC 11 reply when available, else dark; a tool never sets the background.

## 6. Motion

Duration law `t(d) = 80 * (1 + ln(1 + d/4))` ms for a travel of `d` px: 4 px 135 ms (hover, press, check mark), 8 px 168, 12 px 191, 16 px 209
(panel/drawer slide), 64 px 307 (hero state change), 256 px 414 (page change). Standard interactions use travel <= 12 px, so **<= 191 ms**.
Easing: the platform's ease-out (CSS `ease-out`, Qt `OutCubic`) for entering, ease-in for leaving. *Gap: design-math has no easing law; until
it gets one (open item for the owner) only the two keywords are used, no custom curves.*
Purposeful motion only: progress, state change, the success moment, the sun-ray pulse of an idle hero (1 cycle per 4 x 414 ms, `opacity` only).
Terminal frame time stays `timing.frame=0.09` (redraw with `\r`, no full-screen clears, no flicker). Everything stops under
`SUNSHINE_REDUCE_MOTION=1`, `motion=reduced`, `NO_COLOR` pipes, or the desktop's reduced-motion setting; then state changes are instant and
progress is a static bar with a number. Animations use no timers faster than the frame time and no busy loops.
Progress never lies: a determinate bar only with a real fraction; otherwise the moving graph with elapsed time, and the ETA appears only
after 3 samples and is shown as a range (`about 2 min`), never a countdown that resets.

## 7. States (each = glyph + word + colour role + motion)

| State | Glyph (cozy / plain / ascii) | Colour | Motion |
|---|---|---|---|
| idle / ready | `☀` / `☀` / `*` | `accent_ui` | slow ray pulse |
| working | graph + elapsed | `accent_ui` | moving graph (terminal), arc sweep (GUI) |
| success | `✔ ☕` / `✔` / `+` | `success_text` | check draws in 135 ms, one soft ray burst |
| warning | `!` | `warning_text` | none |
| error | `✘ 🫖` / `✘` / `x` | `danger_text` | none (never shake) |
| needs reboot | `↻` / `↻` / `R` | `info_text` + `accent` button "Restart now" | none |
| fixed by fallback | `↺` | `success_text` | none |
| skipped / n/a | `–` | `text_muted` | none |

### 7a. Mapping of the framework state vocabulary (docs/FRAMEWORK-SPEC.md sec 2; no extra states are invented)

| Framework state | Visual state (row above) | Word shown (en) |
|---|---|---|
| check `ok` / `issue` / `not-applicable` / `could-not-run` | success / by severity / skipped `–` + reason / warning + "could not run: reason" | OK / Problem / Not applicable / Could not check |
| severity info, low, medium, high, critical | info_text `i`, muted `!`, warning_text `!`, danger_text `✘`, danger fill badge | Info, Low, Medium, High, Critical |
| step `pending` / `running` | muted `·` / working | Waiting / Working |
| step `succeeded` / `verified` | success `✔` / success `✔✔` (terminal: `✔ verified`) | Done / Verified |
| step `unverified` | warning `!` | Done, not verified |
| step `failed` / `timed-out` | error `✘` | Failed / Timed out |
| step `skipped(why)` / `cancelled` | skipped `–` + why dim | Skipped: why / Cancelled |
| step `manual` | warning `!` with the exact command in the evidence well | Needs you |
| step `rolled-back` | fixed `↺` in info_text | Rolled back |
| hero `idle` `checking` `planning` `working` `waiting` | idle ray pulse / working (arc) / working / working / muted, rays still | one sentence each |
| hero `success` / `success-with-warnings` | success moment / success with a warning badge | All good / Done, with notes |
| hero `needs-reboot` `needs-restart` `needs-logout` | needs-reboot card, primary button Restart now / Restart services / Log out | by name |
| hero `needs-attention` / `failed` | warning hero (sun behind cloud) / error hero | Needs attention / Failed |
| hero `rolled-back` / `offline` | fixed hero (sun, return arrow) / muted hero (sun, no rays) + "works offline" note | Rolled back / Offline |
| ladder kind `strategy` `alt-source` `escalation` `manual` `external` | same row shape; the kind is a dim tag after the name | tag text |
| `blocked_by` (lock, no-network, no-space, no-root, no-tty, live-medium, container, partial-upgrade-risk, battery, policy, user-declined, held-package) | warning card "Waiting because: reason" with the one action that unblocks it | reason sentence |
| restore point btrfs / rsync / config-only / none | restore-point card with the kind as a badge; `none` is a warning badge, never hidden | kind name |
| update stages preflight trust mirrors news snapshot download install migrations foreign verify restart-check health | the step timeline in this order, stage names localised by UX/L10N | stage name |

Ladder view data is `list of {strategy, kind, state, error, seconds}` (spec sec 7): one row each; `error` is the dim reason, `seconds` right-aligned.

## 8. Terminal spec (ui.sh / sunshine_ui.py; new primitives are added, existing names never change)

1. **Header block**: `☀ Sunshine <tool>` bold accent, right side dim `sun · version`, one rule (`─`) below, then one blank row. Width = terminal width, max 100.
2. **Section**: unchanged v1 (`☀ Title`). **Step timeline**: `[2/5] Title` rows; done rows collapse to one line with duration right-aligned.
3. **Progress**: `label  ▕█████░░░░░▏ 42%  about 2 min` (determinate), or the v1 graph. Bar glyphs `▕ █ ░ ▏`; ascii: `[=====-----]`.
4. **Fallback ladder** (strategy 1 failed -> 2 -> worked), one row per strategy, indent 2: `✘ 1  Reinstall from cache   not found` /
   `✘ 2  Reinstall from mirror   timeout` / `✔ 3  Reinstall from offline payload   fixed in 4s`; the failed reasons dim; unreached strategies `–`.
5. **Card** (before/after summary, issue): rule line, title bold, `key  value` rows (kv), `before → after` with `→` (ascii `->`), rule line.
6. **Table**: v1 (`sun_table`), bold header, columns gap 2, cut with `…`, never wrapped.
7. **Modes**: *compact* (default when not a tty or `-q`): one line per result, no graph. *verbose* (`-v`): adds evidence and the command tried, dim.
   *plain* (screen reader, `SUNSHINE_PLAIN=1`, `NO_COLOR`+`TERM=dumb`): no glyph-only meaning, words first (`OK:`, `FAILED:`), no redraws, no animation, no box drawing.
8. **Fallbacks**: truecolor -> 256 -> 16 -> none by `COLORTERM`/`TERM`/`NO_COLOR`; `TERM=linux`, `TERM=dumb` and `LANG` without UTF-8 use ascii glyphs;
   width < 60: card rules shrink, the right-aligned column drops under the label; width < 30: v1 narrow graph. Localised strings (uk/es/fr run
   about 30 % longer than en) must be cut with `…` at the width; the QA overflow check enforces it. Works the same in tty, ssh, konsole, kitty, foot, alacritty (escape codes limited to SGR, `\r`, cursor hide/show).

### 8a. API of the v2 primitives (added; no v1 name changed. Callers use `hasattr` / `declare -F` so older libraries keep working)

| Python `ui.` | Shell | What it prints |
|---|---|---|
| `header(tool, version=None, sun=None)` | `sun_header TOOL [VERSION [SUN]]`, `sun_banner TOOL` (terminal only) | brand block, rule, blank row; compact: one line |
| `progress(label, total=100)` -> `Progress.update(n, label=None)`, `.finish()` (also a context manager) | `sun_progress LABEL DONE TOTAL`, `sun_progress_end` | `label  ▕██▌░░▏ 42%  about 2 min`; moves only forward, 100% only after finish, ETA a range after 3 samples |
| `bar(fraction, width)` | `sun_bar PERCENT [WIDTH]` | the bar cells (eighths of a cell) |
| `timeline(steps)` -> `Timeline`: `with tl:`, `tl.step(name)` (context), `tl.start/done(name, verified=False)/fail(name, why)/skip(name, why)` | (shell tools use `sun_step` / `sun_run`) | `[2/5] Title` rows, duration right-aligned; one write per frame; no animation: one line per finished step |
| `ladder(rungs)` rungs = dicts `strategy, kind, state, error, seconds` (state: failed, timed-out, ok, verified, skipped, pending) | `sun_ladder` (TSV on stdin: strategy, state, error, seconds, kind) | one row per strategy |
| `ladder_run(label, [(name, fn[, kind])...])` -> `LadderResult(ok, name, value, attempts)` | | tries each rung behind the graph until one returns, prints the ladder |
| `card(title, rows, kind="info")`, `before_after(title, [(label, before, after)])` | `sun_card TITLE [kind]`, `sun_before_after TITLE` (TSV on stdin) | rule, bold title, `key  value` rows, rule |
| `grid(rows, title=None)` | (`sun_table`) | header, rule under it, columns shrunk widest first, record form when it cannot fit |
| `detail(text)` | `sun_detail TEXT` | dim line, verbose mode only |

**Modes (env, or `tools.conf`)**: `SUNSHINE_PLAIN=1` / `a11y=screenreader` (words, no colour, no redraw, no box drawing), `SUNSHINE_ASCII=1` / `ascii=on` or a
non-UTF-8 locale (the `ascii.<key>` values of `ui-style.conf`), `SUNSHINE_UI_MODE=compact|verbose` / `ui_mode=`, `SUNSHINE_THEME=light|dark|auto` / `theme=`
(auto reads `COLORFGBG`), `SUNSHINE_SUN=<sun>` / `sun=` (the accent follows the sun), `SUNSHINE_REDUCE_MOTION=1`. 16-colour terminals (TERM without `256`, no `COLORTERM`)
use `color16.*` (nearest hue, checked by a test).

**Colours are generated**: `tools/gen-ui-colors.py` writes `light.color.*`, `dark.color.*` and `sun.<sun>.<mode>.accent` from `docs/tools-style-tokens.json`
(Sol's status roles, one meaning everywhere). The token's own ansi256 index is used when it reaches AA on the design surface and on the usual terminal background of the
mode; otherwise the nearest xterm colour that does. A test fails when the file is stale. The `color.*` lines at the top of the file are the v1 palette, now only a fallback.

On a terminal, `ok/bad/item/bullet/kv` lines wider than the screen wrap at spaces with a hanging indent; into a pipe they stay one line (logs and the health scanner read them).

## 9. GUI spec (Qt; one window style for update, health, fix, first-aid)

- Window: width 640 base (min 480), padding step 1 (24), surfaces and shadow level 5 from the tokens; follows the Plasma/Hyprland palette for
  surfaces and text when it passes the contrast checks, otherwise the sun tokens; the sun accent is always applied.
- **Hero** (top): status illustration 96 px (step 4 type beside it) with the state glyph and title (step 4, 32/48), one sentence (step 0,
  `text_muted`). Idle: sun with rays; working: rays rotate slowly (reduced motion: still); success: check inside the sun; error: sun behind a
  cloud, no red flood; needs reboot: sun with a restart arrow.
- **Step list** below: rows 44 px high, glyph, title, right-aligned duration; the active row is `surface_raised` with accent_ui left edge (4 px).
- **Details drawer** ("Why / Evidence / What I tried"): slides 16 px in 209 ms from the bottom of a card, `surface_inset` well for evidence in monospace step -1, copy button gives the report without personal data.
- **Cards**: restart-needed and restore-point (radius 24, pad 24, elevation 1; the primary action is an `accent` button 44 px high, radius 12; secondary is outlined with `ui`).
- Keyboard: Tab order follows reading order, Enter/Space activate, Esc closes the drawer, focus ring 2 px `accent_ui` offset 2 px; Alt+D toggles details. Every control has an accessible name; state changes are announced (accessible description updates).
- HiDPI: all sizes are logical px; icons are SVG; no bitmap scaling. Tray/notifications: title (bold), one body line, one action; icon is the state glyph; no sound; same words as the terminal.

## 10. Reports (text / HTML / JSON-share) and notifications

One structure: summary line, per-issue block (`id`, state, what was found, what was tried in ladder order, result), before/after, timings.
Share mode removes hostnames, user names, home paths (`~`), MAC/IP addresses and serials. The HTML report is the card/ladder layout with these tokens
(light and dark through `prefers-color-scheme`), no external assets. Text report = plain mode of section 8.

## 11. Review process

The visual team (VIS-CLI, VIS-GUI, VIS-QA) submits captures to `docs/img/tools-style/`; VIS-LEAD reviews against this document and lists every
screen and state in `docs/tools-style-preview.html`. A screen is "done" only with a rendered capture, a contrast check from the JSON and the
no-colour / narrow / reduced-motion variants.

---

# v1 reference (the existing terminal look, still valid)

## The look of `sunshine-update` (v1)

One look for every `sunshine-*` tool: the look of `sunshine-update`. It lives in three places and nowhere else:

| What | File |
|---|---|
| the style data (palette, glyphs, graph frames, timings, indents) | `overlay/system/usr/local/lib/sunshine/ui-style.conf` |
| the shell library (sourced) | `overlay/system/usr/local/lib/sunshine/ui.sh` |
| the Python library | `overlay/system/usr/local/lib/sunshine/sunshine_ui.py` |

Both libraries read the same data file. A tool never prints an escape code of its own, never carries its own glyph or colour,
and gets its words from the caller (`loc "text"` / `i18n.tr("text")`; the translation word lists are untouched).
`test/test_ui_style.py` checks all of this (golden outputs of both libraries, parity of their defaults, and a scan that fails when a
migrated tool prints raw ANSI or bypasses the library).

## What `sunshine-update` looks like (the reference)

![sunshine-update, finished](img/tools-style/update.png)
![a step in progress](img/tools-style/update-spinner.png)

Shared window colours, accent and opacity: `lib/sunshine_theme.py` (`palette=`, `opacity=`, `theme=` in tools.conf; default 70 %,
cards 85 %, some bright themes are made more solid so that text stays readable). Muted and status text sit on cards only.

Captured with `tools/ansi-shot.py` (a pty, a terminal emulator, headless Chrome), 72 columns.

- **Section heading** (`sec`, `say`): a blank line, then `☀` and the title in bold warm yellow (256-colour 220).
  With `cozy=off` the heading mark stays `☀` and the success mark is `✔`.
- **Success line** (`ok`): `✔ ☕ text` in green (night: Rosé Pine pastel blue, 156/207/216).
- **Failure line** (`bad`): `✘ 🫖 text` in red (night mark `🌑`), followed by a dim hint line (two spaces) and the tail of the failed command's log.
- **A step that works** (`sun_run`, `sun_wait`): a moving graph of twelve characters, two spaces, the label, in yellow (night: Rosé Pine iris).
  One line, redrawn with `\r` every 0.09 s, never wrapped (the label is cut with `…` to the width; the last column stays free).
  After 5 s the elapsed time (`  7s`) is added. Below 30 columns the graph is 6 characters wide. The cursor is hidden while it runs and
  comes back on Ctrl+C, TERM and HUP. The finished step replaces the line with the success or failure line.
- **Graphs** (a moving window over a frame list, not a spinner): `bars ▁▂▃▄▅▆▇█`, `wave ∿∽≈~≋`, `eq`, `pulse ·∘○◌◎●◉`;
  `auto` (default) switches graph every 14 frames. `graph=bars|wave|eq|pulse` in tools.conf fixes one. Real frames:

  ```
  bars  [▁▆▅▂▃▄▇▂▅▂▇▄] [▂▇▄▃▂▅▆▁▄▃█▃] [▃█▃▄▁▆▅▂▃▄▇▂]
  wave  [∿≋∿∽≋∿∽~∿∽~~] [∽~~≈~~≈∿~≈∿≋] [≈∿≋∿∿≋∿∽≋∿∽~]
  eq    [▁▆▅▁▅▄▂▅▃▁█▃] [▂▄▇▂▃▆▁▃▅▁▆▅] [▄▂▅▄▁█▃▁▇▂▄▇]
  pulse [·●∘·●○◎●○○◎○] [∘◉·∘◉◌◌◉∘·●∘] [○◎●○○◎○○·∘◉·]
  ```
- **Closing** (`cozy_done`, `sun_success_anim`): the warm line "All done. Have a warm cup of tea and enjoy the sunshine ☀️🍵" in yellow
  (night, from 22:00 to 08:00: "You really should rest now…" in iris), and on a terminal the website's logo animation with the tool's own message.
- **Night**: 22:00–08:00 local time, or `night=on|off` in tools.conf.
- **Other forms in the update tool**: a skipped-packages list under a bold yellow heading with `•` bullets; questions as `text [Y/n]`,
  one key, no answer is no; the guided window (`SUNSHINE_GUIDED`) gets the same lines through a progress file.

### When it is not a terminal

| Situation | Behaviour |
|---|---|
| stdout is a pipe/file, or `NO_COLOR` set, or `TERM=dumb` | no escape codes at all; no graph (one `label ...` line before the result); glyphs stay (UTF-8) |
| `animation=off` in tools.conf | colours and glyphs, no graph, no logo animation |
| `SUNSHINE_REDUCE_MOTION=1` or `motion=reduced` | the same: colour kept, nothing moves |
| `TERM=linux` (console) | colour yes, ascii marks, graph and logo animation no (the console font lacks the characters) |
| narrow terminal | graph 6 wide below 30 columns; labels and tables are cut with `…`, never wrapped |

Captured with `TERM=dumb` on a terminal (the same text as a pipe):

```
☀ Updating the system
✔ ☕ Restore point made
Refreshing package lists ...
✔ ☕ Refreshing package lists
✘ 🫖 Failing step
  Check the output above; sunshine-doctor --fix repairs what is safe.
boom
```

## The shared building blocks

Same shapes in both libraries.

| Shell | Python | Output |
|---|---|---|
| `sec "Title"` | `ui.sec("Title")` | `☀ Title` (heading) |
| `sun_step 2 5 "Title"` | `ui.step(2, 5, "Title")` | `☀ Title  (2/5)` |
| `ok` / `bad` | `ui.lead_ok` / `ui.lead_bad` | `✔ ☕ text` / `✘ 🫖 text` (lead lines) |
| `sun_item ok\|bad\|warn\|info\|fixed text` | `ui.ok` `ui.bad` `ui.warn` `ui.info` `ui.fixed` | `  ✔ text`, `  ✘ text`, `  ! text`, `  i text`, `  ↺ fixed: text` (under a section) |
| `sun_kv key value` | `ui.kv(key, value)` | `  key           value` |
| `printf 'a\tb\n…' \| sun_table` | `ui.table(rows)` | aligned columns, bold header, clipped to the width |
| `sun_summary OK WARN FAIL [FIXED]` | `ui.summary(ok=, warn=, fail=, fixed=)` | `3 ok, 1 warnings, 0 problems`, green; red when failures |
| `sun_wait` / `sun_run label cmd…` | `with ui.working(label):` / `ui.run(label, fn)` | the graph, then ok/bad |
| `sun_confirm "text" [y\|n]` | `ui.confirm("text", default=False)` | `text [y/N]`, one key; no terminal = the default |
| `cozy_done` | `ui.done()` | the warm closing line |

`sun_item bad` / `warn` keep the shape `  ✘ text` and `  ! text` that `sunshine-health-scan` (the tray widget's counter) reads. Do not change
the marks without changing that tool and `test/test_health_scan.py`.

## Style data format

`key=value` per line, no quoting; colours are SGR parameter strings (`38;5;220`). Keys: `color.*`, `glyph.*`, `cozy.*`, `plain.*`, `graph.*`
(frame lists are space-separated words), `timing.*`, `layout.*`. Without the file the libraries print plain ASCII (`* + x !`) instead of failing.
Adding a key means adding it to the file and to both libraries; the parity test lists the keys each library reads.

## Inventory of the tools and their output style

Measured on this tree: of the ~140 `sunshine-*` executables, 40 shell tools already load `ui.sh` (they were already in the update look through `sec/ok/bad/sun_run`);
the rest are machine interfaces, installer steps, GUIs or silent hooks. "Effort" is for moving the human output of the tool.

| Tool | Lang | Style before | State now | Effort left |
|---|---|---|---|---|
| sunshine-update-run (reference) | bash | ui.sh | reference | none |
| sunshine-doctor | bash | own marks and colour codes, same shapes | library (`sun_sec`, `sun_item`, colours from the style file); `  ✘`/`  !` lines kept for health-scan | none |
| sunshine-repo | bash | plain `echo` | library, loaded on the first message only (quiet hook calls and `url` stay free) | none |
| sunshine-fix | bash | ui.sh + own `warn`/`fx` marks | `sun_item`, `sun_bullet` | none |
| sunshine-boot-repair, sunshine-cleanup, sunshine-info | bash | ui.sh + own colour codes (info: always raw codes, even into a pipe) | colours from the library only | none |
| sunshine-services, sunshine-repos | python | plain `print` | `sunshine_ui` (`list` machine output untouched) | none |
| sunshine-health (pkgs) | python | own COLOURS table | clean-room rewrite; the report is drawn through `sunshine_ui` (built-in plain renderer when the library is absent) | none |
| backup, kernel, drivers, rescue, sanity, migrate, secureboot, support, toolsync, desktops, gaming, performance, pacnew, restore-visuals, fix-pacman, readonly, factory-reset, downgrade, clock, interventions, reboot-recommended, update-space, apps, identity, install, post-install, repair-mode | bash | ui.sh (`sec/ok/bad/sun_run`) | already the update look; now driven by the style file | none |
| sunshine-diagnose | bash | writes a log file | plain on purpose (a log) | none |
| sunshine-conflicts, health-scan, state-hook, hold-explicit, keyring-ensure, trust-repair, keyring | bash | machine output or exit codes | plain on purpose | none |
| sunshine-bootguard (`boot guard: …`), sddm-theme, sessions, access, swap, rescue-boot, temple*, midra*, eirwen*, flavor-install | bash | plain `echo` | not migrated | low to medium each (replace `echo` by `sun_item`; tests assert some strings) |
| sunshine-visuals, visuals-gui, welcome, pet, pods, update-gui, autorotate, toolbox | python/Qt | GUIs or own presentation | not terminal tools | out of scope |
| sunshine-hack, dev, polaris, crypto, flavor (edition packages) | python | own printing | not migrated | medium (own repos) |

### Doctor, before and after

The real `sunshine-doctor` (check only, a fake root in a user namespace, 100 columns, the tail of the run). The doctor already used the same marks; what changed is that the colours and marks now come from the style file and no escape code goes into a pipe.

![before](img/tools-style/doctor-before.png)
![after](img/tools-style/doctor-after.png)
