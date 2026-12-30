# Sangvinius (alpha)

Sangvinius is a child Sun of Ferruginea (flavor `parent`): it inherits everything Ferruginea has (the Sol system, the Rust tools, the `sunshine-ferum` source) and then
runs the Blood version of a tool first wherever one exists. Blood is pre-alpha (0.0.26, no compatibility before 1.0), so the Sun is `alpha` and online-only: no stable flag without the
evidence `docs/STABLE-CRITERIA.md` asks for, no offline install until its packages are on the ISO. Starmap order 14, position (0.65, 0.44): the free spot nearest Ferruginea, 0.16 from the closest Sun.

## Identity

Red, velvet red and black. Seed `#8f1530` (OKLCH L 0.42, C 0.155, hue 16°): a deep crimson. Nothing is hand-made: `tokens.palette_for_mode(seed)` of design-math gives the surfaces
(chroma capped at 0.15 of the seed's, so the black surfaces carry only a low-chroma red shadow) and fits every text role to its contrast target. The hue sits 9° from the fixed `danger`
semantic hue (25°); status colours stay the shared ones. `tools/design-tokens.py --check`: **14 Suns x 2 modes (Ferruginea and Sangvinius included), 644 role values, 0 contrast failures.**

| role | light | dark |
|---|---|---|
| surface / raised / overlay / inset | `#fff6f6` `#f8e6e7` `#ebd9d9` `#decccc` | `#170c0c` `#211515` `#2b1e1e` `#352728` |
| text (7:1) / muted (4.5:1) / ui (3:1) | `#523637` `#705253` `#795a5b` | `#d1aeaf` `#ab898a` `#8b6b6c` |
| accent fill / accent as shape / on accent | `#8f1530` `#8f1530` `#ffffff` | `#8f1530` `#ab3446` `#ffffff` |

Art (`tools/make-sangvinius-art.py`, repo `tak0dan/sunshine-art-sangvinius`, Image License): it reuses the Ferruginea machinery and overrides only what the child owns. Hue anchors are measured:
crimson = CSS crimson (20.09°), velvet = the seed (15.85°), blood = half way, bright = sRGB red (29.23°); the black is the velvet hue at the surface-chroma rule (0.0232). Ramps are design-math ramps; the
Ferruginea tone tables are rust-light, so every scene is darkened with one exponent, RHO² = 2 (RHO = sqrt 2, the project's ratio). Scenes: velvet drapery (sine ridges of period W/RHO^k), the Gate, orbits, emblem, blood moon.
Mark (`tools/make-sangvinius-logo.py`): a blood drop with a velvet fold; every length is a power of the golden ratio; the mono mark is one flat shape with the fold knocked out.
SDDM, GRUB and fastfetch pick the Sun's art through `sunshineos_suns_logos.json` and the generic edition-art machinery; they were **not** rendered in a VM here.

## Tools: which ones are Blood

The one tool table is `docs/PORTS.md` (generated from `pkgs/sunshine-ferum-tools/tools.json`, 136 tools). Blood **exists for 5 of 136 (4 %)**, which are all 5 tools that have a Rust port (5 of 5 Rust twins covered; `sunshine-gpu-order-blood` is a preview port, not yet in the shim's `tools.list`, like its Rust twin):

| Tool | Kind | Risk | Blood | Differential test (shell oracle, same fixtures as the Rust port) |
|---|---|---|---|---|
| sunshine-clock | reporter | `check` read-only, `ensure` changes NTP | exists; `ensure` exits 127 so the chain falls to Rust, which has it | `test_blood_tools.py` Clock, `ensure` row |
| sunshine-conflicts | reporter | none | exists | Conflicts |
| sunshine-update-space | reporter | none | exists | UpdateSpace |
| sunshine-prompt | user config copy | low | exists (new) | Prompt: stdout, stderr, resulting files; a failed copy compares the exit code only |
| sunshine-gpu-order | sysfs reader | none | exists (preview) | GpuOrder: fake sysfs trees (vendors, card numbers, connectors, empty override, missing tree); the same scenarios run against the Rust port |

All four tests go through `test/portdiff.py` (`blood_diff.twin` delegates to it), so shell == Blood here and shell == Rust in `test_rust_tools.py` give Rust == Blood by transitivity. **Not ported, and why:**
- Boot path, root writers and pacman hooks (doctor, bootguard, selfheal, kernel, rescue, secureboot, migrate, update-run, pacman-guard, state-hook, reboot-recommended, trust-repair, fix-*, pacnew, readonly, hold-explicit, services, factory-reset): **never** in Blood for now; they stay shell, and no port is ever on their path (the shim is for non-root login sessions only).
- Reporters with ui.sh formatting plus several spawns (sunshine-info, -sanity, -diagnose): portable once the shared ui.sh row/banner formatting exists in `common.blood`; not started (the research ranking puts sanity and diagnose first).
- HTTP or JSON (update-check, news, care-show data): earlier text here said Blood has neither; that was wrong. `std.json` exists and 0.0.28 lists an official `http` package (client, needs the Net capability; its TLS is marked unaudited). Not tried yet, so these stay `portable`, not ported.
- Python tools with their own release (hwdetect, mirrors, health) and Qt tools: not ours to rewrite.

What Blood could not do while porting: no `println` (only a fallible `write_out`), no `exec` (the shim runs the port as a child, one extra bash start), no local-time formatting (`Clock.zone_offset` gives the offset, but there is no strftime-style formatting, so `date` is still spawned), no `-f`-style stat that follows
symlinks without an `OsPath` (a regular file is tested by reading it).

## How it works at run time

Chain: Blood, then Rust, then the shell original. `sunshine-edition-sangvinius` ships the drop-in `/etc/sunshine/ports.chain.d/50-blood.chain` (`blood rust`), which the shim of `sunshine-rust-switch` reads after
`/etc/sunshine/ports.chain` (the last drop-in wins; the base file keeps belonging to `sunshine-rust-switch`, so no file conflict). The Blood tool packages install the binary under `/usr/lib/sunshine/blood/<tool>`
(and `/usr/bin/<tool>-blood`) and a symlink to the shim in `/usr/lib/sunshine/ferruginea/bin/`. A port that is missing or exits 126/127 hands over to the next one; the ports never use those codes for their own
results. Root, boot, `sudo` (resets PATH), pacman hooks and services keep calling the originals. Revert: `sunshine-rust-switch off` (this user, immediately), `--system` (everyone), or remove the edition package (back to the Ferruginea chain).

## Repositories and packages

Blood packages belong to `[sunshine-sangvine]`; Sangvinius order: sangvine, ferum, sunshine; it switches on `sangvine` itself (flavor `repos`) and `ferum` through its parent; every other Sun keeps `[sunshine]` first and both extra
repositories off (tested: only these two flavors carry `repos`, `repo_order` or `parent`; `test_repo_family.py`, `test_sangvinius.py`). `sunshine-blood-lang` (the compiler, MIT, release 0.0.26 pinned by sha256, `clang>=16`) is the opt-in
addon `blood-lang`; the tool packages do not depend on it (they build with the same pinned toolchain, `docs/BLOOD-TOOLS.md`). The packaged compiler was built and a hello program compiled and run from the installed layout.

## Not done

- No install was run (no VM this round); no real hardware. The `sunshine-sangvine` repository and its packages are not published.
- The flavor's `overrides` field is not used: it swaps a package of an inherited *feature*, and Ferruginea's tools are not yet features with package lists; the override is recorded per tool in `tools.json` (`blood_override`) and made effective by the chain.
- Only the four ports; further Blood ports wait on ui.sh formatting in `common.blood` and on Rust twins to compare against.
- SDDM/GRUB/fastfetch rendering of the new art was not checked in a VM.
