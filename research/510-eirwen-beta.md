# 510 - Eirwen beta gate

Date 2026-12-23. Rule from the owner: Eirwen stays `configuration.nix` only, no flakes. Eirwen is switched to Beta only when every row below passes in a VM.

## Gate

| # | Requirement | Status |
|---|---|---|
| 1 | No flakes anywhere (test fails on any `flake.nix`/`flake.lock`, `--flake`, `nix flake`, `getFlake`, `nixosConfigurations`, `experimental-features ... flakes`) | PASS: `test/test_eirwen_no_flakes.py` (4 tests) |
| 2 | Source builds for the pinned Nixpkgs: full system evaluates and instantiates with the generated dual-firmware GRUB module (host `nix-instantiate`, private store); kernel, Plasma, GRUB, SDDM, Nix, Fastfetch, Firefox of that revision are in cache.nixos.org | PASS (evaluation, no build) |
| 3 | Stale Arch GRUB on the ESP cannot shadow NixOS GRUB | PASS (unit tests `test_eirwen_esp_cleanup.py`); not yet seen in a VM |
| 4 | Fresh install to first boot, UEFI, Calamares default layout (GPT: ESP + bios_grub + btrfs `@` subvolumes) | PENDING VM slot |
| 5 | Same disk boots in BIOS, then UEFI again | PENDING VM slot |
| 6 | `nixos-rebuild switch` with a changed `configuration.nix` | PENDING VM slot |
| 7 | Rollback to the previous generation (`switch --rollback`, survives a reboot) | PENDING VM slot |
| 8 | ext4 and BIOS-only (msdos) variants | PENDING VM slot |

## How it is tested (and how to repeat)

`tools/eirwen-e2e/` runs the REAL Eirwen installer hook inside the official NixOS minimal ISO used as the live system (the
Arch ISO build is not needed): `stage-target.sh` reproduces what Calamares leaves behind (hybrid GPT or msdos layout, ext4 or the btrfs
`@ @home @root @srv @cache @log @tmp` layout, a staged Arch skeleton and user), fetches the pinned artwork with the real fetcher, then calls
`sunshine-eirwen-install`. `phase-boot.sh` boots the installed disk headless (QMP keyboard + screenshots): UEFI first boot, typed login on tty2,
typed edit of `/etc/nixos/configuration.nix` (adds sshd and the test key) + `nixos-rebuild switch`, a second change, `switch --rollback`, reboot,
BIOS boot of the same disk, UEFI again. Run under the slot:

    INIT=<init path from the ISO's EFI/BOOT/grub.cfg> ISO_DIR=<dir with nixos-minimal.iso bzImage initrd> \
      flock /var/tmp/sunshine-vm-slot.lock tools/eirwen-e2e/run-all.sh gpt btrfs      # then: gpt ext4, msdos ext4

State and logs: `/var/tmp/eirwen-e2e` (port 2294, 3 GB RAM, 40 GB sparse disk; delete it afterwards).

## Why the run is not done

The VM slot lock was held by another task's 4-hour reservation (until about 05:25) with the install matrix and the Temple job queued ahead of this one,
so no VM could be started under the rules. The run is queued; results go into this file. Eirwen stays **alpha** until rows 4-7 pass.
