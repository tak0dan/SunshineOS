# sunshine-migration (moving between suns)

The tool lives in its own repository, `tak0dan/sunshine-migration`, and is packaged as `pkgs/sunshine-migration` (built from a tag, listed in
`profile/packages.x86_64` and required by `sunshine-base`). Do not confuse it with `sunshine-migrate`, which runs the small post-update migrations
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
