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
selected root and EFI partitions.

Fastfetch is built from the pinned Nixpkgs source with the same small upstream
logo-alias patch as the Arch suns. Its default logo is Eirwen's PNG; setting
`FASTFETCH_LOGO_ALIAS_DIR` lets `fastfetch --logo Sol` select any Sun's PNG,
and `fastfetch --logo SunshineOS` select the installer ASCII mark.
