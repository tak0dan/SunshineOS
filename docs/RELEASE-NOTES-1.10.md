# Sunshine OS Sol 1.10: what is new

Changes since 1.9.

## Desktops and visuals
- GNOME, Xfce, Sway, COSMIC and Hyprland components are available in the install selection and included in the ISO package set.
- `sunshine-restore-visuals` applies profiles only for components present on the installed system.
- Plasma uses its native Kicker application menu with the Sunshine menu icon, Meta shortcut and Breeze controls. Its live runtime appearance still needs a dedicated Plasma-session check.

## Installation and updates
- Calamares reports the UEFI partition plan, EFI size/mount, Btrfs root and home subvolume, and swap-file choice more clearly.
- Desktop package pruning is best-effort with transaction details recorded; official/AUR source handoff resolves exact package names and versions before replacing prepacked applications.
- Update conflict recovery checks package ownership and uses a narrow exact-path retry instead of broad file overwrites. Maintenance hooks include health checks, restore points and kernel-to-GRUB synchronization.

## Boot and Sunshine integration
- GRUB theme sizing and generation are handled by the theme generator; kernel synchronization runs after pacman transactions.
- Sunshine4 manages Hyprland addons, including the window-mode controls and tiling toggle.
- A dedicated Steam/Gamescope session is available where its runtime and graphics path are supported.

## Validation notes
- Candidate ISO `sunshineos-2026.12.06-x86_64.iso` SHA-256: `fa04988d41b0758db1e27683f21fa7cd0164a5d5365128a985d9826f718b217e`.
- BIOS and UEFI boot metadata and the embedded package revision were checked. The ISO booted to live Plasma; applying the included Sunshine global theme produced the Sunshine panel icon and a working native Kicker categories/search menu. The preceding D528 regression installed and booted UEFI with Xfce and COSMIC selected; it also exercised online updates, Linux/LTS kernel installation and GRUB synchronization.
- See `test/reports/regression-2026-12-06-fa04988/REPORT.md` for the precise scope and evidence.
