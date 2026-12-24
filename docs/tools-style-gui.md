# The Qt windows of the care tools (VIS-GUI)

One library, `overlay/system/usr/local/lib/sunshine/sunshine_qt.py`, gives every care window the same look (spec: docs/tools-style.md sec 9).
Numbers come from `tools-style-tokens.json` only (installed beside the library; `SUNSHINE_TOKENS` overrides). The model, `care_model.py`,
takes either the NDJSON events of docs/FRAMEWORK-SPEC.md sec 7 (`CareModel.apply_event`) or today's formats (`update_progress.Run`, `from_health`).

| Window | File | Notes |
|---|---|---|
| Update | `sunshine-update-gui` | hero, step list with times, drawer (why / evidence / what I tried / output), restart and restore-point cards |
| Health, First aid | `sunshine-health-gui [--first-aid]` | reads `sunshine-health --json`; "Fix what is safe" runs `pkexec sunshine-health --fix` then checks again |
| Tray | `sunshine-update-tray` | the sun in the state colour, tooltip, menu; reads update-state.json when it changes; never notifies |
| Welcome | `sunshine-welcome` | tiles (`sq.Tile`): bold title, muted sentence, wrap, focus ring; works without the library (native widgets) |
| Notifier | `sunshine-update-notifier` | desktop-entry and synchronous-id hints, one action (Update) |

Behaviour: dark or light from `SUNSHINE_THEME`, then the desktop colour scheme, else dark; sun from `SUNSHINE_SUN` (default sol).
Reduced motion (`SUNSHINE_REDUCE_MOTION=1`, `motion=reduced` or `animation=off` in tools.conf): the hero is still, the drawer opens at once, progress without a
fraction stays empty. Otherwise the only timer is the hero's 25 fps while it is visible and the state moves (working, idle pulse, the success burst).
Keyboard: Tab / Up / Down between rows, Enter or Space opens the drawer for the row, Esc closes it, Alt+D toggles details, focus ring 2 px accent.
HiDPI: fractional scale factors pass through unrounded; the sun is drawn as vectors.

Captures: `python3 tools/gui-shot.py docs/img/tools-style dark|light [scale]` (offscreen Qt, no display touched) writes `gui-<screen>-<mode>[@2x].png`.
Hooks for VIS-QA: `qa_states()` in the update and health scripts.
Tests: `test/test_care_gui.py` (contrast of every pair for 11 suns x 2 modes, token-only stylesheet, motion switch, keyboard, windows, tray, capture tool).
