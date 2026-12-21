# Eirwen

Eirwen is a NixOS system selected from SunshineOS Calamares. The live ISO is
used to install it, but the installed system is NixOS, not the Arch live root.

This is a rewrite informed by [Tak_OS](https://github.com/tak0dan/Tak_OS): its
configuration is a readable, declarative manifesto. Eirwen uses a generic
hardware profile, KDE Plasma, NixOS generations, and Snapper support on Btrfs.
The generated user and hardware modules are created by the installer and are
kept separate from this file.

Eirwen is built from the plain `/etc/nixos/configuration.nix` manifesto. It
uses the traditional NixOS channel and `nixos-rebuild` workflow, without flakes.
The desktop editor opens the system `configuration.nix` directly, and a separate
desktop action runs `nixos-rebuild switch`. The Calamares installer requires a working network
connection for the pinned Nixpkgs channel and system closure, and reuses the
selected root and EFI partitions. Calamares temporarily stages its live Arch
system in the target; immediately before `nixos-install`, the Eirwen hook clears
that staged root (including its pacman database and user skeleton) while
preserving active `/dev`, `/proc`, `/sys`, and `/run` mounts. Eirwen app and Sun
packages are resolved by the NixOS path and are never passed to pacman. A QEMU
install and reboot check is still required before this path is considered ready.

Fastfetch comes from the pinned Nixpkgs source and remains unmodified. A small
CLI adapter resolves `fastfetch --logo <sun>` against the installed Sun PNGs;
`fastfetch --logo SunshineOS` selects the installer ASCII mark. The adapter only
uses the stable upstream `--logo` option and passes all other arguments through.
