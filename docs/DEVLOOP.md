# Dev loop: test the current tree without building an ISO

One shared **tree** (a plain directory) is laid over an existing live ISO as its writable layer (archiso's `cow_label`/`cow_directory`, the
same mechanism as the "persistent changes" entry). The live system is then *the ISO plus the tree*. Anything you drop into the tree
appears in the guest at the same path; the ISO is never modified. Every run builds a fresh ext4 image from the tree, so runs
are isolated copies and a failed install cannot damage the tree or another run. When the tree is right, the ISO build packs the same files.

    test/devloop.sh tree TREE [PKG.pkg.tar.zst ...]   # packages (newer than the ISO's), then profile/airootfs/usr, overlay/system, overlay/skel
    cp my-flavor.json TREE/usr/share/sunshine/flavors/   # inject by hand: same path as in the guest

**Observe / reset**

    export SUNSHINE_QVM=DIR QVM_COW_TREE=TREE QVM_DISPLAY=none QVM_MEM=3072 QVM_SMP=2
    python3 test/qvm.py iso LIVE.iso && python3 test/qvm.py wait-ssh 300    # no key typing: this host's key is in the layer
    python3 test/qvm.py ssh 'sunshine-flavor list'                            # observe
    test/devloop.sh sync TREE                                                 # push a changed tree into the running VM, no reboot
    python3 test/qvm.py stop                                                  # reset = stop and start again (fresh copy of the tree)

**Install matrix / update path / installed-system probes** run unchanged on top: `QVM_COW_TREE=TREE test/devloop.sh matrix LIVE.iso cases.jsonl
--results R.jsonl` is `run_install_matrix.py` (it waits for sshd and for the guest to finish booting instead of typing the bootstrap).

Rules: one guest at a time under the shared VM lock (`flock ~/shrimp-work/locks/vm2.lock`), at most 3 GB / 2 vCPU. Build packages in a folder
without a default ACL (files must be world-readable); `devloop.sh tree` fixes the modes of everything it copies. A package unpacked into the
tree brings its files, not its pacman database entry or scriptlets: use it for the tools the live session runs (installer, starmap, flavors);
the installed system still gets its packages from the repositories.
The matrix, though, installs *the tree*: before each case it overlay-mounts the tree over `/run/archiso/airootfs` (the installer's copy source), so the installed target has the tree's starmap, flavors, repository config and tools. A Sun that neither the ISO nor the tree has is reported BLOCKED up front. The tree's root key and live-boot leftovers ride along (test guests only).
Build an ISO only for the boot medium itself (boot menus, initramfs) or as the last check before a release.
