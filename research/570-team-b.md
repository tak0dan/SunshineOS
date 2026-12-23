# 570 - Team B (tools/UX): update window, news, accessibility, translations (2026-12-23)

Branch `team-b/tools` (worktree senior/team-b), commit 040ca668 on top of main d1902911. Full suite: 1035 passed, 1 failed (test_visuals manifest/logos: fails on main too, not touched). Push to main was NOT possible from this sandbox (no GitHub credentials): the planner must push or pull the branch.

## Done
- #6 Guided update: `sunshine-update-run` with SUNSHINE_GUIDED=1 never asks; SUNSHINE_PROGRESS_FILE gets STEP/ISSUE/RESULT lines (symlinks refused). Arch-news stop = exit 3, live session = stop with a message. New `sunshine-update-gui` (PyQt6): progress bar from pacman (n/m), step label, details log, restart button, support report, "update in a terminal", What's new; result as desktop notification. Existing `sunshine-update-notifier` now offers Update (window) / What's new / Later and also announces a new release. Welcome "Update everything" opens the window.
- #7 What's new: `sunshine_news.py` + `sunshine-news` (site news.json -> remembered copy -> shipped /usr/share/sunshine/news.json; Arch feed with manual-intervention flag; unseen count). Welcome button with count, `sunshine-welcome --news`. SITE TODO: publish `news.json` at https://tak0dan.github.io/sunshineos-site/news.json (schema in sunshine_news.py docstring; copy of the shipped file is a start).
- #9 Accessibility: orca, espeak-ng, espeakup, brltty, speech-dispatcher added to the ISO; the speech entry already existed in syslinux, systemd-boot and GRUB (accessibility=on); new Orca autostart in the live desktop for that entry; `sunshine-access` (screen reader autostart, high contrast, large text for GNOME-family via gsettings and KDE) + Welcome Accessibility dialog.
- #15 es/de/fr word lists (machine translated by subagents, first line `# machine-translated, unreviewed`), generalised i18n.py/ui.sh (any `<lang>.tsv` is a language, `language=` in tools.conf, `set_language`), language button in Welcome marking unreviewed lists with `*` and a note. Codex was tried for translation and failed (no network inside its sandbox), so subagents did it.
- Tests: test_i18n, test_news, test_update_guided, test_update_gui, test_access, extra Welcome tests.

## Versions to publish
- sunshine-base 0.9-90 (pkgrel bumped; contains the new tools, libs, news.json, i18n lists, units). Tools channel (publish-tools) picks up overlay files too.
- ISO: packages.x86_64 changed (accessibility packages, +~30-60 MB) and an xdg autostart in the live profile.

## Not done / open
- research/540-tools-gap.md did not exist when I worked, so the diagnosis/repair, mirror ranking, log sending, kernel manager items were not started.
- Not tested on a real desktop or in a VM: window shown only offscreen; notification buttons need libnotify >= 0.8; screen reader path verified only by unit tests.
- Translations are unreviewed machine output; the `Update` etc. short keys are generic.
