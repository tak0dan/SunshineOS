# sunshine-starmap

The flavors of Sunshine OS, shown by the installer as a star map: after choosing packages you pick your **Sun**.

| Star | Flavor |
|---|---|
| **Sol** | The basic, default system |
| **Sirius** | Sol plus Nix: core packages and services are declared in one file (`sunshine-declare`) |
| Vega, Antares, Polaris | Placeholders for future releases: shown, not selectable |

## Adding a release

Add one JSON file to `flavors/` (and a folder `flavors/<id>/root/` if it brings files). The map and the installer read the same file:

```json
{"id": "vega", "name": "Vega", "tagline": "…", "description": "…", "available": true, "order": 3,
 "color": "#d7dcff", "x": 0.82, "y": 0.68, "magnitude": 0.7,
 "features": ["one planet orbits your Sun for each of these"], "packages": ["some-package"], "after_packages": ["etc/some-package"]}
```

`after_packages` are paths that are only copied once the packages are installed (their configuration files).

`sunshine-flavor list | current | apply ID --root DIR | finish`. Offline installations list the flavor's packages for the first update.
`calamares/sunshinestars/` is the installer page, compiled into the Sunshine build of Calamares. Tests: `tests/run.sh`.
