# SunshineOS Starmap

The Calamares Starmap lets the installer choose a Sun and, for Betelgeuse, any combination of its seven moons. Each Sun remains a selectable flavor of the shared SunshineOS ISO; Sirius and Eirwen are not separate release ISOs.

Sirius and Eirwen are enabled only while the live installer can reach the Nix binary cache. Their stars are gray and disabled while offline. Both offer two opt-in settings, unchecked by default: allow unfree software and the experimental Nix command-line interface (`nix-command`). Flakes stay disabled. Eirwen remains a plain `configuration.nix` NixOS install.

The JSON in `flavors/` is the Starmap's shared source of truth for descriptions, palette, position, explicit `connected_to` graph, options, moons, and package selections. Eirwen is connected to Sirius; other current suns connect to Sol. `sunshine-flavor` applies the selected sun, moons, and opt-ins to the installed system.

## Commands

```text
sunshine-flavor list
sunshine-flavor current [--root DIR]
sunshine-flavor moons [ID] [--root DIR]
sunshine-flavor apply ID [--root DIR] [--online | --offline] [--moons a,b,c] [--options allow-unfree,experimental-features]
sunshine-flavor finish [--root DIR]
```

Calamares writes `/run/sunshine-flavor` as three lines: Sun id, selected moon ids, then selected option ids. The package's installer hook applies the same selections to the target root.

## Testing

Run `tests/run.sh` for the package's unit tests. The SunshineOS repository also tests Calamares configuration, Nix option handling, all Sun and moon combinations, and the installer flow.

Each Sun selects its own PNG artwork through `/etc/sunshine/edition-logo.png`. Fastfetch alias links are installed under `/usr/share/sunshine/fastfetch/logos`: `fastfetch --logo Sol` through `--logo Eliz` selects that Sun’s PNG, and `fastfetch --logo SunshineOS` selects the installer ASCII mark. The Sol text logo remains the offline fallback if its PNG package is not available during installation.
