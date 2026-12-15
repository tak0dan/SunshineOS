# SunshineOS Starmap

The Calamares Starmap lets the installer choose a Sun and, for Betelgeuse, any combination of its seven moons. Each released Sun remains a selectable flavor of the shared SunshineOS ISO; Sirius and Eirwen are not separate release ISOs. Midra is shown as a future Sun and stays disabled until its Gentoo implementation is ready.

Sirius and Eirwen are enabled only while the live installer can reach the Nix binary cache. Their stars are gray and disabled while offline. Both offer two opt-in settings, unchecked by default: allow unfree software and the experimental Nix command-line interface (`nix-command`). Flakes stay disabled. Eirwen remains a plain `configuration.nix` NixOS install.

The JSON in `flavors/` is the Starmap's shared source of truth for descriptions, palette, position, explicit `connected_to` graph, options, moons, and package selections. Eirwen is connected to Sirius; other current suns connect to Sol. `sunshine-flavor` applies the selected sun, moons, and opt-ins to the installed system.

After Users, the installer shows the Starmap and then an Apps page. The selected Sun and Moons preselect their software bundles; users can deselect optional apps, while required dependencies remain selected. Package choices are resolved for the selected system backend. Eirwen defaults to Firefox, LibreOffice, VLC, and Gwenview, with its packages declared through Nix rather than sent to Arch's pacman job.

## Commands

```text
sunshine-flavor list
sunshine-flavor current [--root DIR]
sunshine-flavor moons [ID] [--root DIR]
sunshine-flavor estimate ID [--moons a,b,c]
sunshine-flavor apply ID [--root DIR] [--online | --offline] [--moons a,b,c] [--options allow-unfree,experimental-features]
sunshine-flavor finish [--root DIR]
```

Calamares writes `/run/sunshine-flavor` as three lines: Sun id, selected moon ids, then selected option ids. The package's installer hook applies the same selections to the target root.

Before a new install changes disk partitions, `estimate` resolves the selected packages and budgets both download archives and installed files with 25% headroom. It includes dependencies and packages selected by catalogue apps. Offline installs defer edition packages until the first update, so they add no package space to the preflight estimate.

## Testing

Run `tests/run.sh` for the package's unit tests. The SunshineOS repository also tests Calamares configuration, Nix option handling, all Sun and moon combinations, and the installer flow.


Eirwen fetches its pinned artwork from sunshineos-wallpapers during the online installer preflight; it does not install an Arch artwork package into the temporary target.

Midra is a roadmap entry for a Gentoo Stage 3 system with a pacman-style command interpreter backed by Portage. It is intentionally marked unavailable in the map and cannot be selected by the installer. Its toxic sulfur-yellow palette, black-centered eclipse, and frenzy-flame artwork are being developed before a later release.
