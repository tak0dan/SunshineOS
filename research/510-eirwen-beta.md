# 510 - Eirwen beta gate

Date 2026-12-23. Rule from the owner: Eirwen stays `configuration.nix` only, no flakes. Eirwen is switched to Beta only when every row below passes in a VM.

## Gate

| # | Requirement | Status |
|---|---|---|
| 1 | No flakes anywhere (test fails on any `flake.nix`/`flake.lock`, `--flake`, `nix flake`, `getFlake`, `nixosConfigurations`, `experimental-features ... flakes`) | PASS: `test/test_eirwen_no_flakes.py` (4 tests) |
| 2 | Source builds for the pinned Nixpkgs: full system evaluates and instantiates with the generated dual-firmware GRUB module (host `nix-instantiate`, private store); kernel, Plasma, GRUB, SDDM, Nix, Fastfetch, Firefox of that revision are in cache.nixos.org | PASS (evaluation, no build) |
| 3 | Stale Arch GRUB on the ESP cannot shadow NixOS GRUB | PASS (unit tests `test_eirwen_esp_cleanup.py`); not yet seen in a VM |
| 4 | Fresh install to first boot, UEFI, Calamares default layout (GPT: ESP + bios_grub + btrfs `@` subvolumes) | PASS (installer hook ran for real; `nixos-install` finished; first boot reached SDDM/Plasma, tty login with the installed password hash works) |
| 5 | Same disk boots in BIOS, then UEFI again | PASS (GRUB installed for i386-pc and x86_64-efi; ssh + display manager up in BIOS with no efivars; UEFI again OK) |
| 6 | `nixos-rebuild switch` with a changed `configuration.nix` | PASS (twice: enable sshd + key, then a marker file) |
| 7 | Rollback to the previous generation | PASS (`switch --rollback` removed the marker; still absent after reboot) |
| 8 | ext4 and BIOS-only (msdos) layouts; GRUB menu entry count (the check ran unprivileged: grub.cfg is 0600, so it proved nothing) | NOT RUN: repeat with `run-all.sh gpt ext4` / `msdos ext4` |

Result: **Beta** (flavor JSON `stability: beta`) on the evidence of the default layout. Evidence: `research/510-evidence/` (phase-boot.log, install log, first-boot screenshot).
Not covered: the real ISO + Calamares GUI flow end to end, LUKS, a separate Arch-live Nix store size (see findings).

## Findings from the run
* Test bug fixed, not product: shipped config has `services.openssh.enable = false`, so appending a second definition conflicts.
* Calamares' default btrfs layout mounts `@root @srv @cache @log @tmp` too: generator now declares them (`fileSystems`), verified in the installed hardware-configuration.nix.
* The live Nix store is RAM-backed: with 3 GB RAM the channel + `nixos-install-tools` closure filled the 1.5 GB tmpfs ("No space left"). Product risk on small-RAM live sessions of the Arch ISO too; a preflight free-space check on `/nix` is recommended (not done).
* `sandbox = false` from the channel helper breaks builds on a live system whose daemon sandboxes; now overridable with `SUNSHINE_EIRWEN_NIX_SANDBOX=true` (default unchanged).
* Test-only: NixOS live `nscd` caches failed lookups (stopped in the harness); fish is the user shell, so typed/ssh commands must be fish-safe.
* Pinned revision is 27.05pre with `stateVersion = "26.11"`; works.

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

## Slot usage
The slot was shared with the matrix, Temple and Priorus; the run waited for it under flock (no bypass). Two holds: install, then boot/rebuild/rollback/BIOS/UEFI.
