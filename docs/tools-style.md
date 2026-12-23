# The look of the Sunshine tools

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

Captured with `tools/ansi-shot.py` (a pty, a terminal emulator, headless Chrome), 72 columns.

- **Section heading** (`sec`, `say`): a blank line, then `☀` and the title in bold warm yellow (256-colour 220).
  With `cozy=off` the mark is `🌙`.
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
| `TERM=linux` (console) | colour yes, graph and logo animation no (the console font lacks the characters) |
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
