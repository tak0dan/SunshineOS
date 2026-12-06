# SunshineOS ISO regression — 2026-12-06

> **Latest candidate:** ISO D528, SHA-256 `d528e4eaa12f251c949e0b50cfdc5a48e6160a36b4669ac2067d267d50b1e083`. Its install, XFCE/COSMIC, online update, GRUB and kernel results are in [the D528 report](regression-2026-12-06-d528e4/REPORT.md). The historical report below describes earlier ISO `3066cc8b`; its untested notes do not supersede D528 results.

## Historical D3066 regression record

## Candidate

- ISO: `out/sunshineos-2026.12.06-x86_64.iso`
- SHA-256: `3066cc8b595661bf8f5666ba4303d9d581c7c51795e1c4487f8757871f36ff87`
- Size: 4,870,694,912 bytes; BIOS and UEFI El Torito, hybrid MBR/GPT, SquashFS Zstandard level 15.
- Guest: QEMU 4 vCPU/4 GiB, 2D VGA, UEFI, fresh 80 GiB qcow2 at `test/tmp/iso-3066cc8b-vm/disk.qcow2`. QEMU is left visible alone on host workspace 5. Earlier VirGL black-screen reports still apply; this run used 2D VGA.

## Calamares and installation

- UEFI mode was identified. Erase-disk plan showed a 2 GiB FAT32 EFI System Partition mounted at `/boot/efi` and a 78 GiB Btrfs system partition mounted at `/` on the 80 GiB test disk.
- Swap page explicitly explained `/home` is a Btrfs subvolume (not a separate partition) and the selected 4 GiB swap is a file in the Btrfs system partition. The swap page offered no swap, swapfile without hibernation, or swapfile with hibernation; 4 GiB/8 GiB size options were visible.
- Apps page listed GNOME, Xfce, Sway, and COSMIC. Selected Xfce and COSMIC. Calamares completed and rebooted into the installed system.
- The online source step spent several minutes at 80% while doing work, then completed. The guest log reported `handed over: 22 of 28`. It rebuilt `sunshine-upgrade` from git to 1.1.0-1 and rebuilt listed AUR font packages. `uni-pkg-git` was held because its AUR recipe awaits review; the preinstalled copy was retained and will be tried at a later update. `sunshine4` remained at the preinstalled copy because no current package source was available.
- Calamares displayed “All done,” but its log ended with `unmount: /tmp/calamares-root-.../dev: target is busy.` Installation still rebooted successfully. Treat this target mount cleanup warning as a defect to investigate.
- The installed system reached SDDM as user `tester`, and the Sunshine Hyprland session booted. The test password was `tester`, per user instruction. This disposable credential is not included in report data.
- Direct package queries confirmed `sunshine-base 0.9-15`, `sunshine4 0.1.0-1`, `cosmic-comp 1:1.12.0-1`, `cosmic-panel 1:1.12.0-1`, `xfce4-session 4.20.4-1`, and `xfce4-panel 4.20.8-1`. This confirms optional desktop packages were installed, but not that their graphical sessions launch.

## Desktop/menu results

- `Super+Tab` opened the Sunshine4/II overview with workspace tiles and search.
- `Super+Q` opened Konsole.
- Clicking the top-left sparkle opened the Intelligence sidebar, not the application menu. This remains a user-visible launcher mapping issue. The Intelligence panel and Hoppy pet overlay obscured much of the desktop. No visible bottom application dock/menu button was present in the tested default session.
- The guest cursor aligned with the visible pointer in 2D mode. The menu search result launch, dedicated Sunshine launcher button, Xfce/COSMIC login sessions, other DEs, and session styling were not runtime-verified.

## Outstanding release tests

- Read and preserve complete `/var/log/sunshine-installer.log`, `/var/log/sunshine-sources.log`, Calamares logs, and the final pacman/handoff state. A guest-only screenshot preserving the visible handoff log is [installed-first-boot-terminal.png](iso-3066cc8b-vm/installed-first-boot-terminal.png); a screenshot with queried desktop packages is [desktop-packages.png](iso-3066cc8b-vm/desktop-packages.png).
- Test XFCE and COSMIC login sessions and styling, GNOME/Sway and other Sunshine profiles, installed update transaction, same-package reinstall/ownership resolution, and kernel/GRUB regeneration.
- Verify the corrected Sunshine application menu icon/action in the installed session and Plasma, then recheck GRUB scrolling on boot.
- Investigate the successful install's `/dev` target-busy unmount warning and why only 22/28 source packages were handed over. Confirm retry-on-update works for deferred package recipes.

The candidate is not yet a release. No claim is made for checks not listed as passed above. Guest-only evidence and VM artifacts are under `iso-3066cc8b-vm/`; the installed guest remains running/visible on workspace 5. Latest host check: about 90 GiB free disk and 3.4 GiB MemAvailable; no ISO build is running.

## Source correction after installed menu check

The installed UI confirmed the cause of the missing dock: end-4's II `Config.qml` defaults `dock.enable` to `false` and `dock.pinnedOnStartup` to `false`. The Sunshine icon/action patch had changed the correct II dock button, but the dock was disabled by default, leaving no visible app-menu control. Updated `tools/sunshineos-edits.py` to enable and pin the supported II dock in generated defaults. Regenerated `hyprland/patches/sunshineos.patch` with `tools/build-sunshineos-patch.sh`; the clean-checkout comparison succeeded. Extended `test/hyprland-menu.sh` to require both defaults; the focused test passes. The generated patch output has one unified-diff blank context line that `git diff --check` reports as trailing whitespace; the transformation itself was generated and applied cleanly. This source fix is not in ISO `3066cc8b` and needs a new build and runtime dock/menu check.

## Installed updater check

Ran `sunshine-update` in the installed guest with network available. Preflight checks passed (boot mode, free space, pacman lock/database/keyring, NVIDIA mismatch, power, and network). Repository update completed with no pending official-package upgrades. The updater then recognized newer source/AUR candidates by their exact package names; it correctly held `uni-pkg-git` because its recipe is awaiting review, while offering the approved source flow for the installed `zen-browser-bin`. That AUR package transaction and the subsequent Sunshine app-package handoff completed. Post-transaction hooks ran, including ConditionNeedsUpdate, PackageKit refresh, component handoff, Sunshine Doctor restore-point bookkeeping, and Snapper snapshots. The updater ended with “All done,” final health check, and tidying up in 6m29s. Screenshot: [update-complete.png](iso-3066cc8b-vm/update-complete.png).

This confirms the update path and package-source replacement flow for the tested AUR app. It does not validate every desktop session, kernel switch/GRUB regeneration, same-version reinstall ownership, or the source recipes deliberately held for review.

## Source validation after updater run

- `bash test/static.sh` passes when pointed at the existing cached `sunshine-keyring` and `sunshineos-repo` source checkouts in `test/tmp/regression-20261205/`. Those source checkouts are outside the normal sibling paths, so the first default invocation failed only its final channel-check prerequisite; the second run set `SUNSHINE_KEYRING_SRC` and `SUNSHINE_REPO_SRC` and passed all checks.
- `bash test/hyprland-menu.sh` passes. `tools/build-sunshineos-patch.sh` regenerated the II dock enable/pin defaults and verified the result against a clean pinned end-4 checkout.
- A repository-wide `git diff --check` reports one line in the generated unified patch: it is a whitespace-only context line required to represent an empty line in patch syntax. All other paths pass `git diff --check`. Zero-context regeneration was rejected by normal `git apply`, so the verified canonical patch format is retained.

## Build resource controls

Closed a release-build resource propagation gap: the host wrapper now forwards `SUNSHINE_BUILD_JOBS` into the ISO container and both host/inner AUR defaults are one job. The release Zstandard level-15 profile is capped at two compression workers and 1 GiB; the general xz profile remains capped at two workers and 2 GiB. `test/build-lto-limit.sh` covers host-to-container propagation, serialized AUR jobs, and the 1 GiB Zstandard cap. The full `test/static.sh` suite passes with the cached signing-channel checkouts configured.
