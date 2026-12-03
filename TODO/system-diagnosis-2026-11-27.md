# SunshineOS — full system diagnosis and change history

**Generated:** 2026-11-27 15:31 CET (system date: Fri 27 Nov 2026)
**Machine:** LizaPC — Lenovo ThinkPad T480, firmware N24ET81W (1.56, 2025-09-06), x86_64
**OS:** Sunshine OS (rolling, Arch-based), tools version `2026.11.20.240`
**Kernel running:** `7.3.5-zen1-1-zen` (installed kernels now: `7.3.6.arch1-1`, `6.18.65-1` LTS, `7.3.6.zen1-1`)
**Scope:** every package, configuration and health change from installation (2026-11-22 17:16 CET) to 2026-11-27 15:31 CET.

## 0. How this was measured (sources and baseline)

| Source | Use |
|---|---|
| btrfs birth time of `/` = **2026-11-22 17:16:26 CET** | installation timestamp |
| `/etc/machine-id` born 2026-11-22 17:20:54; `/var/log/pacman.log` starts 17:21:13 | first package activity |
| `journalctl --list-boots` | boot history (6 boots) |
| Snapper snapshot **#1 "Fresh install"** (2026-11-22 17:53:35) | exact pre-change baseline for `/etc` |
| `/var/log/pacman.log` (2199 lines, 189 KB) | all package transactions |
| `/var/log/sunshine/{migrations,apps,update,hyprland-install}.log`, `/var/lib/sunshine/*` | SunshineOS tooling history |
| `snapper list`, `btrfs subvolume list /` | restore points / subvolumes |
| `sunshine-doctor`, `sunshine-diagnose`, `systemctl`, `smartctl`, `sensors`, `journalctl`, `free`, `df`, `ip` | health state |
| `find /etc -newermt '2026-11-22 17:16'` | 139 changed `/etc` files (78 text-visible entries after excluding secrets/generated files) |

Evidence files written next to this report:

* `config-changes-2026-11-27.diff` — full unified diff of `/etc` against snapshot #1 (secrets, SSH host keys, WiFi profiles and password/shadow files excluded).
* `package-changes-2026-11-27.txt` — every install / reinstall / upgrade / removal with timestamps, plus current package state.
* `snapshots-2026-11-27.txt` — complete Snapper list.
* `diagnosis-2026-11-27.log` — raw `sunshine-diagnose` output (generated live at the end of this pass).
* `README.md` — index of this package.

---

## 1. Executive summary

* The machine has been installed for **5 days and ~18 hours** (2026-11-22 → 2026-11-27). It has been booted 6 times; current boot started 2026-11-27 14:56:18 CET.
* **454 package events**: 283 installs, 156 upgrades, 76 reinstalls, 2 removals (`timeshift`, `paru-bin`). Current database: **1494 packages** (360 explicitly installed, 1134 dependencies), 5 AUR/foreign packages, 13 orphans.
* The busiest day was **2026-11-24** (245 installs, 64 reinstalls, 18 upgrades) — the day the desktop/app stack was completed and `sunshine-doctor --fix` runs were made.
* The latest change set is **2026-11-27 15:05–15:20**: the pacman progress bar was enabled, then 91 packages were upgraded (kernels, Qt 6.12.1, PipeWire 1.6.12, Firefox 161, Hyprland 0.57.2-2, firmware 20261124), and `nil-git` was built from the AUR.
* **Current health: `sunshine-doctor` reports "All good" with 3 notes.** No failed services. All three disks pass SMART. Root btrfs is 15% full. Snapper has 32 restore points and automatic pre/post update snapshots.
* The 3 notes are: a pending `*.pacnew`, an update applied since last restart, and a kernel updated (reboot required). See section 6 for the full TODO list.
* Historical noise that has already cleared: 31 `call to execv failed` messages from the Timeshift pre-hook (2026-11-22 → 24, none since), a transient broken `qt6-declarative` package database entry, an initramfs read warning inside an earlier diagnosis, a transient Snapper "0 restore points" report and one failed KDE autostart unit.

---

## 2. Day-by-day change timeline

### 2026-11-22 — installation day

| Time (CET) | What changed |
|---|---|
| 17:16:26 | btrfs subvolumes created (`@`, `@home`, `@root`, `@srv`, `@cache`, `@log`, `@tmp`); installation begins |
| 17:20:54 | machine ID generated |
| 17:21:13 | first pacman command (`-Sy` with temporary config `/tmp/pm-hypr.conf`) — repeated attempts during Hyprland payload installation |
| 17:50:43 | last Hyprland payload attempt; **payload failed**: 115 packages skipped because DNS/mirrors were unreachable ("Could not resolve host: fastly.mirror.pkgbuild.com / github.com", "target not found"). Log: `/var/log/sunshine/hyprland-install.log`; marker: `/var/lib/sunshine/hyprland-failed` |
| 17:50:50 | SunshineOS tools reinstalled (`sunshine-migration-engine 0.1.0-1`, `sunshine-base 0.8-8`). The Timeshift pre-hook emits the first `call to execv failed` error |
| 17:50:58–17:51:01 | migrations applied, all rc=0: `0001-topbar-without-window-widget`, `0002-fewer-login-lockouts` (faillock 10 attempts/5 min), `0003-no-obsolete-repositories`, `0004-firewall-on` (UFW: incoming denied except KDE Connect + mDNS), `0005-faster-boot`, `0006-visible-boot-log` |
| 17:53:13 | first boot; **Snapper #1 "Fresh install"** at 17:53:35 |
| 18:04 / 20:32 | first two `sunshine-diagnose` logs |
| 18:30:35 | `simdutf` installed |
| ~18:36–18:38 | `pacman.conf.backup` / `.pre-sunshine` snapshots written; `[sunshine] SigLevel` hardened to `PackageRequired DatabaseOptional` |
| 19:02 / 19:03 | SunshineOS tool set refreshed (`/usr/bin/sunshine-*`, `/usr/bin/sunshine-snapshot`); `windfall` installed |
| 22:55:50–22:55:51 | `chaotic-keyring`, `chaotic-mirrorlist` installed |
| **22:58:47** | **`[chaotic-aur]` added to `/etc/pacman.conf`** (`Server = https://cdn-mirror.chaotic.cx/$repo/$arch`) — visible from snapshot #24 onward |

Package activity 11-22: **4 installs, 42 upgrades, 4 reinstalls**.

### 2026-11-23 — tools and repository fixes

| Time (CET) | What changed |
|---|---|
| 00:00:01 | first timeline snapshot (#24) — already contains the new chaotic-aur repo |
| 01:31:30 | `sunshine-store 0.4.1-1` installed (AUR/foreign) |
| 02:18:38 | `snapper-tools 1.3.2-1.2` installed (Btrfs Assistant integration) |
| 04:10:12 | **`timeshift 26.11.1-1` removed** — root is btrfs, so Snapper is the backend. The old pre-hook remains and keeps failing harmlessly |
| — | 5 upgrades, 6 reinstalls; boot at 20:16:43 |

### 2026-11-24 — the big configuration/application day

| Time (CET) | What changed |
|---|---|
| 15:23:08 | boot |
| 15:27:30 → 16:15:39 | eight `before sunshine-doctor --fix` snapshots (#60, 67–69, 89, 90, 92, 93) plus one named "before diagnostics fix 20261124-161127 (pacman db dedup + store launchers)" (#91) |
| 15:28:00–15:28:05 | hardware drivers checked; **Sunshine performance profile applied** (`sunshine-performance status`; undo: `sunshine-performance off`). Added `99-sunshine-performance.conf`, BBR/ntsync modules, earlyoom tuning, journald cap, coredump limits, udev I/O schedulers and writeback caps, ananicy-cpp |
| 15:29:12–15:29:37 | `zen-browser-bin 1.24.1b-1` installed from AUR (408 MiB) after two failed attempts ("Pacman is currently in use") |
| 15:33:47 | **`paru-bin 2.2.0-1` removed**; `paru 2.2.1-1` installed earlier in the day from the Sunshine repo; `yay` also remains installed — two AUR helpers coexist |
| 15:40–16:18 | last 14 of the 31 Timeshift-hook `execv` errors |
| 16:40:04 | `/etc/pacman.d/hooks/01-sunshine-timeshift-pre.hook` created (calls `/usr/bin/sunshine-snapshot pre-hook`); no hook errors after this date |
| 20:23:27–20:23:52 | `rate-mirrors --allow-root --protocol https` regenerated `/etc/pacman.d/mirrorlist` (1192 mirrors scanned → 285 lines, fast HTTPS mirrors); original saved as `mirrorlist.sunshine-backup` |
| 20:25:21 | full `sunshine-update` run completed (`/var/log/sunshine/update.log`): mkinitcpio rebuilt for all three kernels, PackageKit refreshed, update state recorded, Snapper post snapshot #97 |
| 20:16:54 | boot; 18 upgrades, 245 installs and 64 reinstalls in total for the day |

**What was installed on 11-24 (grouped):** desktop/gaming stack (Hyprland 0.57.2-1, Hyprland GUI utils, kitty 0.51.1, ghostty, alacritty, quickshell, rofi, wofi, sway-adjacent tools), **Steam + 32-bit `lib32-*` stack + `proton-cachyos-native`**, Discord, Telegram, LibreOffice Fresh 26.8.3 (`sunshine-app-libreoffice`), `code`/electron42 (`vscode`), `opencode`, `claude-code`, `ani-cli`, `github-cli`/`git-hub`, full KDE Plasma 6.8.3 extras (Bigscreen, KRD P, Kup, Vault, Welcome, wallpapers), `pipewire`/`wireplumber`, Plymouth themes, Wine/Bottles, diagnostic and filesystem utilities, and the `hyprutils/hyprlang/hyprcursor/hyprgraphics` family. Full list: `package-changes-2026-11-27.txt`.

### 2026-11-27 — current day, progress bar and large upgrade

| Time (CET) | What changed |
|---|---|
| 14:56:18 | current boot; 1 min 9.595 s boot time |
| **15:05:02** | **`/etc/pacman.conf` modified: `NoProgressBar` was commented out (`#NoProgressBar`), so pacman now draws the package-install/download progress bar. `ILoveCandy` (Pac-Man style bar) and `VerbosePkgLists` were retained; `ParallelDownloads = 8` unchanged.** Snapshot #114 (pre-update) already contains this state |
| 15:06:47 → 15:09:51 | snapshot #114 pre / #115 post — `pacman --sync -y -y -u -- hyprland kitty quickshell` |
| 15:07:06 | `sunshine-diagnose` log: 1462 packages, 359 explicit, 4 foreign, 79 pending updates |
| 15:09:51 → 15:12:43 | snapshots #116/117 and #118/119 — 91 upgrades plus 26 dependency installs (`aws-c-*`, s2n-tls, nix 2.36, cbindgen, nasm, onnxruntime-cpu, wasi-*, xvfb, zip) |
| 15:12:43 | `sunshine-state.hook` recorded the update state (root snapshot 119) |
| 15:20:39–15:20:41 | `nil-git 2026.07.23.r1.g205c8ba-1` built and installed from AUR (`/home/sunshine/.cache/paru/clone/nil-git/`), marked explicit; snapshots #120/#121 |
| 15:15 / 15:25 / 15:26 | repeated `i915` DRM atomic-update errors and UFW blocks logged (see 5.4) |

**Notable upgrades on 11-27:** `linux 7.3.5.arch1-1 → 7.3.6.arch1-1`, `linux-zen 7.3.5.zen1-1 → 7.3.6.zen1-1`, all `linux-firmware-*` `20261019 → 20261124`, `amd-ucode 20261019 → 20261124`, Qt `6.12.0 → 6.12.1` (base, declarative, multimedia, tools, webview, webengine, etc.), PipeWire stack `1.6.11 → 1.6.12`, Firefox `160.0.1 → 161.0`, Hyprland `0.57.2-1 → 0.57.2-2`, `hyprgraphics 0.6.0 → 0.7.0`, `hyprtoolkit 0.6.0 → 0.7.0`, `kwin 6.8.3-2 → 6.8.3-3`, `btrfs-assistant 3.0.0 → 3.1.0`, `github-cli 2.105 → 2.106`, `opencode 2.4.1 → 2.4.2`, `zstd 1.5.7 → 1.6.0`, `ripgrep 15.2 → 16.0`.

Package activity 11-27: **32 installs, 91 upgrades, 2 reinstalls**.

---

## 3. Package state summary

| Day | Installed | Upgraded | Reinstalled | Removed |
|---|---:|---:|---:|---:|
| 2026-11-22 | 4 | 42 | 4 | 0 |
| 2026-11-23 | 2 | 5 | 6 | 1 (`timeshift`) |
| 2026-11-24 | 245 | 18 | 64 | 1 (`paru-bin`) |
| 2026-11-27 | 32 | 91 | 2 | 0 |
| **Total** | **283** | **156** | **76** | **2** |

* **Foreign / AUR packages (5):** `calamares`, `carbonyl`, `git-hub`, `nil-git`, `sunshine-store`.
* **Explicitly installed:** 360 (list in `package-changes-2026-11-27.txt` evidence is reconstructible from `pacman -Qe`; the report focuses on changes).
* **Orphans (13):** `cbindgen`, `cronie`, `imake`, `libgee`, `lua54`, `nasm`, `nix`, `python-docutils`, `vte3`, `wasi-libc++`, `xapp`, `xorg-server-xvfb`, `yasm`. Several are build-time dependencies pulled in on 11-27; review before removing.
* **Pending at 15:07 diagnosis:** 79 updates — now applied by the 15:06–15:12 transactions.

---

## 4. Configuration changes (tracked in full)

Baseline = Snapper #1. 139 files under `/etc` are newer than the install; the unified diff of all text-visible changes (78 entries) is in `config-changes-2026-11-27.diff`. Key changes:

### 4.1 `/etc/pacman.conf` — exact history (progress bar included)

| When | Change | Effect |
|---|---|---|
| Baseline (snapshot #1, file mtime 2026-11-22 00:52:50) | `Color`, `ILoveCandy`, `NoProgressBar`, `VerbosePkgLists`, `ParallelDownloads = 8`, `SigLevel = Required DatabaseOptional`; `[sunshine]` repo first; `[core]`, `[extra]`, `[multilib]` | No progress bar; detailed package lists; 8 parallel downloads |
| 2026-11-22 22:58:47 (snapshot #24 onward) | appended `[chaotic-aur]` / `Server = https://cdn-mirror.chaotic.cx/$repo/$arch` | Chaotic AUR binaries available (paru, zen browser, etc.) |
| **2026-11-27 15:05:02 (snapshot #114 onward, current)** | **`NoProgressBar` → `#NoProgressBar`** | **Pacman progress bar is now shown while downloading/installing packages; Pac-Man (`ILoveCandy`) style retained** |
| Current | also `IgnorePkg = ttf-material-symbols-variable`; `[sunshine] SigLevel = PackageRequired DatabaseOptional` | One font pinned; Sunshine repo signature checking enabled |

Note: the intermediate backups `/etc/pacman.conf.backup` (18:36) and `.pre-sunshine` (18:38) show earlier weaker Sunshine `SigLevel` values (`Optional TrustAll` → `PackageOptional DatabaseNever`) before the final hardened value. They are kept as history and are not active.

### 4.2 Other repository / mirror configuration

* `/etc/pacman.d/mirrorlist` regenerated on **2026-11-24 20:23:52** by `rate-mirrors 0.33.0` (`--protocol https`, 1192 mirrors scanned, HTTPS only); original saved as `mirrorlist.sunshine-backup`.
* `/etc/pacman.d/chaotic-mirrorlist` added 2026-11-24 (backup `chaotic-mirrorlist.sunshine-backup` from 11-23 retained).
* Pacman keyrings refreshed; `pubring.gpg`/`trustdb.gpg` changed as packages were signed/added.

### 4.3 Performance / kernel / service tuning (mostly 2026-11-24 15:28)

* `/etc/sysctl.d/99-sunshine-performance.conf` (new): swappiness 100, page-cluster 0, max_map_count 2147483642, `dirty_bytes` 256 MiB, BBR congestion control with `fq` qdisc, TCP fastopen, `tcp_fin_timeout = 5`, NMI watchdog off, split-lock mitigation off, `fs.file-max = 2097152`.
* `/etc/modules-load.d/sunshine-bbr.conf` (`tcp_bbr`) and `sunshine-ntsync.conf` (`ntsync` for Wine).
* `/etc/modprobe.d/sunshine-no-watchdog.conf` blacklists `iTCO_wdt`, `sp5100_tco`, `wdat_wdt`.
* `/etc/default/earlyoom`: Sunshine arguments replacing Arch defaults (`-m 4 -s 4`, avoids systemd/Xorg/Plasma/kwin/sddm, prefers browser/electron/Java processes).
* `/etc/makepkg.conf.d/sunshine.conf`: `MAKEFLAGS="-j8"`, zstd compression using all logical threads.
* `/etc/systemd/journald.conf.d/50-sunshine.conf`: `SystemMaxUse=300M`, `RuntimeMaxUse=100M` (current usage 146.1M — within limit).
* `/etc/systemd/coredump.conf.d`, `system.conf.d/50-sunshine-timeouts.conf`, `system.conf.d/60-sunshine-limits.conf`, `user.conf.d/50-sunshine-timeouts.conf`, `/etc/tmpfiles.d/sunshine-coredump-age.conf`, `sunshine-thp.conf`, `sunshine-thp-shrinker.conf` (new).
* `/etc/udev/rules.d/30-sunshine-zram.rules`, `60-sunshine-ioschedulers.rules` (NVMe `none`, SSD `mq-deadline`, HDD `bfq`), `61-sunshine-writeback.rules` (USB/HDD writeback caps) (new).
* Services enabled after install: `ananicy-cpp.service`, `earlyoom.service`, `sshd.service`, plus Sunshine units `sunshine-apps`, `sunshine-first-snapshot`, `sunshine-rescue-boot`, `sunshine-health.timer`, `grub-btrfsd.service`.
* Timers active: `snapper-timeline`, `snapper-cleanup`, `fstrim` (weekly), `reflector` (weekly), `paccache`, keyring WKD sync, `shadow`, `man-db`, systemd-tmpfiles.

### 4.4 Boot, snapshots and desktop

* `/etc/grub.d/41_sunshine_rescue` updated 2026-11-27 14:56:33: adds a "SunshineOS Live Rescue (last resort)" loopback ISO menu entry.
* `/etc/grub.d/42_nixos` present (NixOS detection hook); `/etc/sunshine/rescue.conf` retains rescue configuration.
* mkinitcpio: `/etc/mkinitcpio.conf.d/sunshine.conf` plus new `linux-lts.preset` and `linux-zen.preset`; all three initramfs images rebuilt during the 11-24 and 11-27 updates.
* `/etc/snapper/configs/root`: hourly/daily/weekly timeline retention (3/3/1), 8 numbered snapshots + 4 important kept, 20% free-space limit.
* `/etc/default/ufw` (active): deny incoming, allow outgoing, allow KDE Connect 1714/tcp+udp and mDNS 5353/udp only.
* `/etc/NetworkManager/system-connections/`: three WiFi profiles added — `Bbox-3FB419D6`, `MIWIFI_Frh7`, `WIFI_EDU` (credentials intentionally excluded from the diff).
* `/etc/security/limits.d`, `/etc/xdg/autostart/*` (Kup, Discover notifier, KWallet, snapper-tools check, Windfall), `/etc/fonts/conf.d/30-win32-aliases.conf`, ALSA conf.d additions, LibreOffice and Nix profile scripts — all added by the applications installed on 11-24.
* `/etc/timeshift/` existed in the baseline and is now gone (timeshift removed on 11-23) — but see the stale hook in section 6.
* `/etc/profile.d/vte.sh` and `vte.sh` prompt-integration script updated by package upgrades.

### 4.5 Pending configuration review

* `/etc/nix/nix.conf.pacnew` (mtime 2026-11-20 14:05, still present): the package version drops `experimental-features = nix-command flakes` from the shipped example while adding comments; the active `/etc/nix/nix.conf` intentionally keeps the experimental features. This is the **one `*.pacnew`** the doctor flags.
* `/etc/pacman.conf.backup`, `.backup2`, `.pre-sunshine`, `/etc/pacman.d/mirrorlist.sunshine-backup`, `/etc/pacman.d/chaotic-mirrorlist.sunshine-backup`, `/etc/default/grub.sunshine-bak` are deliberate rollback copies, not active config.

---

## 5. Restore points and current health

### 5.1 Restore points

* 32 Snapper restore points (snapshot list in `snapshots-2026-11-27.txt`), starting with #1 "Fresh install" and including timeline snapshots, pre/post-update pairs for every pacman transaction since 11-24 21:05, and named pre-fix snapshots from `sunshine-doctor --fix`.
* `snap-pac` takes automatic pre/post snapshots; `grub-btrfsd.service` exposes them in the GRUB menu; `grub-btrfs-overlayfs` is in the mkinitcpio hooks.
* The external drive (`/dev/nvme1n1p2`, 460G btrfs) also contains its own `@`/`@home`/`@root` subvolumes and a long snapshot series (#1286–1295) — that is a separate filesystem, not part of this root's snapshot set.

### 5.2 `sunshine-doctor` (check-only, run live at 15:29)

Result: **"All good (3 note(s))"**. Confirmed: identity, no pacman lock, consistent/intact databases, no partial upgrade, core packages, `[sunshine]` repo, all three kernel images + initramfs present, EFI fallback file, GRUB menu, `/etc/fstab` consistent, microcode in initramfs, all mkinitcpio hooks exist, disk health passed for `sda`, `nvme0n1`, `nvme1n1`, no btrfs device errors, clock synchronised, swap active, no failed services, DNS present, NetworkManager and SDDM enabled, sudo valid, timezone/language set.
Notes: 1 `*.pacnew`; update applied since last restart; kernel updated (restart required).

### 5.3 Resources

* Root filesystem: btrfs on `/dev/sda2`, **215G total, 31G used, 184G free (15%)**, zstd:3 compression, no device errors. `/boot/efi` 720K used of 2G.
* External drive: 460G btrfs, **376G used, 79G free (83%)** — worth housekeeping eventually.
* RAM: 15Gi total, 6.3Gi used, 9.2Gi available; zram swap 7.7G with only 56K used; earlyoom active.
* SMART: `WDC WD5000LPCX` (53 power-on hours, 37 °C), `INTEL SSDPEKKF512G7L` external (12 h, 21 °C) and `XF-512 2230` NVMe (3 h, 28 °C) — **all PASSED**, zero reallocated/pending sectors and zero media errors.
* Temperatures at diagnosis time: CPU package 68–70 °C, NVMe 18–28 °C, battery charging at 43% / 12.35 V. Load average was inflated by concurrent diagnostic commands (11.65) — not a normal idle baseline.

### 5.4 Logs, network and desktop

* No failed systemd units; journal 146.1M against a 300M cap.
* Current-boot error-level messages: `x86/cpu: SGX disabled or unsupported by BIOS`; `virt/tdx: TDX not supported` (firmware features, harmless); `uvcvideo ... Failed to query (GET_CUR) UVC control 9` (webcam quirk); `Bluetooth: hci0: Reading supported features failed (-16)`; wpa_supplicant `multicast RX registrations are not supported`; `gkr-pam: unable to locate daemon control file`; repeated **i915 `[drm] *ERROR* Atomic update failure on pipe A`** at 15:15/15:25/15:26.
* UFW logs periodic blocks of router multicast (`192.168.1.254 → 224.0.0.1`, proto 2) — expected with deny-incoming.
* Network: `wlan0` UP at `192.168.1.34/24` + IPv6, Ethernet `enp0s31f6` DOWN.
* Session: Wayland, active; `XDG_CURRENT_DESKTOP=KDE` (Plasma remains the default session). Audio works for user `sunshine` through PipeWire (`PulseAudio (on PipeWire 1.6.11)`, analog stereo). A root-level `pactl` failure was only a missing user runtime directory, not a system fault.
* Earlier diagnosis (15:07) flagged `qt6-declarative` package files missing, an unreadable initramfs, "0 restore points" and a failed `app-snapper-tools-check@autostart.service`; **all of these were transient during the upgrade** and no longer reproduce in the current checks.
* Fresh `sunshine-diagnose` at 15:32: **0 pending updates**, "No database errors have been found!", all three initramfs images readable, 32 restore points, no failed units. Its `pacman -Qkq` file check lists only boot files that legitimately change outside pacman (`/boot/intel-ucode.img`, `/boot/memtest86+*`); this is not package corruption.

---

## 6. TODO / follow-up list (prioritised)

1. **[High] Reboot to activate the 2026-11-27 update.** Running kernel is `7.3.5-zen1-1-zen`; installed are `linux-zen 7.3.6.zen1-1` and `linux 7.3.6.arch1-1`, plus new firmware and microcode. `sunshine-doctor` explicitly asks for a restart. Snapshot #121 is the rollback point.
2. **[Medium] Review and resolve `/etc/nix/nix.conf.pacnew`.** Keep `experimental-features = nix-command flakes` from the active file if Nix/flakes are still used; then delete or merge the `.pacnew` so the doctor note clears.
3. **[Medium] Remove or repair the stale Timeshift pacman hook.** `01-sunshine-timeshift-pre.hook` still runs `/usr/bin/sunshine-snapshot pre-hook`, which on btrfs exits immediately — but it produced **31 `call to execv failed (No such file or directory)` entries** between 11-22 and 11-24 (none after 16:40 11-24, when the `/etc/pacman.d/hooks` copy appeared). Decide: drop the hook on btrfs systems, or make the pre-hook explicitly detect Snapper and return without invoking pacman's missing executable path.
4. **[Medium] Finish or abandon the incomplete Hyprland payload.** The failed first-day install left `/var/lib/sunshine/hyprland-failed` listing ~40 still-missing packages (`hypridle`, `hyprlock`, `hyprsunset`, `hyprpolkitagent`, `xdg-desktop-portal-hyprland`, `uwsm`, `hyprshot`, `cliphist`, `grim`, `slurp`, `swappy`, `fuzzel`, `foot`, `easyeffects`, `matugen`, `wlogout`, `kvantum-qt5`, `nwg-look`, `breeze-plus`, several fonts, etc.). Plasma is still the default session. Either complete the intended Hyprland setup or remove the marker.
5. **[Low] Consolidate AUR helpers.** `paru-bin` was removed on 11-24 but both `paru 2.2.1-1` and `yay` are installed; keep one to avoid duplicated caches/config.
6. **[Low] Review 13 orphaned packages** (`cbindgen`, `cronie`, `imake`, `libgee`, `lua54`, `nasm`, `nix`, `python-docutils`, `vte3`, `wasi-libc++`, `xapp`, `xorg-server-xvfb`, `yasm`) — several are build-time leftovers from 11-27; remove only after confirming nothing depends on them.
7. **[Low] Monitor i915 DRM atomic-update errors.** They recur on the current boot; check for a BIOS/firmware or compositor fix if they become frequent. Webcam UVC and Bluetooth feature-read warnings are minor hardware quirks.
8. **[Low] Housekeeping on the external 460G btrfs drive** (83% full) and journal retention (146M/300M, within limits).
9. **[Documentation] Record the progress-bar setting.** `/etc/pacman.conf` now has `#NoProgressBar` (bar enabled) with `ILoveCandy` styling — this is an intentional SunshineOS UX change as of 2026-11-27 15:05; make sure future ISO/`sunshine-base` updates do not silently restore `NoProgressBar`. The full config history is in `config-changes-2026-11-27.diff`.

---

## 7. Evidence index

| File | Contents |
|---|---|
| `system-diagnosis-2026-11-27.md` | This report |
| `config-changes-2026-11-27.diff` | All text-visible `/etc` changes vs. fresh-install snapshot #1 |
| `package-changes-2026-11-27.txt` | 558 lines: event counts, per-day counts, full install/reinstall/upgrade/remove lists, current package state |
| `snapshots-2026-11-27.txt` | `snapper -c root list` output |
| `diagnosis-2026-11-27.log` | Fresh `sunshine-diagnose` run |

Regenerate key checks with:

```sh
sunshine-doctor                 # health
sunshine-diagnose --print       # raw diagnosis
snapper -c root list            # restore points
grep -E '\[ALPM\] (installed|removed|upgraded|reinstalled)' /var/log/pacman.log
diff -ru /.snapshots/1/snapshot/etc /etc
journalctl -b -p err --no-pager
```

*Report written to `SunshineOS/TODO/` on the external btrfs drive as requested. Generated by an automated diagnosis pass; no system configuration was modified during the diagnosis (only a fresh diagnostic log was produced).*
