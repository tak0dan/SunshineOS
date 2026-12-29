# SunshineOS tools per sun

Which Sunshine tool works where. Repos: [`sunshine-tools-nixos`](https://github.com/tak0dan/sunshine-tools-nixos) (Sirius, Eirwen), [`sunshine-tools-gentoo`](https://github.com/tak0dan/sunshine-tools-gentoo) (Midra, Priorus next to the Arch tools), [`sunshine-tools-temple`](https://github.com/tak0dan/sunshine-tools-temple) (Temple, HolyC). Sol and the Arch suns (Betelgeuse, Capella, Polaris, Canopus, Eliz, Ferruginea: until `sunshine-ferum` publishes a Rust build of a tool, the Sol tool is used; Sangvinius: Blood, then Rust, then the Sol tool, see docs/PORTS.md) keep the tools in this repository.

Legend: **=** works as is · **A** adapted (own implementation, same command name and look) · **N** native (the OS already does it another way, see note) · **-** meaningless here.

| Tool | Arch suns | Sirius / Eirwen (NixOS) | Midra (Gentoo) | Priorus (Arch + Portage) | Temple (TempleOS) |
|---|---|---|---|---|---|
| sunshine-doctor | = | A: nix, config, generations, /boot, failed units | A: Portage, profile, binhost, tree, kernel, init | = plus Portage lines (gentoo repo) | A: disk, boot images, conversion, undo backups |
| sunshine-update / -run | = (pacman) | A: flake or channel, build, switch, rollback, gc | A: sync, `@world`, binhost first, preserved-rebuild | = Arch part, then Portage part | A: compare the Temple CD with installed files, backup, copy |
| sunshine-update-check | = | A: dry build count | A: `emerge -p` count | = (pacman) + gentoo | - (no widget) |
| sunshine-update-space | = | N: `nix-collect-garbage`, `sunshine-update gc` | A: `sunshine-doctor` disk check | = | - |
| sunshine-snapshot / restore points (snapper, grub-btrfs) | = | A: generations replace snapshots | A: snapper or btrfs snapshots on btrfs | = | A: `backup` + the Temple Undo.HC |
| sunshine-backup (restic) | = | = (restic from nixpkgs) | = | = | A: copy of C:/Home, restore never overwrites |
| sunshine-factory-reset | = | A: roll back to generation 1 (`sunshine-update rollback`) | - (reinstall stage3) | = | A: `Sunshine("undo")` |
| sunshine-readonly | = | N: the store is read-only | - | = | - |
| sunshine-rescue, sunshine-bootguard | = | N: boot menu lists generations | A: planned (grub/efi checks reuse) | = | - |
| sunshine-hwdetect (package) | = | A: `sunshine-drivers` | A: `sunshine-drivers` | = | - |
| sunshine-sanity, sunshine-diagnose, sunshine-health-scan, sunshine-health | = | A: `sunshine-health` | A: `sunshine-health`, `sunshine-fix` | = | A: `Sunshine("doctor")` |
| sunshine-fix | = | A: `sunshine-doctor --fix` | A | = | - |
| sunshine-services | = | A: runtime control, prints the declarative line | A: OpenRC or systemd | = | - (one address space, no services) |
| sunshine-repos | = | A: channels / flake inputs | A: eselect repository, binhost | = + Portage | - (components in the Temple manifest) |
| sunshine-drivers | = | A: GPU to NixOS options | A: GPU to VIDEO_CARDS | = | - |
| sunshine-kernel | = | N: `boot.kernelPackages` | A: eselect kernel, gentoo-kernel(-bin) | = | - |
| sunshine-visuals, theme-wallpapers | = | A (wallpapers) | A (wallpapers) | = | - (16 colours; art via Temple DE) |
| spkg, sunshine-portage | = | - (use nix) | - (emerge) | portage via sunshine-portage | planned: paru-like HolyC package manager (Temple roadmap) |
| sunshine-toolbox, UNI, Sunshine Store | = | planned (UNI nix backend) | planned | = | - |
| sunshine-fix-pacman, -pacnew, -keyring-ensure, -hold-explicit, -trust-repair, -state-hook, pacman-guard | = | - | - | = | - |
| sunshine-gaming, -game-run, -performance, -autorotate, -secureboot, -nvidia-initramfs | = | not ported yet (sunshine.tools has no gaming module) | not ported yet | = | - |
| installer helpers (live-setup, register-base, detect-location, session-select, plasma-setup) | = | - (NixOS installer in `nixos/`) | Midra installer | = | Temple CD converter |

Detection, not hardcoding: every port reads the sun from `/etc/sunshine/sun`, the init system from `/run/systemd/system` or `rc-service`, flake or channel mode from `flake.nix`, binhost from `binrepos.conf`.
