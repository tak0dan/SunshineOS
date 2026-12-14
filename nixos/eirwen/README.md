# Eirwen

Eirwen is a NixOS system selected from SunshineOS Calamares. The live ISO is
used to install it, but the installed system is NixOS, not the Arch live root.

This is a rewrite informed by [Tak_OS](https://github.com/tak0dan/Tak_OS): its
configuration is a readable, declarative manifesto. Eirwen uses a generic
hardware profile, KDE Plasma, NixOS generations, Snapper support on Btrfs, and
the pinned Nix GUI configuration editor. The generated user and hardware
modules are created by the installer and are kept separate from this file.

Eirwen is built from the plain `/etc/nixos/configuration.nix` manifesto. It
uses the traditional NixOS channel and `nixos-rebuild` workflow; flakes are
not needed for installation or for the default system configuration. Nix GUI
edits this same file. The Calamares installer requires a working network
connection for the pinned Nixpkgs channel and system closure, and reuses the
selected root and EFI partitions.
