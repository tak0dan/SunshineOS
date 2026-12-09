# Editions and moons

An **edition** (a "sun", named after a star) is a complete Sunshine OS image with its own purpose. A **moon** is an optional set of
choices that orbits an edition: tick any combination in the installer, next to the sun's description. All editions share one foundation
(MANIFESTO XII): same tools, package-ownership rules, desktop profiles and release standards.

Packaging rule (see the upstream-first policy): a sun or moon never copies a package list. `sunshine-edition-<sun>` and
`sunshine-moon-<moon>` contain only Sunshine-specific settings and tools and depend on upstream packages and meta-packages.

## Suns

| Sun | Purpose | State |
|---|---|---|
| **Sol** | The main edition | released |
| **Sirius** | Sol plus the declarative setup (Nix, `sunshine-declare`) | built with `SUNSHINE_EDITION=Sirius` |
| **Betelgeuse** | SteamOS-style base in the Sunshine look (read-only `/usr`, snapshot rollback, factory reset, Steam Console session), tailored with moons | proposed |
| **Capella** | A strong developer setup for users: editors with plugins, automation, app clusters, build optimisation | proposed |
| **Polaris** | AthenaOS-style XFCE with the ASCII wallpapers and preloaded tools; default-deny firewall, Tor-routed traffic with bridges, kill switch | proposed |
| **Canopus** | The image for SunshineOS developers: Docker test rigs, ISO building scripts, the tool suite, a strong development setup | proposed |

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
- Nothing here is new infrastructure: it is `sunshine-edition-canopus`, a meta-package, plus the existing scripts.
