# 670 - Hyprland at low RAM and with GPU acceleration (2026-12-23)

Status: **the measurements are NOT done.** The VM slot lock (`/var/tmp/sunshine-vm-slot.lock`) was held by other jobs from 13:30 to 15:55; my queued runs got the slot only twice (one install, one failed hook step). No 2/3/4 GiB boot, no screenshot, no journal of quickshell exists yet, so the root cause of research/360 B3 is **still unproven**. Nothing below claims a measured result.

## What was learned without a boot
- The text installer (`sunshine-install`, flavor sol) installs **Plasma only**: no `hyprland`/`quickshell` package, no Sunshine Hyprland session. Hyprland comes from the Calamares step `sunshine-hyprland-install <root>` (payload `/usr/share/sunshine/hyprland`, online). Any "installed Sol/Hyprland" test disk therefore needs that step run on it (done by `/var/tmp/hypr670/hooks2.sh`, not yet executed). Matrix cases (`run_install_matrix.py`) never exercise Hyprland, which is why break test 7 only saw Plasma.
- The live ISO has no Hyprland at all (autologin session `plasma`), so "live ISO with the Hyprland default" does not exist.
- Startup on a 2 GiB machine is heavy: the dots start the shell, a browser (workspace 2), Telegram, `foot -e btop`, easyeffects, Welcome, Pet, pods, kdeconnect and wl-paste watchers at login; blur (3 passes), shadows, animations and dimming are on.
- earlyoom on the ISO is the Arch default (`-r 3600 -n --avoid init|systemd|Xorg|sshd`, default 10 % memory / 10 % swap thresholds); zram is `min(ram/2, 8192)`. With 2 GiB, 10 % is 200 MB and the avoid list does not protect Hyprland or sddm; quickshell is the biggest process of the session, so it is a candidate for an earlyoom kill. **Hypothesis only.**

## Changes (commit 2e477e70 on branch senior/hypr)
1. `sunshine-hyprland-session`: below `SUNSHINE_LOWSPEC_MB` (default 3500 MB) it exports `SUNSHINE_LOWSPEC=1` and logs it; `~/.config/sunshine/full-effects` turns it off. The Plasma fallback below 2300 MB and its notice are unchanged (last resort).
2. `hyprland/root/etc/skel/.config/hypr/custom/env.lua`: in low-spec mode `hl.exec_cmd` drops the heavy autostart (browser on workspace 2, Telegram, btop, easyeffects, kdeconnect, pods, pet). `custom/general.lua`: blur, shadows, dim and animations off. Both are user files (never overwritten by dots updates) and need no dots-patch rebuild. New users only (skel).
3. Tests: `test/test_lowmem_session.py` (env export at 3/4 GiB, opt-out file, Lua wrapper run with real `lua` against a fake `hl`). `test/hypr_vm.py`: headless QEMU runner with `--gl none|virtio-gl` (virtio-vga-gl + egl-headless) for these measurements.

## Not done / next
- Run the matrix of the task (2/3/4 GiB x software / virtio-gl) after `sunshine-hyprland-install` on a test disk; scripts are in `/var/tmp/hypr670` (`prep.sh`, `boot.sh`, `chain.sh`; a runner chain was queued on the slot).
- Check whether the session's forced `LIBGL_ALWAYS_SOFTWARE=1 WLR_RENDERER_ALLOW_SOFTWARE=1 AQ_NO_ATOMIC=1` (set for every VM) defeats virtio-gl acceleration; likely it does.
- If the journal confirms an earlyoom kill: add `Hyprland|start-hyprland|sddm` to `--avoid`, lower thresholds like `sunshine-performance` (-m 4 -s 4), and let shell-watch restart on SIGKILL/143.
- Existing installs do not get the custom/ files (skel only).

## Before / after
| case | before | after |
|---|---|---|
| 2 GiB, software GL / virtio-gl | not measured | not measured |
| 3 GiB | not measured | not measured |
| 4 GiB | not measured | not measured |
