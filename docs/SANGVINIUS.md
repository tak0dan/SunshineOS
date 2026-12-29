# Sangvinius (design draft, alpha)

Status: **draft, first slice.** Sangvinius is a child Sun of Ferruginea (Rust first): it inherits everything from it and then replaces what Blood can do
with Blood versions. Flavor, repo wiring and Starmap entry wait for Ferruginea's repo-order and `parent` mechanism; nothing here is wired yet.
Blood is pre-alpha (0.0.26, no compatibility before 1.0), so the Sun is `alpha`: no stable flag without the evidence `docs/STABLE-CRITERIA.md` asks for.

## Identity

Red, velvet red and black. Seed `#8f1530` (OKLCH L 0.42, C 0.155, hue 16°): a deep crimson. The palette is not hand-made: `tokens.palette_for_mode(seed)`
of design-math gives the surfaces (chroma capped at 0.15 of the seed's, so the black surfaces carry only a low-chroma red shadow) and fits every text role to its contrast target.
The hue sits 9° from the fixed `danger` semantic hue (25°) (blood red is red); status colours stay the shared ones, so a red Sun does not turn
every error into decoration. `tools/design-tokens.py --check` with the seed added: **13 Suns x 2 modes, 0 contrast failures** (checked on a copy; the real run
happens when the flavor file lands).

| role | light | dark |
|---|---|---|
| surface / raised / overlay / inset | `#fff6f6` `#f8e6e7` `#ebd9d9` `#decccc` | `#170c0c` `#211515` `#2b1e1e` `#352728` |
| text (7:1) / muted (4.5:1) / ui (3:1) | `#523637` `#705253` `#795a5b` | `#d1aeaf` `#ab898a` `#8b6b6c` |
| accent fill / accent as shape / on accent | `#8f1530` `#8f1530` `#ffffff` | `#8f1530` `#ab3446` `#ffffff` |

Mark: `tools/make-sangvinius-logo.py` draws a blood drop with a velvet fold in SVG; every length is a power of the golden ratio, colours come from the palette above
(sources in `pkgs/sunshine-art-sangvinius/svg`, Image License in `IMAGES-LICENSE`). Wallpapers, SDDM and GRUB variants come from the existing generators once the flavor exists.

## Tools: which ones are Blood

Source of truth for "Blood status": `docs/BLOOD-TOOLS.md` (method, toolchain pin, differential tests). 64 tools live in `overlay/system/usr/local/bin`; 4 are ported.

| Tool | Kind | Risk | Blood status |
|---|---|---|---|
| sunshine-clock (check) | reporter | none | **exists** (`sunshine-clock-blood`) |
| sunshine-conflicts | reporter | none | **exists** |
| sunshine-update-space | reporter | none | **exists** |
| sunshine-prompt | user config copy | low | **exists** (new, `sunshine-prompt-blood`, differential tests) |
| sunshine-info | reporter + ui.sh look + inxi | low | portable now (needs ui.sh row formatting parity) |
| sunshine-care-show, sunshine-update-check, sunshine-news | reporter with JSON / network | low | blocked: no HTTP/JSON in std |
| sunshine-access, -theme-wallpapers, -session-notice | user settings (gsettings, notify) | low | portable later (process spawn only) |
| sunshine-hwdetect, -mirrors, -health | Python, own release | n/a | blocked: not ours to rewrite; Rust (Ferruginea) owns them |
| doctor, bootguard, selfheal, kernel, rescue, secureboot, migrate, update-run, pacman-guard, state-hook, reboot-recommended, trust-repair, fix-*, pacnew, readonly, hold-explicit, services, factory-reset | root writers, boot path, pacman hooks | high | **never**: stay shell (or Rust where Ferruginea has them); hooks and root paths always use the originals |
| visuals(-gui), update-gui/tray, health-gui | Qt / session | n/a | out of scope |

Counts today: 4 ported of 64 (6 %); about 14 more are read-only or user-level and portable once Blood has what they need. The table is completed per Ferruginea Rust tool when its PR is on main.

## How Sangvinius would use them (not implemented yet)

Override order, per user session only: Blood version, then Rust (Ferruginea), then the shell original. A Sun-owned directory ahead in the user's PATH holds small
wrappers: run `<tool>-blood`; when it is missing or exits with a failure that the original does not produce (exit 126/127, signal), run the next one. Root, boot and hook
paths never see that directory. One command (`sunshine-alternatives off`) removes it. Wrappers are added only for tools whose differential tests are green.

## Packages and repo

Blood tool packages go to the `sunshine-sangvine` repository (pacman section `[sunshine-sangvine]`); order for Sangvinius: sangvine, ferum, sunshine; every other Arch Sun keeps
sunshine first and both extra repos opt-in. Needs Ferruginea's repo-order mechanism (the "keep [sunshine] last" hook must learn it).

## Open

- Flavor JSON, edition and art packages, i18n texts (en/uk/es/fr), Starmap position, install-matrix entries, README tables: after Ferruginea's PR.
- Art repo `tak0dan/sunshine-art-sangvinius` and the `blood-lang` package: not created (no publishing in this round).
- Blood lacks (found while porting): no `println` (only `write_out` that can fail), no exec, no timezone-aware time, no `-f` style stat that follows links without OsPath.
