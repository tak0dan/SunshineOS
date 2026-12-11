# Development VM: test without building an ISO

`tools/devvm` builds the root filesystem the ISO would carry into a disk image and boots it in QEMU (UEFI). Your
checkout is shared into the VM, so a change to a script, a hook or the installer configuration is tried in seconds.
Needs Docker, QEMU, edk2-ovmf and about 40 GB. The packages of the `[sunshine]` repository are read from `./repo`
(made by `make-iso.sh`) or from `SUNSHINE_REPO=DIR`.

    tools/devvm build            # first time: downloads the system (about 3.5 GB); later: only what changed
    tools/devvm build --from-iso # instead: boot exactly what make-iso.sh packed (or is still packing) into the ISO
    tools/devvm run              # boot it; every run starts clean (--keep keeps your changes, --headless for scripts)
    tools/devvm sync             # apply the checkout's overlay and installer files to the running VM
    tools/devvm ssh              # root shell
    tools/devvm shot screen.png
    tools/devvm key alt-n         # type into the VM (QEMU key names)
    tools/devvm install-media    # then `sync`: the graphical installer can install onto the blank disk (/dev/vdb)

Build the ISO only when the change concerns the boot medium itself (boot menus, the initramfs of the live system) or
as the last check before a release.

`sunshine-devvm` (Canopus edition, CLI, text interface and window) wraps this script: it pulls the latest repository, runs `devvm build`
from the pulled checkout (`DEVVM_DIR` is its cache, `DEVVM_VOLUME` names the Docker volume) and boots the result in QEMU or in a
Docker/Podman container. See the section "sunshine-devvm" of `docs/CANOPUS.md`.
