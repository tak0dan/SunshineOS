# Canopus: the developer guide

Canopus is the edition of Sunshine OS for the people who build Sunshine OS. It is the Capella developer setup plus the command `sunshine-hack`, and a package list with Docker, QEMU, virtiofsd, libvirt, Wine and the packaging tools. This guide explains how to build everything from one checkout, how to swap one element of the system for another, and how to boot the current filesystem in a virtual machine without building an ISO.

Everything here is a command in your terminal. Nothing needs `sudo` except what the system itself needs once (starting Docker, adding yourself to groups). `sunshine-hack access` tells you what is missing and changes nothing.

## 1. Workspace layout

`sunshine-hack setup` clones the repositories listed in `/usr/share/sunshine/canopus/repos.toml` into `~/Projects`. The main one is `~/Projects/SunshineOS` (the hub); `sunshine-hack` finds it from `--project`, `$SUNSHINE_PROJECT`, the current directory or that path. `sunshine-hack workspace` prints the map below for your checkout.

| Folder or file | What it is |
|---|---|
| `overlay/system` | files of the system (scripts, units, configuration). The source of truth. |
| `overlay/skel` | the skeleton of a new user's home |
| `profile/` | the archiso profile; `profile/airootfs` receives the overlay on every build (generated, not tracked) |
| `pkgs/` | packages built into the `[sunshine]` repository (`repo/`) |
| `aur/` | recipes fetched from the AUR by `build-aur.sh` (not tracked; this is where `sunshine-store` comes from) |
| `catalogue/apps.toml` | the app catalogue |
| `tools/` | helper scripts (`sync-overlay.sh`, `stage-base.sh`, `aur-list.sh`, `apply-components.sh` ...) |
| `components.toml` | the swappable elements (tracked); `components.local.toml` holds your choices (git-ignored) |
| `out/`, `out/fast/` | ISOs; `out/rootfs/` the unpacked filesystem; `out/rootfs-boot/` kernel and initramfs for the VM; `out/sunshineos.rootfs.tar.zst` the WSL image |
| `repo/`, `cache/`, `build/` | built packages, downloads, generated state (`build/pkgs-override`, `build/components`, `build/live-overlay`) |

Which command builds what:

| What | Command | Result |
|---|---|---|
| ISO, release | `sunshine-hack iso` | `out/*.iso` |
| ISO, quick | `sunshine-hack iso --fast` | `out/fast/*.iso` |
| unpacked filesystem | `sunshine-hack fs build [--fast]` or `fs export` | `out/rootfs/` |
| VM boot files | `sunshine-hack fs initramfs` | `out/rootfs-boot/` |
| Docker builder image | `sunshine-hack image` | image `sunshineos-builder` |
| WSL image | `sunshine-hack wsl` | `out/sunshineos.rootfs.tar.zst` |
| store package | `sunshine-hack store build` | `repo/sunshine-store-*.pkg.tar.zst` |

## 2. Build the ISO

```
sunshine-hack iso --fast      # light compression: minutes; the ISO is larger; out/fast/
sunshine-hack iso             # release build: ./make-iso.sh (the whole pipeline); out/
```

`iso` runs `./make-iso.sh` in the checkout (with `--build-only` it runs `./build.sh`, the last step). The build runs in a Docker container; the host is not modified. Options set the variables the scripts document: `--fast` is `FAST=1`, `--edition` is `SUNSHINE_EDITION`, `--zstd N` is `ZSTD_LEVEL` (15 is close to xz in size and much faster), `--cache DIR` is `SUNSHINE_CACHE`, `--repo-src DIR` is `SUNSHINE_REPO_SRC`, `--clean` is `make-iso.sh --clean`. Add `--dry-run` to see the command without running it.

The installed Canopus system sets `SUNSHINE_CACHE` to `/var/cache/sunshine-canopus` (created by the package) so the downloads are shared between builds.

## 3. The Docker builder image

All builds run in the image `sunshineos-builder`, made from the checkout's `Dockerfile`.

```
sunshine-hack image            # docker build -t sunshineos-builder .   (same as: sunshine-hack builder)
sunshine-hack image --pull     # with a newer archlinux base image
sunshine-hack image --clean    # without the layer cache
sunshine-hack image info       # size and age of the image
```

Rebuild it when the base image is old (pacman errors about signatures or missing packages are the usual sign).

## 4. The WSL image

```
sunshine-hack wsl                    # ./sunshineos-wsl-build.sh -> out/sunshineos.rootfs.tar.zst
sunshine-hack wsl --output DIR       # the tarball goes to DIR (a directory)
sunshine-hack wsl --plan             # the script's own dry run: the plan and the package list
```

The command reports the tarball and prints the import command for Windows (PowerShell): `wsl --import SunshineOS $env:USERPROFILE\WSL\SunshineOS C:\path\to\sunshineos.rootfs.tar.zst --version 2`, then `wsl -d SunshineOS`. To try the Windows side from Linux, use the Wine prefix (section 9).

## 5. The sunshine-store package

`sunshine-store-git` is not a folder of this repository: `build-aur.sh` takes its recipe from the AUR into `aur/sunshine-store-git` (package `sunshine-store-git`, which needs `uni-pkg-git`). The source is the repository `tak0dan/sunshine-store`, which `sunshine-hack setup --only sunshine-store` clones next to the hub.

```
sunshine-hack store build                    # FORCE=1 ./build-aur.sh sunshine-store  -> repo/sunshine-store-*.pkg.tar.zst
sunshine-hack store build --source DIR       # the same, but built from YOUR checkout of the store
sunshine-hack store run [--source DIR]       # python3 src/app.py of the checkout (needs the UNI engine installed)
sunshine-hack store test [--source DIR]      # the tests/ (or test/) folder of the checkout, if it has one
```

`--source` makes a local recipe in `build/store-local` (a copy of `aur/sunshine-store/PKGBUILD` whose store source is a tarball of your checkout; UNI still comes from its release) and swaps it in as the component `sunshine-store`. Undo it with `sunshine-hack component reset sunshine-store`. `aur/sunshine-store` must exist: run `./build-aur.sh sunshine-store` once if it does not.

## 6. Swapping one element (components)

`components.toml` lists the swappable elements. `sunshine-hack component list` shows them with the effective choice.

| id | kind | default |
|---|---|---|
| `overlay-system` | tree | `overlay/system` onto `profile/airootfs` |
| `overlay-skel` | tree | `overlay/skel` onto `profile/airootfs/etc/skel` |
| `calamares-branding`, `calamares-modules` | tree | the folders in `profile/airootfs/etc/calamares` |
| `app-catalogue` | file | `catalogue/apps.toml` (installed as `usr/share/sunshine/catalogue.toml`) |
| `sunshine-base`, `sunshine-update`, `sunshine-starmap`, `calamares`, `sunshine-plasma-theme`, `sunshine-icon-theme`, `sunshine-sddm-sunrise` | package | `pkgs/NAME` |
| `sunshine-store` | package | the AUR recipe `aur/sunshine-store` |

A tree is a directory laid over a target directory inside `profile/`; a file is one file; a package is the source folder of a package (it has a `PKGBUILD`) that is built into the `[sunshine]` repository instead of the default.

Your choices go in `components.local.toml`, which git ignores. Tracked files are never edited to apply a choice:

```
sunshine-hack component swap ID SOURCE [--exclusive]   # writes the choice and applies it
sunshine-hack component apply                          # lay all choices down again (idempotent; --refresh refetches git sources)
sunshine-hack component status
sunshine-hack component reset ID                       # or: reset all
```

`SOURCE` is a directory (a file for kinds `file`), or `git+URL#REF` (a shallow clone into `cache/components/`; REF is a tag, branch or commit and is required). `--exclusive` (trees only) means the files of the default tree are not laid down, only yours. `tools/apply-components.sh` does the work (`list`, `apply`, `status`, `reset`, `set`, `unset`, `path ID`); `sunshine-hack component` is a thin wrapper. It checks everything first (unknown ids, missing paths, `..` in paths, targets outside `profile/`) and changes nothing when something is wrong.

How it works: trees and files are copied over the target after the normal overlay sync. Before a file is overwritten or removed it is saved in `build/components/`; `reset` puts it back (a file you changed meanwhile is kept and reported). Package overrides are copied to `build/pkgs-override/ID/`, and `build-aur.sh` prefers that folder over `pkgs/ID`. Because some targets are tracked files (the Calamares folders), `git status` shows them modified while an override is applied; `component reset` restores them.

### Example 1: swap the app catalogue

```
cp catalogue/apps.toml ~/work/my-apps.toml          # edit the copy
sunshine-hack component swap app-catalogue ~/work/my-apps.toml
sunshine-hack fs sync                               # out/rootfs/usr/share/sunshine/catalogue.toml is now yours
sunshine-hack vm                                    # boot and look
sunshine-hack component reset app-catalogue
```

For an ISO build, `make-iso.sh` must read the catalogue from `tools/apply-components.sh path app-catalogue` (see section 10).

### Example 2: try a changed sunshine-update

```
cp -r pkgs/sunshine-update ~/work/sunshine-update    # a copy of the package folder: PKGBUILD, engine/, wrapper
$EDITOR ~/work/sunshine-update/engine/...
sunshine-hack component swap sunshine-update ~/work/sunshine-update
FORCE=1 ./build-aur.sh sunshine-update               # builds it from build/pkgs-override instead of pkgs/
```

`tools/stage-base.sh` packs `sunshine-update-src.tar.zst` from the checkout into `pkgs/sunshine-update`; the override receives that fresh tarball, so for your edits to be in the package the stage step has to read the engine from `tools/apply-components.sh path sunshine-update` (section 10). Until then edit `pkgs/sunshine-update` in a branch instead.

### Example 3: replace the Calamares branding

```
cp -r profile/airootfs/etc/calamares/branding/sunshine ~/work/brand/sunshine   # edit logo.png, show.qml, stylesheet.qss
sunshine-hack component swap calamares-branding ~/work/brand
sunshine-hack component status
sunshine-hack iso --fast                              # the installer in the ISO uses your branding
sunshine-hack component reset calamares-branding      # the tracked files are restored
```

Use `--exclusive` when your folder must replace the default completely (for example a branding folder with a different name); without it your files are added to the default ones.

## 7. The filesystem, and the live VM loop

An ISO compresses the system into a squashfs; building it takes minutes and booting it needs the installer's bootloader. For development there is a faster loop: the finished filesystem lives as a plain directory, `out/rootfs/`, and QEMU boots that directory directly.

```
sunshine-hack fs build --fast      # components + overlay + ISO build + export of out/rootfs (once, or after package changes)
sunshine-hack fs initramfs         # kernel and initramfs for the VM into out/rootfs-boot/ (once per kernel)
sunshine-hack vm                   # boot the directory
# edit overlay/system/..., then:
sunshine-hack fs sync              # lay the overlay and your components onto out/rootfs (seconds)
sunshine-hack vm                   # the next boot sees the change
```

Without a build you can unpack an existing ISO: `sunshine-hack fs export [--iso PATH] [--force]` (in the builder container; `--host` uses the host's `bsdtar` and `unsquashfs` and skips device nodes). `fs export` and the build give the files to your user (`--keep-owner` keeps root); `fs own` does that for a directory that is root-owned.

How the VM boots: QEMU loads the kernel and initramfs from `out/rootfs-boot/` directly (no firmware, no bootloader: `--uefi` is not needed). The root is the host directory, shared with virtiofs (`virtiofsd` is started and stopped by the tool, without root, with `--sandbox=namespace`: the files are owned by you on the host and appear as root in the guest). Without `virtiofsd` the tool falls back to 9p (slower; files show your host user as owner); `--9p` forces it. The kernel line is `root=sunshine_root rootfstype=virtiofs` (or `rootfstype=9p rootflags=trans=virtio,version=9p2000.L,...`) plus `rw` and `sunshine_overlay=1|0`.

The archiso initramfs cannot be used because it looks for the ISO. `fs initramfs` builds a small one with `mkinitcpio -r out/rootfs` inside the builder container, using the configuration `/usr/share/sunshine/canopus/mkinitcpio-devroot.conf` and the hook `sunshine-devroot` (modules virtio_pci, virtio_blk, virtio_net, virtiofs, 9p, 9pnet_virtio, overlay). The rootfs is mounted read-only there; only the kernel copy and `initramfs.img` are written, into `out/rootfs-boot/`.

Modes of `sunshine-hack vm`:

| Option | Effect |
|---|---|
| (default) `--overlay` | the directory is the read-only lower layer of an overlayfs with a tmpfs on top: the VM cannot damage the host directory, every boot starts clean, changes are lost at shutdown |
| `--write` | the directory is mounted read-write: changes stay in `out/rootfs` (to debug a build) |
| `--headless` | no window; serial console on your terminal (`-nographic`, `console=ttyS0`) |
| `--ssh-port N` | user-mode networking with host port N forwarded to port 22 of the guest |
| `--memory M`, `--smp N` | MiB (4096) and CPUs (4) |
| `--disk` | adds a persistent scratch qcow2 disk in `test/tmp/` (`--disk-size GB`, `--fresh` to start over) |
| `--snapshot` | `qemu -snapshot`: nothing written to disks is kept |
| `--live` | also shares the effective overlay for hot changes into the running VM (below) |
| `--iso [PATH]` | boot an ISO (the newest by default) with OVMF and a scratch disk; `--bios` for SeaBIOS; use it to test the bootloader and the installer |

Hot changes into a running VM: start it with `--live`. The tool stages the effective `overlay/system` (after your components) and `overlay/skel` in `build/live-overlay` and exports it read-only with 9p, tag `sunshine_overlay`. In the guest:

```
sunshine-devsync            # mounts the share if needed and rsyncs it over /
sunshine-devsync --watch    # repeats when files change (polls every 2 s; the share is staged when the VM starts)
# by hand:  sudo mount -t 9p -o trans=virtio,version=9p2000.L sunshine_overlay /mnt && sudo rsync -a /mnt/ /
```

`sunshine-devsync` refuses to run outside a virtual machine unless you pass `--force`. The loop for a running VM is: edit on the host, run `sunshine-hack fs sync` (it also refreshes `build/live-overlay`, which the guest sees at once), then run `sunshine-devsync` in the guest. A changed file is copied over the one in the guest; files that exist only in the guest are left alone. With the overlay boot mode the copy lives in the guest's RAM and disappears at shutdown.

### The latest repository in a VM or a container: sunshine-devvm

`sunshine-hack vm` boots the checkout you already have. `sunshine-devvm` (package `sunshine-devvm`, repository `tak0dan/sunshine-devvm`) is for the other case: it pulls the latest SunshineOS from GitHub into its own cache, assembles the filesystem with the checkout's `tools/devvm build`, and boots it in QEMU or in a Docker/Podman container. It has a command line, a text interface (`sunshine-devvm tui`) and a window (`sunshine-devvm-gui`, "Sunshine DevVM" in the menu), all over one core.

```
sunshine-devvm doctor                     # what is installed, what is missing (installs nothing)
sunshine-devvm pull                       # clone or fast-forward ~/.cache/sunshine-devvm/src; lists the new commits and files
sunshine-devvm build [--pull]             # tools/devvm build from that checkout (needs Docker and the [sunshine] packages: --repo-dir or $SUNSHINE_REPO)
sunshine-devvm boot vm --headless --wait 180      # QEMU: --firmware uefi|bios --memory 4G --cpus 4 --disk-size --keep --console
sunshine-devvm boot docker --mode systemd         # container: systemd as PID 1, never --privileged unless --privileged; --mode shell for bash
sunshine-devvm shell dev | sync dev | shot f.png dev | status | list | stop dev
sunshine-devvm clean --dry-run            # removes only what it made (label org.sunshine-devvm=1, CACHE/vms)
```

Options for another source: `--url`, `--branch`, `--path DIR` (your own checkout, nothing pulled). A pull is fast-forward only and never discards local work. One instance per `--name` runs at a time (default ports: ssh 2223 for a VM, 2225 for a container; `tools/devvm` uses 2222). Full reference: `/usr/share/doc/sunshine-devvm/README.md`.

## 8. Tests

```
sunshine-hack test            # test/test_*.py (unittest) and static.sh, wsl-static.sh, release-parts.sh
sunshine-hack test components # only the files with that word in their name
```

None needs root, a VM or an ISO. `test/test_components.py` tests `tools/apply-components.sh` in temporary directories. The tests of `sunshine-hack` are in the package folder (`python3 -m unittest discover -s tests`); they use stubs for docker, qemu and virtiofsd. `test/smoke.sh`, the boot and install scripts and `live-checks.sh` need an ISO or a VM and are not run by `sunshine-hack test`. Release: `sunshine-hack release-check` prints the checklist of `docs/RELEASING.md`.

## 9. Windows tools with Wine

`sunshine-hack wine prefix` creates a separate prefix at `~/.local/share/sunshine/wine` (`$SUNSHINE_WINEPREFIX` changes it); `sunshine-hack wine run PROGRAM.exe` runs a program in it (creating the prefix first when needed). Use `WINEPREFIX=~/.local/share/sunshine/wine winetricks ...` for runtimes. Put `--dry-run` before the action to see the commands only.

## 10. What the build scripts must provide

The tools above rely on these hooks in the build scripts of the checkout. If one is missing, the matching feature does not work yet:

- `make-iso.sh` and `sunshineos-wsl-build.sh` run `tools/apply-components.sh apply` right after `tools/sync-overlay.sh` (and after the skel copy), and `tools/stage-base.sh` is followed by `tools/apply-components.sh apply` again.
- `build-aur.sh` prefers `/pkgs-override/NAME` (mounted from `build/pkgs-override`) over `/pkgs/NAME`; `tools/aur-list.sh` lists the names in `build/pkgs-override`.
- `make-iso.sh`, `tools/catalogue.py` calls and `sunshineos-wsl-build.sh` read the catalogue from `tools/apply-components.sh path app-catalogue`.
- `build.sh` passes `EXPORT_ROOTFS` to the container and, with it set, copies `/work/x86_64/airootfs` to `out/rootfs` (`sunshine-hack fs build` sets it). Until then use `sunshine-hack fs export`.

## 11. Troubleshooting

| Problem | Cause and fix |
|---|---|
| `permission denied` on `/var/run/docker.sock` | you are not in the `docker` group: `sudo usermod -aG docker $USER`, then log out and in. `sunshine-hack access` shows the state; `sudo systemctl enable --now docker.socket` starts Docker. |
| `Cannot connect to the Docker daemon` | Docker is not running (see above). |
| QEMU says `Could not access KVM kernel module` or is very slow | `/dev/kvm` is missing or not yours. Enable virtualisation in the firmware; `sudo modprobe kvm_intel` (or `kvm_amd`); `sudo usermod -aG kvm $USER` and log in again. Without KVM it still runs, slowly. |
| `OVMF ... not found` (only `vm --iso`) | install `edk2-ovmf`, or use `--bios`. The tool looks in `/usr/share/edk2/x64`, `/usr/share/edk2-ovmf/x64` and `/usr/share/OVMF`. |
| `virtiofsd did not start` | run it by hand to see the message (`/usr/lib/virtiofsd --help`); it needs user namespaces. Use `sunshine-hack vm --9p` meanwhile. |
| `no root filesystem directory` / `has no vmlinuz and initramfs.img` | run `sunshine-hack fs build` (or `fs export`) and then `fs initramfs`. |
| VM stops at the initramfs prompt | read the first lines: the mount of `sunshine_root` failed (no virtiofs/9p support in the kernel of the rootfs, or the tag differs). Rebuild the initramfs after a kernel update. |
| `no space left on device` | builds use many GB in `cache/`, `repo/`, the Docker volume `sunshineos-work` and `out/`. `docker system df`; `docker volume rm sunshineos-work` (rebuilt by the next build); `docker image prune`; delete old ISOs in `out/`. |
| the build or the VM is killed, `Killed`, out of memory | give the build more RAM or swap; `vm --memory 2048` for a smaller VM (the overlay mode keeps changes in the guest's RAM). `ZSTD_LEVEL` and the `--fast` build use less memory than the release build. |
| `unknown id` / `outside profile/` from the components | the id is not in `components.toml` or a path has `..`; nothing was changed. `sunshine-hack component list`. |
| `git status` shows modified Calamares files | a component override is applied; `sunshine-hack component reset all`. |
