# Sunshine OS 13.4.7.1.15

## Graphical installer

- Calamares now completes a default installation. Fixes address removal of unselected desktops, retrying after a failed attempt and a missing final step.
- Installer pages scroll, keeping **Install** reachable on small screens.
- The Summary page shows the EFI, system and swap partitions. In BIOS mode without an EFI partition, it explains that one is absent.

## Desktop

- The start menu is KDE's standard application launcher.
- The Sunshine Plasma theme is version 4.1.6. Installed systems switch to it at the next login.

## Health and updates

- `sunshine-health --check` makes no changes. `--fix` repairs until nothing remains to fix and exits non-zero with a list if anything remains. `--transform` converts an Arch-based system to Sunshine OS; this has been verified in containers so far.
- `sunshine-health` is derived from garuda-health 1.12.0 and licensed GPL-3.0-or-later. Its helper packages are `sunshine-dkms-rebuild`, `sunshine-boot-rebuild` and `sunshine-snapper-tools`.
- `sunshine-update` runs the full update: system, AUR, Flatpak, migrations and health check.

## AUR checks

- `suspcheck` 2.0.0 (repo `tak0dan/suspcheck`) checks AUR packages before building. It hooks into paru through `PreBuildCommand` and into yay.
- Its sources include URLhaus, HaGeZi, Phishing.Database, Arch's list of hijacked packages and sanctions lists. It asks before building risky packages and blocks the worst.

## Text installer and editions

- `sunshine-install` accepts `SUNSHINE_FLAVOR` and comma-separated `SUNSHINE_MOONS`. Its menu offers Sol, Sirius, Betelgeuse, Capella, Polaris and Canopus.
- Betelgeuse moons: luna, io, titan, europa, ganymede, triton and antares.
- Betelgeuse with all seven moons was installed in BIOS mode in a VM and booted.
