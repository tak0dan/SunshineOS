# sunshine-starmap

The flavors of Sunshine OS, shown by the installer as a star map: after choosing packages you pick your **Sun**, and tick the **moons** that orbit it.

| Sun | Flavor | Moons |
|---|---|---|
| **Sol** | The basic, default system | none |
| **Sirius** | Sol plus Nix: core packages and services are declared in one file (`sunshine-declare`) | none |
| **Betelgeuse** | SteamOS-style console system: Steam Console session, read-only `/usr`, snapshot rollback, factory reset | luna, io, titan, europa, ganymede, triton, antares |
| **Capella** | A strong developer setup: editors, containers, language tooling, automation, build caches | none |
| **Polaris** | Privacy-hardened XFCE with preloaded pentest tools, default-deny firewall, Tor routing with a kill switch, LAB mode | none |
| **Canopus** | For developers of Sunshine OS itself: ISO building, Docker and QEMU test rigs, packaging and script checks | none |

Moons of Betelgeuse: **luna** (work and office), **io** (gaming), **titan** (development), **europa** (content creation), **ganymede** (study and education), **triton** (media centre), **antares** (homelab and cloud). Any combination can be ticked.

## Using it

```
sunshine-flavor list                                   the suns, with the number of moons
sunshine-flavor current [--root DIR]
sunshine-flavor moons [ID] [--root DIR]                moons of sun ID; without ID the moons chosen on this system
sunshine-flavor apply ID [--root DIR] [--online | --offline] [--moons a,b,c]
sunshine-flavor finish [--root DIR]
```

`apply` installs, in ONE pacman call, the sun's `packages` and `sunshine` lists together with the `packages` and `sunshine` of the chosen moons, plus the
official packages of the catalogue apps. Offline (or when pacman fails) they are written to `/var/lib/sunshine/wanted-packages` for the first update.
The `apps` of the sun and of the moons are catalogue ids: apps with an AUR or setup part are queued as empty files in `/var/lib/sunshine/pending`
(what `sunshine-apps` does), which `sunshine-apps apply` finishes. The chosen moons are written to `/var/lib/sunshine/moons`, the sun to `/var/lib/sunshine/flavor`.
`--moons` ids must be moons of that sun: an unknown or malformed id exits with status 2 and changes nothing. The installer step
`sunshine-flavor-install` reads line 1 (sun) and line 2 (moons, separated by spaces) of `/run/sunshine-flavor`.

## Adding a release

Add one JSON file to `flavors/` (and a folder `flavors/<id>/root/` if it brings files). The map and the installer read the same file:

```json
{"id": "vega", "name": "Vega", "tagline": "…", "description": "…", "available": true, "order": 7,
 "color": "#d7dcff", "x": 0.82, "y": 0.68, "magnitude": 0.7,
 "features": ["short selling points"],
 "sunshine": ["sunshine-edition-vega"],
 "packages": ["upstream-package-or-group"],
 "apps": ["catalogue-id"],
 "needs_network": "what is downloaded and when",
 "after_packages": ["etc/some-package"],
 "moons": [{"id": "io", "name": "Io", "description": "one short sentence",
            "packages": ["upstream-package"], "apps": ["catalogue-id"], "sunshine": ["sunshine-moon-io"]}]}
```

- `packages`: upstream names only (official, Chaotic-AUR); `sunshine`: Sunshine meta packages (`pkgs/<name>/PKGBUILD`); `apps`: ids from `catalogue/apps.toml`.
- `moons` is optional; ids are unique per flavor and match `^[a-z0-9-]{1,30}$`. A flavor with a malformed `moons` field is ignored (`ignoring ...` on stderr).
- `after_packages` are paths that are only copied once the packages are installed (their configuration files).

`calamares/sunshinestars/` is the installer page, compiled into the Sunshine build of Calamares.

## Tests

`tests/run.sh` (unit tests with stubbed pacman: moons, validation, queue, and checks that every flavor JSON matches the schema, every catalogue id exists and every package name is valid).
The test `test_zz_sunshine_meta_packages_have_a_pkgbuild` checks that every `sunshine` name has a `pkgs/<name>/PKGBUILD`.
