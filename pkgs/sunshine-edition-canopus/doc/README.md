# sunshine-edition-canopus

The Canopus edition is the image for developers of SunshineOS itself. It builds on the Capella developer setup (`sunshine-dev`, see `/usr/share/doc/sunshine-edition-capella`) and adds `sunshine-hack`. Docker, QEMU/OVMF, git and the other upstream tools come from the edition's package list.

## sunshine-hack

| command | what it does |
|---|---|
| `sunshine-hack setup` | clones the repositories of `/usr/share/sunshine/canopus/repos.toml` (the hub `SunshineOS`, the tools, site, assets and every `tak0dan/*` package repository named in `pkgs/*/PKGBUILD`) into `~/Projects`; existing checkouts are kept (`--update` pulls). `--list`, `--only NAME`, `--depth N`, `--dry-run`. |
| `sunshine-hack builder` | `docker build -t sunshineos-builder .` in the checkout (`--pull` newer base image, `--clean` no cache). |
| `sunshine-hack test [name]` | runs `test/test_*.py` with unittest and `test/static.sh`, `wsl-static.sh`, `release-parts.sh` (none needs root, a VM or an ISO). `name` filters by file name. `SUNSHINE_KEYRING_SRC` / `SUNSHINE_REPO_SRC` are set to the sibling checkouts from `setup` when they exist. |
| `sunshine-hack iso [--fast]` | runs `./make-iso.sh` (whole pipeline) or, with `--build-only`, `./build.sh`. Options set the documented variables: `--fast` = `FAST=1` (output in `out/fast/`), `--edition` = `SUNSHINE_EDITION`, `--zstd N` = `ZSTD_LEVEL`, `--cache DIR` = `SUNSHINE_CACHE`, `--base-dir DIR` = `SUNSHINE_BASE_DIR`. `--clean` = `make-iso.sh --clean`. `--dry-run` prints the command. |
| `sunshine-hack vm [iso]` | boots the given or newest ISO (`out/fast`, `out`) in QEMU with OVMF UEFI, KVM when usable, and a scratch qcow2 disk plus a private copy of the UEFI variables in `<checkout>/test/tmp`. `test/dev-vm.sh` drives VirtualBox, so it is not used here. |
| `sunshine-hack release-check` | prints the "Publishing a release" checklist from `docs/RELEASING.md` and the current `VERSION`. |
| `sunshine-hack access` | reports docker group, socket and sudo status and prints the commands for you to run. It changes nothing. |
| `sunshine-hack envrc [--install]` | the sample `.envrc` for the checkout: runs `tools/sync-overlay.sh` when `overlay/` is newer than `profile/airootfs`, adds `tools/` to PATH, uses the shared cache. |

The checkout is found from `--project`, `$SUNSHINE_PROJECT`, the current directory (when it has `make-iso.sh`) or `~/Projects/SunshineOS`.

## Docker group and sudo

`sunshine-hack access` only reports. Normally `sudo usermod -aG docker $USER` (then log in again) is all that is needed. `/usr/share/sunshine/canopus/sudoers.example` explains how to create a sudoers drop-in with `visudo` if you really want one; nothing in this package edits sudoers.

## Shared package cache

`/usr/lib/tmpfiles.d/sunshine-canopus.conf` creates `/var/cache/sunshine-canopus/pacman`. `/etc/profile.d/sunshine-canopus.sh` points `SUNSHINE_CACHE` at it (build.sh mounts `$SUNSHINE_CACHE/pacman` into the builder container as its pacman cache), unless you set your own. To let host pacman use the same directory too, add `CacheDir = /var/cache/sunshine-canopus/pacman/` to the `[options]` of `/etc/pacman.conf` yourself, after the default `CacheDir`.

## makepkg with ccache

`/etc/makepkg.conf.d/50-sunshine-canopus-ccache.conf` turns `ccache` on in `BUILDENV`; the ccache package must be installed (edition package list).
