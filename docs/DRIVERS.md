# Drivers and hardware detection

Status 2026-12-30. The work is done by `sunshine-hwdetect` (own repo, `data/profiles.toml` + `data/ids/*.ids`, tests with fake machines).
`sunshine-drivers` (overlay) is the wrapper: `detect | install | auto | update | cleanup | installer`; it falls back to a small built-in plan only while `sunshine-hwdetect` is missing.

## What exists

| Part | Where | What it does |
|---|---|---|
| Detector | `sunshine-hwdetect plan [--json] [--free] [--fixture DIR]` | facts (lspci -mmnn, lsusb, lscpu, virt, DMI chassis, kernels, repo, installed, Secure Boot) -> profiles -> package plan; pure, fixture-testable |
| Profiles | `profiles.toml` | `when` conditions, packages, lib32, services, files, `kind = safe/driver`; update without code changes |
| NVIDIA | `gpu-nvidia-open` (Turing+), `gpu-nvidia-580xx` (Maxwell/Pascal/Volta, Chaotic-AUR), `gpu-nvidia-nouveau` (older, or `--free`) | prebuilt module per stock kernel, DKMS only when a kernel has none; never replaces another installed NVIDIA driver; module checked with `modinfo` for every kernel, driver packages removed again if it is missing; initramfs rebuild verified, config rolled back on failure |
| Hybrid | `hybrid-nvidia`, `hybrid-nvidia-turing` | `nvidia-prime`, `switcheroo-control`; Turing laptops get `NVreg_DynamicPowerManagement=0x02` |
| Early KMS / Wayland | `/etc/modprobe.d/sunshine-nvidia.conf` (`nvidia_drm modeset=1 fbdev=1`, `PreserveVideoMemoryAllocations=1`), `/etc/mkinitcpio.conf.d/sunshine-nvidia.conf`, nvidia-suspend/resume/hibernate enabled | `overlay/.../lib/sunshine/nvidia.sh` is the same list; `cleanup` removes it when the driver is gone |
| AMD, Intel | `gpu-amd`, `gpu-intel`, VA-API/QSV split by id list | mesa, Vulkan, firmware, lib32 |
| Others | Broadcom STA (id list), firmware per network vendor, bluetooth, SOF audio, fingerprint, laptop power, VM guest tools | |
| Safety | restore point (snapper) first, everything prompted (`decide`), non-tty prints the list and installs nothing, declined list for the update hook | installer step is `shellprocess-drivers.conf`, first update and `sunshine-update-run` call `sunshine-drivers update` |

Generation -> branch (`nvidia_branch`): id in `nvidia-580.ids` -> 580; id in 470/390 lists -> nouveau; name GM/GP/GV or id 0x1340-0x1DFF -> 580; name TU/GA/AD/GB/GH/GN or id >= 0x1E00 -> open; else nouveau. `--free` forces nouveau.

| Generation | Examples | Branch | Package |
|---|---|---|---|
| Blackwell, Ada, Ampere, Turing (incl. GTX 16xx, Quadro RTX) | RTX 50/40/30/20 | open | `nvidia-open` / `-lts` / `-dkms` |
| Volta, Pascal, Maxwell | TITAN V, GTX 10xx, GTX 9xx/750 | 580 | `nvidia-580xx-dkms` (Chaotic-AUR) |
| Kepler, Fermi and older | GTX 6xx/7xx, GTX 4xx/5xx | nouveau | mesa + `vulkan-nouveau`; 470xx/390xx are not offered (AUR, unsupported by modern kernels/Xorg) |

## Research (read 2026-12-30)

- Arch news, NVIDIA 590: Pascal and older dropped, main packages `nvidia-open*` only; legacy users go to AUR `nvidia-580xx-dkms` (needs headers). Arch repo now has 620.85.02. https://archlinux.org/news/nvidia-590-driver-drops-pascal-support-main-packages-switch-to-open-kernel-modules/
- EndeavourOS `nvidia-inst`: family from lspci name; TU/GA/AD/GB/GN -> `nvidia-open-dkms`; GM/GP/GV -> nouveau + hint `nvidia-580xx-dkms`; adds headers for each kernel; no Secure Boot, modeset or suspend handling. https://github.com/endeavouros-team/PKGBUILDS (nvidia-inst)
- chwd (CachyOS / Garuda successor of mhwd): TOML profiles, PCI id lists, per-kernel module rule; the id lists in `data/ids` come from it (see NOTICE of sunshine-hwdetect). https://github.com/CachyOS/chwd
- Arch wiki NVIDIA (page could not be fetched in this run; the facts below are from the packages and from earlier knowledge, to be re-read): early KMS, `nvidia-drm.modeset=1`, `NVreg_PreserveVideoMemoryAllocations=1` with the suspend/resume/hibernate services, fine-grained power management `0x02` for Turing+ laptops, PRIME render offload (`prime-run`).

## Gaps found (ordered by value / size)

1. Secure Boot: an unsigned NVIDIA module does not load. Now a plan note (PR sunshine-hwdetect#1); next: `doctor` check, then signing through `sunshine-secure`.
2. `doctor` / `explain`: no command says "why this plan" or checks an installed system (module per kernel, early-KMS files, services, `nvidia-smi`, display falls back to nouveau/modesetting). Reuse `sunshine-health` checks instead of a new framework.
3. Unlisted ids: Maxwell/Pascal/Volta ids missing from the list went to nouveau (fixed in PR #1, range rule).
4. Laptop MUX / hybrid switching: no vendor detection (ASUS `asusctl` is in extra, `supergfxctl`/`envycontrol` only in Chaotic-AUR); offer, prompted, from DMI vendor. Needs real hardware.
5. `nvidia-580xx`: one forum report of trouble with early `MODULES=(nvidia ...)` plus modeset on 580xx; needs a real Pascal machine before the files are kept for that branch.
6. Ampere+ laptops: default dynamic power management is left alone; verify on hardware.
7. Steam/Proton: lib32 NVIDIA/Vulkan are in the profiles when multilib is on; `sunshine-gaming-setup` owns the rest.
8. AMD: ROCm/OpenCL as optional prompted extra; Intel `xe` vs `i915` needs no package change (vulkan-intel covers both).
9. Wayland env vars (GBM/GLX/LIBVA for NVIDIA): not needed with current drivers; leave unset unless hardware tests show a need.

## Needs real hardware to verify

NVIDIA with Secure Boot on; Optimus suspend/resume (Turing, Ampere, Ada, Blackwell laptops); 580xx on Pascal with early KMS; MUX switches (ASUS ROG, Legion, MSI, Razer); Broadcom STA; Arc dGPU; fingerprint readers. VMs cannot pass a GPU through here; the fixtures only prove the plan, not the driver.

## Tests

`python3 -m unittest -q tests/test_hwdetect.py` in sunshine-hwdetect (43 tests: machines per generation, fallbacks, rollback, id list hygiene); `tests/check-packages.sh` (container, every package name exists). SunshineOS: `test/test_drivers_plan.py`, `test_nvidia_cleanup.py`, `test_gaming_drivers.py`.

## Real-device note (2026-12-30)

A hybrid laptop (Intel UHD + GTX 1650 Ti Mobile, nvidia-open-dkms 620.85, linux-zen) showed that `linux-firmware-nvidia` was taken for a second driver and blocked the NVIDIA profile (fixed in sunshine-hwdetect 0.1.2). On that machine prime-run offload, modeset and fbdev worked, but nvidia-suspend/resume/hibernate and switcheroo-control were disabled; the plan now offers enabling them (prompted). **Suspend and resume themselves have not been tested on hardware.**
