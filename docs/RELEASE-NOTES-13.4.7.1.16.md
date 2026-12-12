# Sunshine OS 13.4.7.1.16

## Boot guard and tools

- The boot guard now restarts by itself when a boot stops in the initramfs emergency shell, stalls, or never reaches the desktop, so the rollback no longer needs manual reboots. Kernel panics restart after 30 s. Every failed try is logged in `/var/log/sunshine-bootguard.log`. The guard works on UEFI and btrfs systems only; ext4 and BIOS installs are refused by design and recover through the GRUB fallback initramfs entry, repair mode or the live medium's repair tool. The installers now switch on the current guard (`/usr/local/bin`), so a fresh install also gets the initramfs restart and the deadline service.
- `sunshine-devvm` (Canopus): pulls the Sunshine OS repository and boots its filesystem in a VM or container, with CLI, TUI and GUI.
- `suspcheck` 2.1.2: sanctioned sources and `.ru` source hosts are blocked; only an administrator password overrides them.
- `sunshine-snapshot` 0.1.2, `uni-pkg-git` and `sunshine-store-git` replace `uni-pkg` and `sunshine-store`.

## Graphical installer

- Calamares now completes a default installation. Fixes address removal of unselected desktops, retrying after a failed attempt and a missing final step.
- Installer pages scroll, keeping **Install** reachable on small screens.
- The Summary page shows the EFI, system and swap partitions. In BIOS mode without an EFI partition, it explains that one is absent.

## Desktop

- The start menu is KDE's standard application launcher.
- The Sunshine Plasma theme is version 4.1.6. Installed systems switch to it at the next login.

## Sunshine Visuals and identity

- Every sun shows its own logo in fastfetch and its own Gate wallpaper (desktop at the first login, SDDM background). All wallpapers of all suns stay installed for everyone.
- `os-release` carries the sun: `PRETTY_NAME="Sunshine OS x86_64 (Sirius)"`, `VARIANT`, `VARIANT_ID`. Both installers write it (`sunshine-flavor-install`), and `sunshine-identity check/apply` keeps it.
- New `sunshine-visuals` commands: `list logos|wallpapers`, `set-logo`, `reset-logo`, `fetch-logos`, `set-wallpaper`, `gate-wallpaper`. The "Sunshine Visuals" window has tabs for the terminal logo (shipped or your own, with a button to get the shipped ones again from GitHub), the wallpaper, and the sun look.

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
