# Fastfetch with logo aliases

This package replaces Arch’s upstream Fastfetch package and carries a small upstream-compatible patch to Fastfetch's normal `auto` logo resolver. When `FASTFETCH_LOGO_ALIAS_DIR` is set, a simple case-insensitive name such as `fastfetch --logo Sol` resolves to `<alias-dir>/sol.png`, then `<alias-dir>/sol.txt` if the PNG is absent. Existing built-in logo names keep their upstream behavior unless an alias of the same name is deliberately installed. Path-like names are never treated as aliases. Explicit `--logo-type` settings keep their existing behavior.

The patch uses APIs present in upstream Fastfetch 2.15.0 and in 2.72.0; the package itself is built from the current 2.72.0 release. Runtime checks are provided in `logo-aliases.sh` and run during `makepkg check()`.

SunshineOS exports `FASTFETCH_LOGO_ALIAS_DIR=/usr/share/sunshine/fastfetch/logos`. The alias directory contains the Sun PNGs and a `sunshineos.txt` link to the installer ASCII art. The user's default `current` logo link remains tied to their installed Sun.
