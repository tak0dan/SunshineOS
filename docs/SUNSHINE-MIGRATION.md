# sunshine-migration (moving between suns)

The tool ships inside `sunshine-base` (source: `pkgs/sunshine-base/migration/`, staged by `tools/stage-base.sh` into `/usr/bin/sunshine-migration`,
`/usr/lib/sunshine-migration/`, `/usr/share/sunshine/migration/`); it was the separate package `sunshine-migration` until base 0.9-108, which now
`provides`/`conflicts`/`replaces` it like it did `sunshine-modules-cleanup`, so installed systems upgrade cleanly. The standalone repository
`tak0dan/sunshine-migration` keeps working as the development mirror of the same code (its README points here); the package is no longer built from it. Do not confuse it with `sunshine-migrate`, which runs the small post-update migrations
of `/usr/share/sunshine/migrations`.

What the SunshineOS tree provides for it:

* `pkgs/sunshine-starmap/flavors/*.json`: `base` (arch, nixos, gentoo, templeos: only arch suns can be migrated to) and `addons`, the named parts of each
  sun. An add-on only names members of the sun's own lists; the add-on marked `"rest"` takes what no other names, so a sun is the union of its add-ons
  (`test/test_flavor_addons.py`). Keys: `id name description packages sunshine apps files rest requires conflicts services commands config warn_leave network`.
* `sunshine-flavor overlay ID --root DIR --only a,b`: copies chosen files of a flavor's `root/` folder with the same safe-link rules as `apply`.
* `sunshine-identity`: reads `/etc/sunshine/look` (name, boot colour) for the shown name and `ANSI_COLOR`; `VARIANT_ID` stays the real sun.
  Format for every sun, built-in or custom: `PRETTY_NAME="Sunshine OS x86_64 (<Sun>)"`.
* `sunshine-visuals`: the accent colour comes from `/etc/sunshine/look` when a custom look is active.
* `sunshine-fastfetch`: logos in `/etc/sunshine/fastfetch/logos` (override: `SUNSHINE_FASTFETCH_LOCAL_DIR`) are found before the shipped ones.

## Custom suns, visuals, registration (base 0.9-108)

* `sunshine-migration compose` (same as `build`) takes add-ons from any Arch sun (`--features a,b --moons all|ids`), any number, every conflict is
  explained and refused until the user removes one side; two display managers (units with `Alias=display-manager.service`, found on the system) need
  `--dm UNIT` to name the winner. The login screen change applies at the next boot, the running session is never restarted.
* `visuals SUN|custom` = `look`; `visuals preview SUN|custom ...` shows colours, wallpapers and logo without changing anything.
  Custom identity: `--name` (letters/digits/space . _ -, at most 24, not a built-in sun, not SunshineOS), `--primary/--accent` (colours derived with the
  design-math formulas: boot colour contrast >= 4.5 on black, accent fill with legible text, `light_text` >= 4.5 on white), `--logo FILE` (PNG, SVG
  through `rsvg-convert`, or text art; at most 2 MiB; an SVG with scripts or external references is refused) written at the sizes the system uses
  (`/etc/sunshine/custom-sun/logo-{grub,sddm,icon,fastfetch}.png`), or `--repaint SUN`, or the generated base logo when none is given.
* The recipe is `/etc/sunshine/custom-sun.json` (`format sunshine-custom-sun-1`: add-ons with the sun each came from, moons, look);
  `export [FILE]` / `import FILE` move it between machines. The marker `/var/lib/sunshine/flavor` says `custom`.
* After a migration that passed verification, the last-but-one step `register` writes `/etc/sunshine/flavors.d/custom.json` (`custom: true`,
  stability `preview`, `inherited_from`: each add-on once with its source sun); `sunshine-flavor` reads that folder after the shipped flavors (a shipped
  flavor id can never be overridden). A failed or undone run leaves no file.
* Each run writes `/var/log/sunshine/migration.log` and events to the care journal (`/var/lib/sunshine/care/journal/migration.jsonl`); backups of changed
  files go to `/var/lib/sunshine/migration-backup/<run id>/`; restore points are made before and after (`sunshine-snapshot`); a boot step runs
  `sunshine-boot-rebuild` and `sunshine-kernel verify` when the look or the kernel/boot packages change. Refusals include held packages (`IgnorePkg`/`HoldPkg`)
  and a system that is not fully up to date (partial upgrade).
* Texts go through the word lists of `sunshine-base` (`tr()`, en/uk/es/fr/de).

## The compose screen (base 0.9-109)

`sunshine-migration compose` without `--features` opens the compose screen: the window in a graphical session (`--gui`, the app "Compose a Sun", a tile in Welcome),
the terminal screen otherwise (`--tui`, SSH/tty; `dialog` when installed, plain questions when not; every box is drawn with `--clear` except an infobox, like the text installer).
Five steps, the same in both:

1. **Sources**: add-ons and moons of any Sun, each listed once (stable id) with the Sun it comes from, search, inline conflicts with "keep this one", a winner for two display managers, "Inherited from Polaris (...), Sirius (...)".
2. **Identity**: name (checked live), main/second colour (derived and contrast-checked for dark and light, what moved is said), logo: file, drop, generated mark, repaint of a Sun's logo, shown at the boot-menu, login and icon sizes.
3. **Visuals**: the art (login screen, boot menu, wallpapers) of any Sun, independent of the add-ons (`--art SUN`); the preview changes nothing.
4. **Review**: the exact `compose --plan --json` (packages, services, configuration, files, visuals, size, restore point), what would stop it now, and the effective change of the Sun family: the parent chain, overrides/removals with their provenance, the family repositories switched on/off with their order, and installed packages of a repository that would no longer be enabled (the window asks for the acknowledgement that becomes `--keep-repo-packages`). All of it comes from `plan`/`check` (`chain`, `inherited`, `overrides`, `repos`, `packages_repo_lost`, built by `engine.provenance()` and `model.chain()`); the screens compute none of it.
5. **Apply**: progress from `--events` JSON lines, cancel (a `cancel` line on stdin: stops before the next step and rolls back), undo, verification and registration result.

The screens never decide or touch the system: they call the CLI (`compose --check|--plan --json`, `look palette|check-name|logo-preview --json`, `features --json`, `list --json`) and apply through
`pkexec sunshine-migration compose ... --yes --events`. Sources: `lib/sunshine_migration/compose_model.py` (shared state and commands), `compose_tui.py`, `bin/sunshine-compose-gui`.
Exactly the add-ons of one Sun make that Sun, not a custom one; the Review step says so.
Tests: `test/test_compose_gui.py` (offscreen Qt, `SUNSHINE_COMPOSE_SHOTS=DIR` writes the screenshots), `pkgs/sunshine-base/migration/tests/test_compose.py`.
