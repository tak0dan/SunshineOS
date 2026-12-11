# sunshine-edition-canopus

The Canopus edition is the image for developers of SunshineOS itself. It builds on the Capella developer setup (`sunshine-dev`, see `/usr/share/doc/sunshine-edition-capella`) and adds `sunshine-hack`. Docker, QEMU/OVMF, git and the other upstream tools come from the edition's package list.

## sunshine-hack

The full developer guide is `docs/CANOPUS.md` in the SunshineOS checkout. Summary:

| command | what it does |
|---|---|
| `sunshine-hack setup` | clones the repositories of `/usr/share/sunshine/canopus/repos.toml` into `~/Projects`; existing checkouts are kept (`--update` pulls). `--list`, `--only NAME`, `--depth N`, `--dry-run`. |
| `sunshine-hack builder` / `image [info]` | `docker build -t sunshineos-builder .` in the checkout (`--pull`, `--clean`); `image info` prints the size and age of the image. |
| `sunshine-hack test [name]` | runs `test/test_*.py` (unittest) and `test/static.sh`, `wsl-static.sh`, `release-parts.sh`; none needs root, a VM or an ISO. |
| `sunshine-hack iso [--fast]` | `./make-iso.sh` (or `./build.sh` with `--build-only`) with `FAST`, `SUNSHINE_EDITION`, `ZSTD_LEVEL`, `SUNSHINE_CACHE`, `SUNSHINE_REPO_SRC`. |
| `sunshine-hack component list\|swap ID SOURCE [--exclusive]\|reset ID\|all\|apply\|status` | swap one element of the system (`components.toml`, your choices in the git-ignored `components.local.toml`) through `tools/apply-components.sh`. |
| `sunshine-hack fs build [--fast]` | applies the components, syncs the overlay, builds (`EXPORT_ROOTFS=1 make-iso.sh`) and expects the unpacked filesystem in `out/rootfs/`. |
| `sunshine-hack fs export [--iso PATH] [--force] [--host]` | unpacks `arch/x86_64/airootfs.sfs` of an ISO to `out/rootfs/` (builder container, or the host's tools with `--host`). |
| `sunshine-hack fs initramfs` | builds the initramfs for the VM with `mkinitcpio -r` in the builder container (config and hook `sunshine-devroot` in `/usr/share/sunshine/canopus`) and copies the kernel: `out/rootfs-boot/{vmlinuz,initramfs.img}`. Nothing inside the rootfs is changed. |
| `sunshine-hack fs sync` | lays the effective `overlay/system`, `overlay/skel` and the catalogue onto `out/rootfs` (rsync; override and exclusive rules of the components). |
| `sunshine-hack vm` | boots `out/rootfs` in QEMU by direct kernel boot, root over virtiofs (`virtiofsd` started and stopped by the tool; 9p fallback). Default: read-only lower layer under a tmpfs (nothing reaches the host directory); `--write` keeps changes. `--headless`, `--ssh-port N`, `--memory`, `--smp`, `--disk`, `--snapshot`, `--9p`, `--live`. `--iso [PATH]` boots an ISO (OVMF; `--bios` without). |
| `sunshine-devsync [--watch]` | inside the VM started with `vm --live`: mounts the 9p share `sunshine_overlay` and rsyncs it over `/`. |
| `sunshine-hack wsl [--output DIR]` | `sunshineos-wsl-build.sh`, then the `wsl --import` command for Windows. |
| `sunshine-hack store build [--source DIR]\|run\|test` | builds the sunshine-store package with `build-aur.sh` (from your checkout with `--source`), runs `src/app.py` of a store checkout, runs its tests. |
| `sunshine-hack workspace` | which command builds what, and where the outputs are. |
| `sunshine-hack wine prefix\|run PROGRAM` | a dedicated Wine prefix at `~/.local/share/sunshine/wine` (`$SUNSHINE_WINEPREFIX`). |
| `sunshine-hack release-check` | prints the "Publishing a release" checklist from `docs/RELEASING.md` and the current `VERSION`. |
| `sunshine-hack access` | reports docker, kvm and libvirt groups, the sockets and sudo, and prints the commands for you to run. It changes nothing. |
| `sunshine-hack envrc [--install]` | the sample `.envrc` for the checkout. |

The checkout is found from `--project`, `$SUNSHINE_PROJECT`, the current directory (when it has `make-iso.sh`) or `~/Projects/SunshineOS`. `SUNSHINE_HACK_DATA` replaces `/usr/share/sunshine/canopus`; `SUNSHINE_VIRTIOFSD` names the virtiofsd binary (or `none`).

The development loop: edit `overlay/system`, `sunshine-hack fs sync`, `sunshine-hack vm`. The VM needs no UEFI firmware (direct kernel boot) and no ISO. The archiso initramfs cannot be used because it looks for the ISO, which is why `fs initramfs` builds its own.

The packages of the development image (Docker, QEMU, virtiofsd, mkinitcpio, Wine, libvirt, squashfs-tools ...) come from `pkgs/sunshine-starmap/flavors/canopus.json`, not from this package.

## sunshine-devvm

Installed with this edition. Pulls the latest SunshineOS repository and boots its assembled filesystem in QEMU or a Docker/Podman container: `sunshine-devvm doctor|pull|build|boot vm|boot docker|shell|list|stop|clean`, `sunshine-devvm tui`, and the window `sunshine-devvm-gui`. See `docs/CANOPUS.md` and `/usr/share/doc/sunshine-devvm/README.md`.

## Docker group and sudo

`sunshine-hack access` only reports. Normally `sudo usermod -aG docker $USER` (then log in again) is all that is needed; for KVM and libvirt it prints `sudo usermod -aG kvm,libvirt $USER`. `sunshine-hack vm` needs neither libvirt nor root. `/usr/share/sunshine/canopus/sudoers.example` explains how to create a sudoers drop-in with `visudo` if you really want one; nothing in this package edits sudoers.

## Shared package cache

`/usr/lib/tmpfiles.d/sunshine-canopus.conf` creates `/var/cache/sunshine-canopus/pacman`. `/etc/profile.d/sunshine-canopus.sh` points `SUNSHINE_CACHE` at it (build.sh mounts `$SUNSHINE_CACHE/pacman` into the builder container as its pacman cache), unless you set your own. To let host pacman use the same directory too, add `CacheDir = /var/cache/sunshine-canopus/pacman/` to the `[options]` of `/etc/pacman.conf` yourself, after the default `CacheDir`.

## makepkg with ccache

`/etc/makepkg.conf.d/50-sunshine-canopus-ccache.conf` turns `ccache` on in `BUILDENV`; the ccache package must be installed (edition package list).
