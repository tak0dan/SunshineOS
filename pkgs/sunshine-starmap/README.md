# SunshineOS Starmap

The Calamares Starmap lets the installer choose a Sun and, for Betelgeuse, any combination of its seven moons. Each Sun remains a selectable flavor of the shared SunshineOS ISO; Sirius and Eirwen are not separate release ISOs.

Sirius and Eirwen are enabled only while the live installer can reach the Nix binary cache. Their stars are gray and disabled while offline. Both offer two opt-in settings, unchecked by default: allow unfree software and allow experimental Nix features. Enabling experimental features opts into `nix-command` and flakes. Eirwen remains a plain `configuration.nix` NixOS install with flakes disabled by default.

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
