English · [Українська](uk/EDITIONS.md) · [Español](es/EDITIONS.md) · [Français](fr/EDITIONS.md)

# Editions and moons

An **edition** (a "sun", named after a star) is a complete Sunshine OS image with its own purpose. A **moon** is an optional set of
choices that orbits an edition: tick any combination in the installer, next to the sun's description. Arch-based editions share the
Sunshine foundation (MANIFESTO XII): common tools, package-ownership rules and release standards. Eirwen uses its own NixOS base and
installer path while sharing the star map and art.

Packaging rule (see the upstream-first policy): a sun or moon never copies a package list. Arch-based `sunshine-edition-<sun>` and
`sunshine-moon-<moon>` packages contain only Sunshine-specific settings and tools and depend on upstream packages and meta-packages.
Eirwen's NixOS configuration is maintained in `nixos/eirwen/` and installed by its Calamares path.

## Suns

| Sun | Purpose | State |
|---|---|---|
| **Sol** | The main edition | released |
| **Sirius** | Sol plus the declarative setup (Nix, `sunshine-declare`) | alpha; selected from the Starmap of the shared ISO (`SUNSHINE_EDITION=Sirius` is for isolated tests); one install and update passed in a VM (s2-08c, UEFI btrfs, online); the earlier suntest-03 runs failed or errored (6 on file) |
| **Betelgeuse** | SteamOS-style base in the Sunshine look (read-only `/usr`, snapshot rollback, factory reset, Steam Console session), tailored with moons | installed with all seven moons in BIOS mode in a VM and booted |
| **Capella** | A strong developer setup for users: editors with plugins, automation, app clusters, build optimisation | built: `sunshine-edition-capella` (`sunshine-dev`), 22 tests |
| **Polaris** | AthenaOS-style XFCE with the ASCII wallpapers and preloaded tools; default-deny firewall, Tor-routed traffic with bridges, kill switch | built: `sunshine-edition-polaris`; firewall, Tor routing, kill switch, lab mode and rollback tested against a real Tor in a container; bridges with real transports and the XFCE defaults not yet tested |
| **Canopus** | The image for SunshineOS developers: Docker test rigs, ISO building scripts, the tool suite, a strong development setup | available in the installer menu |
| **Eirwen · WISE J085510.83** | A rewritten NixOS base with a declarative, graphical configuration workflow; blue-cyan art and five wallpapers | installer now clears the temporary Arch target and keeps Eirwen app selection on the NixOS backend; full Calamares and ISO VM tests pending |
| **Eliz(Y3l4Z-4V3T4)** | The easiest, most welcoming everyday Plasma Sun, with guided repair, update recovery and pink-gold sunflower art | beta; the text installer and a boot of the installed system passed in a VM (2026-12-24 test build); the Calamares click-through is not tested |

Notes: Polaris must say "privacy-hardened", not "anonymous", and needs a lab mode that opens the firewall to the local network on purpose
(pentest tools cannot scan through Tor). Touch and auto-rotation are part of every edition (the base system), not an edition.

## Moons of Betelgeuse

Luna (work and office), Io (gaming), Titan (development), Europa (content creation), Ganymede (study and education),
Triton (media centre), **Antares (homelab and cloud: Cockpit, Podman or k3s, btrfs or ZFS, Nextcloud, Jellyfin, WireGuard)**.
Vega, Deneb and Arcturus from the first proposal are moons too: the names above replace them where they overlap.

## Canopus (developers of SunshineOS)

- Everything needed to build and test the system from a fresh install: `docker` with the `sunshineos-builder` image, `archiso`, the
  `tools/` scripts, the `test/` suites (unit, `live-checks.sh`, VM install tests with QEMU/OVMF), `devtools`, `pacman-contrib`.
- The repository checkout tooling: `git`, `gh`, `pre-commit`, a pacman cache shared with the builder, `ccache`.
- Development setup shared with Capella (editors, `direnv`, `mise`, `just`, container clusters), plus a `sunshine-dev` command that
  clones the repositories, runs `tools/sync-overlay.sh`, and starts a FAST build or a test VM.
- Nothing here is new infrastructure: it is `sunshine-edition-canopus` plus the existing scripts.

## How it works

- The star map page (`pkgs/calamares/sunshinestars`, compiled into the Sunshine build of Calamares) reads the flavors from `/usr/share/sunshine/flavors/*.json` and writes the choice to `/run/sunshine-flavor`: line 1 the sun, line 2 the ticked moons. Translated texts (tagline, description, features, names and descriptions of moons and options) are read from `/usr/share/sunshine/flavors/i18n/<lang>.json` for the installer language; a missing language, Sun or key uses the English text of the flavor JSON.
- The native Apps page follows the Starmap, immediately after Users. Sun and Moon bundles are selected by default; optional apps can be deselected, while required dependencies stay locked. The catalogue resolves package names for Arch, NixOS, or Gentoo so an app is never sent to the wrong package manager. App texts in each language are in `catalogue/i18n/<lang>.toml`, and `tools/catalogue.py app-data` includes them in the page data. Eirwen's selected Nix package attributes are validated before partitioning and written into its plain `configuration.nix`; Midra's app page is unreachable while Midra remains disabled.
- `sunshine-flavor-install` passes the choice to `sunshine-flavor apply SUN --root TARGET --moons a,b` (package `sunshine-starmap`, `pkgs/sunshine-starmap/`). One pacman call installs a Sun's and its Moons' upstream packages together with their `sunshine-edition-*`/`sunshine-moon-*` packages; offline, the names wait in `/var/lib/sunshine/wanted-packages` for the first update. Arch catalogue apps with AUR or setup parts are queued for `sunshine-apps`.
- For Eirwen, the installer checks network access before partitioning, clears Calamares' temporary Arch target while preserving mounted live interfaces, writes target-specific NixOS hardware and user modules, and runs `nixos-install` from the pinned traditional channel. The Starmap package resolver does not send its apps or packages to pacman. NixOS is the installed primary system. Its GUI editor opens `/etc/nixos/configuration.nix`, and users apply it with `nixos-rebuild switch`. Flakes are not used. Calamares/ISO VM validation remains pending.
- Flavor JSON: `id`, `name`, `tagline`, `description`, `available`, `order`, `color`, `x`, `y`, `magnitude`, `features`, optional `package_backend` (`arch` by default, `nixos` for native NixOS Suns), `packages` (backend package names), `sunshine` (Sunshine meta packages), `apps` (catalogue IDs), and `moons` (each with `id`, `name`, `description`, `packages`, `apps`, `sunshine`). NixOS selections are resolved through the native Nix app manifest and never enter the Arch transaction.
- Packaging rule: a `sunshine-*` package ships only Sunshine-specific files and depends only on other `sunshine-*` packages; upstream applications are listed in the JSON.


## Child Suns: `parent`, `overrides`, `repos`, `repo_order`

**Every Arch Sun is a child of Sol** (`parent: "sol"`; Sangvinius: Ferruginea): a Sun file holds only what differs. `sunshine-flavor` merges the lists of the chain (`packages`, `sunshine`, `apps`; parent first; `remove` takes names out; identity packages `sunshine-art-*`/`sunshine-edition-*` stay the Sun's own) and takes `desktop_selection` / `package_backend` from the parent when the child names none. `remove` {packages|sunshine: [...]} is honoured by both: `sunshine-flavor` drops the name from the effective lists, sunshine-migration makes a `remove-<pkg>` feature (requires the inherited feature, `replaces` the package, provenance `removes <parent>:<pkg>`), so a move to the child removes the package and a move back installs it again; `overrides` stays for swapping a package for another. Stability is derived the same way: docs/STABLE-CRITERIA.md.

A Sun may be the child of another Arch Sun (Sangvinius is the child of Ferruginea: it inherits everything and replaces, tool by tool, the Rust versions by Blood ones). The flavor JSON keys (all optional; the resolver is `model.py` of `sunshine-migration`, the repository side is `repo_order.py`, both tested):

| Key | Meaning |
|---|---|
| `parent` | id of another Sun. The child's own lists (`packages`, `sunshine`, `apps`, `addons`, `moons`) are **deltas**: nothing of the parent is copied. An unknown parent or a cycle ends the chain; it is never an error. |
| `overrides` | `[{"feature": "<inherited feature id>", "replace": "<package>", "with": "<package>"}]`. Becomes the child's feature `override-<with>` (it `requires` the inherited feature, `replaces` the package, `provenance` = `overrides ferruginea:<package> with <package>`). The inherited feature is not edited, so the parent stays exactly itself. An override that names a feature outside the parent chain or a package the feature does not have is ignored. |
| `repos` | family repositories the Sun switches on (`ferum`, `sangvine`); inherited, each once. |
| `repo_order` | permutation of the family sections; the nearest one in the chain that is a permutation wins (docs/REPOSITORIES.md). |

Features keep one stable id and `source` = the Sun that defines them; each also lists in `of` every Sun whose composition contains it, so `sun_features(child)` is the parent's features plus the child's own, each once, and a set of features equals a Sun only when it is exactly that Sun's set. A migration Ferruginea <-> Sangvinius therefore only touches the overridden packages (the plan of the test: one feature added, one package installed, one removed), the visual look and the repository set. `plan` shows `overrides`, `repos` (`order`, `enabled_before`, `enabled_after`, `switch_on`, `switch_off`) and `packages_repo_lost` (installed packages from a repository that would no longer be enabled: refused until `--keep-repo-packages`). Repositories the user switched on by hand (`optional=` in `/etc/sunshine/repos.conf`) are kept. Visual inheritance (palette deltas on the parent's art) is not part of this resolver yet: a child has its own `sunshine-art-*` package.

## More Suns on the Starmap

| Sun | Purpose | State |
|---|---|---|
| **Priorus** | Arch underneath, Portage on top: the system base stays with pacman, other software comes from Gentoo's Portage through a pacman-style command interpreter that explains every difference; needs an internet connection | stable; a Calamares install on the Arch base passed in a VM (UEFI, ext4); btrfs and encryption not run |
| **Midra** | Gentoo from the official stage 3 (signature-verified) with KDE Plasma from Gentoo's binary host, SDDM and NetworkManager; neon yellow-orange artwork; online-only (about 3 GB of downloads, 30 to 60 minutes) | beta, selectable; the installed system boots to the Plasma login in a VM; installing from the ISO through Calamares and GRUB is still being verified (the text installer now also installs Midra, unencrypted; ready-matrix cases ready-11/12 are queued and have not run) |
| **Ferruginea** | Sol with the Sunshine command-line tools in Rust: the package order `sunshine-ferum`, `sunshine-sangvine`, `sunshine` (flavor field `repo_order`) lets a Rust build win over its Sol twin; red, rusted orange, orange, gray and rust procedural artwork (`tools/make-ferruginea-art.py`); parent of the planned Sangvinius (Blood tools); needs an internet connection | alpha; the `sunshine-ferum` repository and the Rust tools do not exist yet, so it installs as Sol with its own artwork; flavor, art and tests only, no install run |
| **Sangvinius** | child Sun of Ferruginea (flavor `parent`): everything Ferruginea has, inherited once, and the Sunshine tools in Blood in front of the Rust ones (`sunshine-<tool>-blood`; clock, conflicts, update-space, prompt); package order `sunshine-sangvine`, `sunshine-ferum`, `sunshine` (`repo_order`), tool order Blood, Rust, original through the drop-in `/etc/sunshine/ports.chain.d/50-blood.chain`; red, velvet red and black procedural artwork (`tools/make-sangvinius-art.py`, mark `tools/make-sangvinius-logo.py`); opt-in addon `blood-lang` (the compiler); needs an internet connection | alpha; Blood is pre-alpha (0.0.26) and the `sunshine-sangvine` repository does not exist yet, so it installs as Ferruginea with its own artwork; flavor, art, tests and the Blood ports' differential tests only, no install run |
| **Temple** | TempleOS V5.03 converted in place by a step-checked script that writes its own undo, with an optional HolyC tiling window manager; online-only | beta; its tiling window manager does not yet move or hide windows, it was not tried on real hardware, and the bundled TOOM stays off |
