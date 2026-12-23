# 500 - How NixOS installs itself, and how Eirwen compares

Date 2026-12-23. Sources: the official NixOS 26.11 minimal ISO (`nixos-26.11.3221.1fbe61b5b277`, sha256 `a7f6ac0e...95ac`, verified against the
channel's `.sha256`) and the graphical ISO of the same build, both downloaded into empty directories under `/var/tmp`, opened only with `7z`
(never executed), read, and deleted afterwards. Pinned Nixpkgs of Eirwen: `a349d4b3ce42...` (27.05pre), `system.stateVersion = "26.11"`.

## 1. What NixOS does

| Step | NixOS minimal / manual install | NixOS graphical (Calamares, `calamares-nixos-extensions` 0.3.23) |
|---|---|---|
| Partitioning | by hand | Calamares `partition` (ext4/btrfs/xfs/f2fs, LUKS2, one `/` partition + 1 GiB ESP mounted at `/boot`) |
| Hardware config | `nixos-generate-config --root /mnt` writes `hardware-configuration.nix` (UUID/by-label devices, initrd modules from `/sys`) and a commented `configuration.nix` | the `nixos` Python job runs `pkexec nixos-generate-config --root`, then **assembles `configuration.nix` from text fragments** |
| Boot loader | the generated template turns on **one** loader chosen by firmware at generation time: `/sys/firmware/efi/efivars` present -> `boot.loader.systemd-boot.enable` + `efi.canTouchEfiVariables`; absent -> GRUB with `grub.device` left commented (`"nodev"` = EFI only) | `fw_type == "efi"` -> systemd-boot; otherwise GRUB with `grub.device = <Calamares bootdev>` (+ `fsIdentifier = "provided"` for btrfs); never both |
| Install | `nixos-install --root /mnt`: evaluates `<nixpkgs/nixos> -A system` with `nixos-config=/mnt/etc/nixos/configuration.nix`, copies the closure into `/mnt/nix/store`, sets the system profile, **copies the root `nixos` channel into the target** (`--no-channel-copy` skips it), then `nixos-enter -- switch-to-configuration boot` installs the boot loader and activates users | same command through `pkexec nixos-install --no-root-passwd --root`, progress via `--log-format internal-json` |
| After first boot | `nixos-rebuild switch` reads `/etc/nixos/configuration.nix` through `NIX_PATH=nixpkgs=/nix/var/nix/profiles/per-user/root/channels/nixos:nixos-config=/etc/nixos/configuration.nix`; rollback = GRUB/systemd-boot generation list or `nixos-rebuild switch --rollback` | same |
| Flakes | only with `--flake`; `nix.settings.experimental-features` is not needed for the channel workflow | not used by default |

Observations that matter for Eirwen:

* NixOS itself installs **one** loader matching the firmware of the install session. A disk installed from UEFI will not boot in BIOS mode
  and vice versa. Sunshine promises same-disk BIOS + UEFI boots for every Sun (hybrid GPT layout: ESP + `bios_grub` + root), so Eirwen cannot use the
  stock template.
* The only way NixOS supports both on one disk is **GRUB with a real `grub.device` plus `efiSupport` and `efiInstallAsRemovable`**:
  `install-grub.pl` then runs `grub-install --target=i386-pc` on the disk and `grub-install --target=x86_64-efi --removable` on the ESP
  (`"nodev"` would only do the EFI half). The disk must be addressed by a stable path (`/dev/disk/by-id/...`) because `/dev/vda` is not stable across boots.
* Calamares NixOS prefers `fsIdentifier = "provided"` on btrfs because probing with `blkid` inside the chroot is unreliable for subvolumes.
* `update-users-groups.pl` only writes `hashedPassword`/`hashedPasswordFile` for **new** shadow entries when `users.mutableUsers = true`
  (read in the pinned Nixpkgs): a later `passwd` is not undone by `nixos-rebuild switch`.

## 2. How Eirwen compares

Eirwen is installed by the Sunshine Calamares through the shared Sunshine flow (partition, mount, users, Starmap, app selection, summary, disk guard,
preflights); only the **last exec step** differs per Sun:

1. `sunshine-nix-preflight` / `sunshine-eirwen-preflight` (before any disk change): network, Nix, pinned channel, pinned artwork, selected Nixpkgs attributes resolve.
2. Calamares runs its normal Arch steps (unpack, users, bootloader...). Then `shellprocess@eirwen` -> `sunshine-eirwen-install`:
   * `eirwen_target.py --clear` empties the staged Arch root but keeps the mounted ESP, `/home`, `/proc`, `/sys`, `/dev`, `/run` (mount- and symlink-safe, unit tested),
   * **new:** the Arch GRUB left on the ESP (`EFI/SunshineOS` and the firmware entry `SunshineOS`) is removed, so only NixOS GRUB (removable path) boots,
   * copies `/usr/share/sunshine/nixos/eirwen` to `/etc/nixos` (plain `configuration.nix`, `hardware-configuration.nix`, `sunshine-user.nix`, assets),
   * `configure-install.py` writes the host modules: UUID root/ESP/`/home`, btrfs subvolume options, LUKS, **whole-disk by-id GRUB device + efiSupport + efiInstallAsRemovable** (BIOS-only layouts keep the BIOS-only target), opt-in options, app attributes,
   * pins `nix-channel` to the Nixpkgs revision, then `nixos-install --root ... --no-root-passwd` (the normal tool, from `nixos-install-tools` of that revision, `max-jobs = 1`).
3. Differences from NixOS itself, all deliberate: one `configuration.nix` for every user (readable manifesto), Sunshine tools and artwork inside it, GRUB for both firmwares, pinned channel, `hashedPasswordFile` outside the store.

DRY status: partitioning, mount, users, apps, preflight skeleton, disk guard, Starmap, logging and `sunshine-flavor` selection are shared with the Arch Suns; the per-Sun
part is `nixos/eirwen/*` (config) and the installer hook. Remaining duplication: `sunshine-nix-preflight` (Sirius+Eirwen) and `sunshine-eirwen-preflight` both probe `cache.nixos.org`.

## 3. Hard rule

Eirwen is `/etc/nixos/configuration.nix` only. Guarded by `test/test_eirwen_no_flakes.py`: no `flake.nix`/`flake.lock` tracked anywhere, no `--flake`, `nix flake`, `getFlake`,
`nixosConfigurations`, `experimental-features ... flakes` in any Eirwen file, and the generator never writes `flakes` even with every opt-in.

## 4. Evidence on the host (no VM)

Using the host's `nix-instantiate` with a private store under `/var/tmp` (nothing in the user's store): the full system of the pinned revision with
the generated by-id GRUB module evaluates (`grub.devices`, `efiSupport`, `efiInstallAsRemovable` as intended) and instantiates; kernel, Plasma, GRUB, SDDM, Nix and Fastfetch outputs of that revision
are in `cache.nixos.org` (HTTP 200), so only Sunshine's own pieces build locally. See 510 for the VM results.
