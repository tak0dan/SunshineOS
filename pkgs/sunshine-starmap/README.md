# SunshineOS Starmap

The Calamares Starmap lets the installer choose a Sun and, for Betelgeuse, any combination of its seven moons. Each released Sun remains a selectable flavor of the shared SunshineOS ISO; Sirius, Priorus, and Eirwen are not separate release ISOs. Priorus is the online-only Arch Sun that keeps the system base under pacman and adds the separate `sunshine-portage` package workflow. Midra is shown as a future Gentoo-based Sun and stays disabled until its native installer is ready.

Sirius and Eirwen are enabled only while the live installer can reach the Nix binary cache. Their stars are gray and disabled while offline. Both offer two opt-in settings, unchecked by default: allow unfree software and the experimental Nix command-line interface (`nix-command`). Flakes stay disabled. Eirwen remains a plain `configuration.nix` NixOS install.

The JSON in `flavors/` is the Starmap's shared source of truth for descriptions, palette, position, explicit `connected_to` graph, options, moons, stability, and default desktop bundles. Installation methods are declared separately in `install-methods.json`; Starmap loads that file to determine which Suns support offline and online installation. Eirwen is connected to Sirius; other current suns connect to Sol.

After Users, the installer shows Starmap, primary desktop, additional desktop/window manager bundles, and then Apps. On Arch-based Suns, users choose one main DE/WM and can install several additional bundles. Defaults come from the Sun and selected Moons; optional choices can be removed, and required app dependencies remain selected. The Apps stage adds the selected desktop bundles to the package plan. Polaris starts with XFCE, the pentest toolkit, and BlackArch repository setup selected. Eirwen and Midra use their own native system backends instead of Arch desktop bundles; Priorus shares the Arch package and desktop flow.

Starmap's release filter is ordered Stable → Beta → Alpha → Preview; each level includes Suns at that level and every more stable level. The installation-method toggle filters for Suns that also install offline or Suns that install only online. All Sun IDs must appear in `install-methods.json`.

## Commands

```text
sunshine-flavor list
sunshine-flavor current [--root DIR]
sunshine-flavor moons [ID] [--root DIR]
sunshine-flavor estimate ID [--moons a,b,c]
sunshine-flavor apply ID [--root DIR] [--online | --offline] [--moons a,b,c] [--options allow-unfree,experimental-features] [--apps id,id]
sunshine-flavor finish [--root DIR]
```

Calamares writes `/run/sunshine-flavor` as three lines: Sun id, selected moon ids, then selected option ids. Desktop stage selections are saved as root-owned JSON and merged into the Apps package plan. The installer passes only the selected app IDs to `sunshine-flavor`; manual installs without an Apps page keep the Sun and Moon defaults.

Before a new install changes disk partitions, `estimate` resolves the selected packages and budgets both download archives and installed files with 25% headroom. It includes dependencies and packages selected by catalogue apps. Offline installs defer edition packages until the first update, so they add no package space to the preflight estimate.

## Testing

Run `tests/run.sh` for the package's unit tests. The SunshineOS repository also tests Calamares configuration, Nix option handling, all Sun and moon combinations, and the installer flow.


Eirwen fetches its pinned artwork from sunshineos-wallpapers during the online installer preflight; it does not install an Arch artwork package into the temporary target.

Priorus is a Stable Sun and can only be selected when the installer has internet access. Its Portage setup runs in a separate fail-fast Calamares step after the shared flavor setup so a failed Gentoo tree sync or ownership check cannot be reported as a successful installation.

Midra is a roadmap entry for a Gentoo Stage 3 system with a pacman-style command interpreter backed by Portage. It is intentionally marked unavailable in the map and cannot be selected by the installer. Its toxic sulfur-yellow palette, black-centered eclipse, and frenzy-flame artwork are being developed before a later release.

## Custom suns

`sunshine-flavor` also reads `/etc/sunshine/flavors.d/*.json` (override: `SUNSHINE_FLAVORS_EXTRA`) after the shipped flavors; a shipped id is never overridden.
`sunshine-migration` writes `custom.json` there after a verified migration: the same keys as a flavor plus `"custom": true`, `"inherited_from": {add-on id: sun}`
(every add-on once). Shipped flavor files must not carry `custom`.
