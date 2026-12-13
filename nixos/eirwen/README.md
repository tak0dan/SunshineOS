# Eirwen

Eirwen is a NixOS system selected from SunshineOS Calamares. The live ISO is
used to install it, but the installed system is NixOS, not the Arch live root.

This is a rewrite informed by [Tak_OS](https://github.com/tak0dan/Tak_OS): its
configuration is a readable, declarative manifesto. Eirwen uses a generic
hardware profile, KDE Plasma, NixOS generations, Snapper support on Btrfs, and
the pinned Nix GUI configuration editor. The generated user and hardware
modules are created by the installer and are kept separate from this file.

The Calamares installer requires a working network connection for the NixOS
closure and Nixpkgs inputs. It reuses the selected root and EFI partitions.
