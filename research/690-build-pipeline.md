# 690 - one pacstrap, four compression profiles

Date 2026-12-23, main at c37a298f + this change. Author: release build engineer.

## Problem
A release is four images (Standard zstd 15, Compact zstd 22, Performance zstd 11, Alpha zstd 1). Four sequential `make-iso.sh` runs repeat pacstrap, package customisation, initramfs and boot-loader work that is identical; only `mksquashfs` and `xorriso` differ.

## What was built
- `tools/mkiso-profiles.sh` (runs in the builder container; `build.sh` calls it when `PROFILES` is set; `./make-iso.sh --profiles a,b,c,d` sets it). Full `mkarchiso` pass for the cheapest profile (Alpha), then per other profile a derived work directory: copy of the work dir minus `x86_64/airootfs` (bind-mounted from the original) and minus `iso/`, with the `base._make_version/_make_pkglist/_make_boot_on_iso9660/_make_bootmode_*/_make_common_*/_mkairootfs_squashfs/_prepare_airootfs_image` and all `iso.*`/`build.*` run-once flags removed. `mkarchiso -L <label>` then only squashes and assembles.
- Per-profile `profiledef.sh` (symlink farm of `/profile`, no payload copy) so concurrent runs do not share a mutable file.
- At most `PARALLEL=2` compressions (default), `nice -n 10`, `mksquashfs -mem 1G -processors 6`; Compact (slowest) starts first.
- Distinct volume labels `SUNSHINE_YYYYMM` (+`_C`, `_P`, `_A`) and names `sunshineos-<ver>-<profile>-x86_64.iso` (matches the `sunshineos-<ver>-*` pattern of `tools/release-github.sh`); `profiles.tsv` and `SHA256SUMS` in `out/profiles/`.
- `SUNSHINE_WORK_VOLUME` selects the Docker work volume (the dry run used its own, `sunshineos-rel-work`, beside the shared one).
- `tools/release-github.sh`: per-profile notes (`tools/release-notes.py`: VM-tested only, Secure Boot preview, stability per sun from the Starmap flavor JSON), `--notes-file`, and `DRY=1` no longer copies the 4 GB ISO (prints parts/sha256/tag/notes).
- `test/test_mkiso_profiles.py`: stubbed `mkarchiso`, checks labels, levels, one shared airootfs, derived dirs start without an iso tree.

## Measured (dry run on current main, host busy with other agents)
| profile | zstd | pass time | ISO bytes | ISO size | volume label |
|---|---|---|---|---|---|
| alpha (full pass, incl. pacstrap) | 1 | 253 s | 4 355 373 056 | 4.06 GiB | SUNSHINE_202612_A |
| standard | 15 | 244 s | 3 876 421 632 | 3.61 GiB | SUNSHINE_202612 |
| performance | 11 | 140 s | 3 889 381 376 | 3.62 GiB | SUNSHINE_202612_P |
| compact | 22 | 678 s | 3 679 059 968 | 3.43 GiB | SUNSHINE_202612_C |

Total `make-iso.sh --profiles ...` on warm caches: 26 min 11 s, of which about 12 min was the AUR step rebuilding quickshell and 4 min the Alpha full pass; the three derived images took 9 min wall-clock (Compact overlapped the others, 2 at once). A cold build with no package cache will be longer (the old estimate is about 75 min for one image); the derived passes add only 2-11 minutes each instead of a new full build.
Compression levels verified with `unsquashfs -s` (22 and 11 confirmed on the ISOs); volume ids verified with `xorriso -pvd_info`; the non-airootfs file lists of the Alpha and Compact ISOs are identical.
Limits for `tools/release-budget.json`: measured + 5 % (the Codex job had not created the file; this one is new).

## Honest notes
- Levels 11 and 15 differ by only 0.3 % in size here (3.88 vs 3.89 GB, Performance is larger by 12 MB): the Standard/Performance split buys little; Performance is 100 s faster to build, not necessarily to boot (unmeasured).
- The ISO checksums differ from any earlier build; the source gate (`tools/check-sources.sh`) failed on `sunshine-base` 0.9-95 newer than the published 0.9-93, so the dry run used `SUNSHINE_SKIP_SOURCE_CHECK=1`. The final run must pass the gate (publish the package first).
- The Alpha full pass reuses a warm pacman cache and prebuilt payload; no VM boot test was done on the derived ISOs in this task (structure and labels checked only).
- Signing: make-iso signs only the three installer packages (key from `SUNSHINE_SIGNING_HOME`, passphrase passed as a file path). The ISOs get `.sha256` files only; nothing was published.
