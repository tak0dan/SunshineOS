# 630 — Standard release-candidate ISO (ZSTD_LEVEL=15)

Built from origin/main 641ff728 (+ smoke fix ed644036). Not published.

- ISO: `release-2026c/src/SunshineOS/out/sunshineos-2026.12.23-x86_64.iso`
- Size: 3,876,421,632 bytes (3.61 GiB, 3.88 GB); airootfs.sfs 3,723,182,080 bytes.
- sha256: `af36d384705a28f7bfcc0b7743cbd42d9f5083bbd34d46acd0e1eaed7f683ba1`

## Build
- `repo/` was replaced by the published `repo-2026d` release (186 assets; sunshine-base 0.9-93, calamares 3.4.2-29, sunshine-update 1.0.0-14, sunshine-art-midra, gentoo-sandbox, sunshine-portage 0.3.1, ...).
- `tools/check-sources.sh` first failed on an untracked `pkgs/sunshine-fastfetch/fastfetch-2.72.0.tar.gz` (build artefact counted as unpushed change); moved out of the tree, then passed.
- `./make-iso.sh` with `ZSTD_LEVEL=15`, signing home = 2026-D keyring, passphrase passed only as a file path. The three installer packages were signed with D529E172… and verified by `verify-gpg-signer.py`.
- build-aur rebuilt gtksourceviewmm, illogical-impulse-{bibata,microtex,quickshell} and wlogout (local recipe pkgrel higher than the published `-0.1`, see check-sources EXCEPTION lines); first round FAILED for four of them, the automatic retry succeeded. These locally rebuilt packages are therefore in the ISO instead of the published `-0.1` ones (to republish if exact SAUR parity is wanted).
- A non-fatal `PackageKit` hook error appears in the log ("Error connecting") during pacstrap; image completes.
- Disk: /home free never below 97 GB.

## Checks
- `test/static.sh`: passed. `test_iso_size_budget.py` + `test_offline_install_deps.py`: 4 passed.
- Image contents (unsquashfs listing): calamares 3.4.2-29 with modules sunshineapps, sunshineappsview, sunshinedbpass, sunshinediskguard, sunshinenetprobe, sunshinestars, sunshineswap(job), sunshineupgrade; sunshine-base-0.9-93 / sunshine-update-1.0.0-14 / sunshine-crypto-profile-0.2.0-2 (+.sig) in `/usr/share/sunshine/pkgs`; sunshine-art-midra, sbctl, nvidia-prime, switcheroo-control, egl-wayland, orca, brltty all installed. No cosmic-*, gnome-shell, gnome-session, linux-lts. gcc, gdb, nodejs are present as dependencies of base-devel / language servers on the profile (not the removed dev groups: no clang, cmake, rust).
- gentoo-sandbox / sunshine-portage / sunshine-tools-gentoo are not on the live image (installed with the Midra/Priorus path), as designed.
- `tools/verify-release.sh` does not exist in the repo yet: not run.
- No-network smoke suite (`SMOKE_MEM=6144`): **31/31 passed** after the fix below.

## Failures and fixes
1. Smoke `fastfetch --list-logos` / completion checks failed: since sunshine-fastfetch 3.0.0 (add-on on stock fastfetch) only `/usr/lib/sunshine-fastfetch/wrapper` lists the Suns, and entries carry descriptions ("  Midra  - ..."), so exact-line matches failed. Test (not the image) was stale. Fix: smoke.sh uses the wrapper and matches `^  <Sun>( |$)`.
2. Smoke Calamares step timed out (25 s) and the serial shell then wedged for all later checks (cascade of 10 failures at 4 GB). Fix: `timeout -k 3 12`, wait 40 s; verified manually in the live VM that Calamares loads sunshineswap and sunshinedbpass. (Both the 4 GB first run and the 6 GB run hit the wedge before the fix.)
   Committed as ed644036 on main (fast-forward push).

## Installer VM
Matrix case-0065 (Sol, UEFI, ext4, 40 GB, no encryption, swap file, short password), one VM under the slot flock, 3 GB, port 2310: **PASS in 551.8 s**, installed system booted and probed. Log: `test/matrix-logs/case-0065.log`. Disk image deleted afterwards. The boot-guard notice (needs UEFI+btrfs) is expected on ext4.

## Cleanup
Old 5 GB ISO (2026.12.22), extracted sfs, VM state removed. `repo/` (757 MB published set) and `cache/` (6.8 GB) kept for the next build.
