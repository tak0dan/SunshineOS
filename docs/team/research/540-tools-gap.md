# 540 - Tools gap audit: Sunshine OS vs Garuda, EndeavourOS, CachyOS (+ Artix, AthenaOS)

Date 2026-12-23. Research only: nothing was run from upstream code, no host change, no publishing.
Upstream trees were shallow-cloned into `/var/tmp/audit-tools/{garuda,eos,cachy,artix,athena}` (untrusted data, deleted at the end).

## Method and honest coverage

Read: file lists, headers, function indexes and the key bodies (garuda-update `main-update`/`update-helper-scripts`/`auto-pacman`,
garuda-health function index and fixers, garuda-hooks, garuda-hardware-tool, eos-log-tool/eos-update/eos-update-notifier/eos-manual-intervention/
nvidia-inst/eos-reboot-recommended/reflector-simple function indexes, CachyOS-Settings, cachyos-hooks, chwd args, cachy-chroot layout,
CachyOS-Welcome layout, kernel-manager layout, arch-update man page). Not read line by line: the Qt/Rust GUIs (garuda-assistant,
kernel-manager, packageinstaller, CachyOS-Welcome), Calamares forks, rani/toolbox (web), scx-manager, Athena tools (only layout and licences).
A claim of "Sunshine lacks X" below is a grep over `sunshine-elephant/repos/sunshine-tools/usr/local/bin` and the overlay; absence there
means absent from the tools, not necessarily from a package outside them. Items marked (?) need a second look before work starts.
`research/160-adoption.md` (already ported: snapshot rollback, update-space check, keyring-ensure, clock, services restart, nvidia
cleanup, kernel-module match, boot-repair ESP safety, mirror validity) is not repeated here.

Sunshine side inventoried: 61 scripts in `profile/airootfs/usr/local/bin` (~4.9 kLOC, many are thin wrappers synced from `sunshine-tools`),
repos sunshine-tools (143 files), sunshine-toolbox (Garuda-Toolbox fork, Electron; GPL), sunshine-toolbox-qt (TOML catalogue),
sunshine-snapshot, sunshine-mirrors, sunshine-hwdetect, sunshine-unison, sunshine-store, UNI, sunshine-upgrade, sunshine-handoff,
sunshine-preflight, sunshine-evolution (migration engine, 59 test files), spkg, midra; 284 `test_*.py` in the SunshineOS tree.

## Licences of what was read

| Upstream | Licence (verified from LICENSE / headers) | Port rule |
|---|---|---|
| Garuda (pkgbuilds, garuda-assistant, garuda-welcome, garuda-tools, config-agent, toolbox) | GPL-3.0 (LICENSE; PKGBUILD says GPL-3.0-or-later; no per-file headers) | Sunshine is GPL-3.0-or-later: ports allowed, keep origin + "derived from garuda-linux/pkgbuilds <path>" and Garuda copyright line in the file header |
| EndeavourOS (PKGBUILDS, welcome, eos-bash-shared, eos-quickstart) | GPL-3.0 (LICENSE only, no headers) | same; origin note in header |
| CachyOS chwd | file headers GPL-2.0-or-later (Copyright Vladislav Nepogodin), LICENSE text is GPL-3 | GPL-2.0-or-later code may enter a GPL-3.0-or-later work: keep the SPDX/copyright line |
| CachyOS Welcome, kernel-manager, sysctl-manager, scx-manager, packageinstaller | GPL-3.0 (packageinstaller LGPL-2.0-or-later parts under LICENSES/) | as Garuda |
| CachyOS-Settings, cachyos-recovery | GPL (LICENSE.md, version not stated in the file head: check before copying) | prefer clean-room; the *values* (sysctl numbers) are facts |
| CachyOS cachy-chroot | BSD-3-Clause (SoulHarsh007) | may port with notice; Rust, so clean-room in shell is simpler |
| CachyOS cachyos-hooks | no LICENSE file | clean-room only |
| CachyOS rate-mirrors (fork) | LICENSE file is CC BY-NC-SA 3.0 (non-commercial!) | **never copy**; keep using it only as a runtime tool, `sunshine-mirrors` stays clean-room |
| CachyOS cachy-update (= Arch-Update) | GPL-3.0 | ideas only needed |
| Artix artools, Athena welcome/tweak-tool | GPL-3.0 | as Garuda |
| Athena nexus, cyber-toolkit | MIT | free to port with notice |

Rule used in the plan: "PORT" = derived file keeps upstream header; "CLEAN" = write from the behaviour, no upstream text.

## Where Sunshine already beats them (verified)

1. **Signed, rollbackable tool delivery.** `sunshine-toolsync` verifies a signed manifest, SHA-256 per file, path allow-list, and keeps
   `/var/lib/sunshine/tools-backup` for `rollback`. Garuda's `garuda-update` self-update and EOS's hotfix packages ship unsigned scripts or whole packages. No competitor can fix a broken tool on every installed system the same day with this assurance.
2. **Support report privacy.** `sunshine-support`: umask 077, python redaction of user/host/full name/Wi-Fi names/IPv4+IPv6/MAC/UUID/serial/e-mail/tokens/URL credentials, nothing uploaded. `eos-log-tool` `RemovePersonalData` (eos-log-tool:190) and `cachyos-bugreport.sh` redact far less (cachy: none seen) and upload straight away.
3. **Update flow gates.** update-run: password+code snapshot gate, partial-upgrade and lock-holder detection (libalpm fd scan), space check, clock check, keyring-ensure, Arch-news stop on "manual intervention", service restarts, flatpak repair, paru/yay, paccache, pacnew auto-merge. Garuda has no news gate; EOS has the news check but no snapshot gate.
4. **Installer disk safety / ESP-fallback protection / boot-repair truthfulness** (160-adoption): none of the three competitors checks for a loop/Ventoy live USB, md/LVM holders, or foreign BOOTX64.EFI.
5. **Bootguard + rollback at boot** (`sunshine-bootguard`, `sunshine-snapshot rollback`, recover service): Garuda has snapper+grub-btrfs rollback by hand; CachyOS/EOS have nothing equivalent.
6. **Tests**: 284 python test files, destructive paths run in stubbed/`setpriv` sandboxes. Garuda/EOS/Cachy scripts have no tests in the repos read (Cachy has Rust CI and shellcheck-style workflows only).
7. **Rescue**: `sunshine-rescue` (LUKS, btrfs `@`, password reset, fsck, chroot) is broader than cachy-chroot (mount+chroot only) and garuda-chroot-gui.
8. **Hardware detection safety**: hwdetect has boot-safety checks, `--free`, stale-kernel guard, DKMS-for-every-kernel; chwd has profile CRUD only.
9. **Migrations**: `sunshine-evolution` (plan/verify/recovery history) is stricter than `garuda-migrations-runner` (399-line bash).
10. **Mirrors**: `sunshine-mirrors` validates (HTTPS, serves db, freshness, rollback of last 3 lists, keeps user lines). Garuda only checks count; EOS rankmirrors is bigger (835 lines) but has no restore.

## Feature-by-feature comparison (summary)

| Area | Garuda | EndeavourOS | CachyOS | Sunshine today | Verdict |
|---|---|---|---|---|---|
| Diagnosis | `garuda-health` 1896 lines, ~40 checks, severity, per-issue Fixer with consent, JSON/text, runs before every update | `eos-log-tool` (collect only) | `cachyos-bugreport.sh` (collect only) | `sunshine-doctor` 389 lines, 6 sections (~30 checks), `--fix` | **gap: breadth, severity, JSON, pre-update run** |
| Update flow | `garuda-update`: self-update, hotfix list, conflict auto-answer (expect), CoW space check, changelog, `remote fix/keyring/fullfix/reset-snapper/reset-audio` | `eos-update` 897 lines: `--aur`, `--other-updates`, tips, news-for-you, `eos-manual-intervention` | `arch-update` (orphans, cache, pacnew, services restart, reboot, tray, flatpak, ALHP) | strong gates (see above), no intervention channel, no auto-resolve of known conflicts, no `reset-*` presets | **gap: interventions, conflict table, repair presets** |
| Mirror ranking | rate-mirrors wrapper, count check | `eos-rankmirrors` 835 lines (speed test, fzf/yad UI, hook), `reflector-simple`, `keyserver-rank` | rate-mirrors fork, `cachyos-mirrorlist` repos | `sunshine-mirrors` | parity/better; **gap: keyserver ranking (S)** |
| HW/drivers | `garuda-hardware-tool --check/--free/--nonfree` | `nvidia-inst` 862 lines (series detection, bumblebee/prime/switcheroo, `--conf`), `eos-hwtool` | `chwd` profiles TOML (pci/usb), install/remove/list per profile, localized | `sunshine-drivers` + hwdetect (plan/apply) | parity; (?) per-profile `remove`/`list` in hwdetect |
| Kernels | `linux-garuda`, dracut/uki support | none | `kernel-manager` Qt (repo + AUR build with options) | `sunshine-kernel` CLI + toolbox 60-kernels | parity CLI; GUI optional |
| Snapshots | snapper, grub-btrfs, `garuda-assistant` Snapper page, `reset-snapper`, `01-snapshot-reject.hook` | none | snapper support pkg, limine integration | snapshot + rollback + recover service | **better**; gap: scrub/balance timers |
| Log sending | assistant "Copy for Forum" | `eos-log-tool` uploads to pastebin | `paste-cachyos`, `cachyos-bugreport.sh` | local file only | **gap: optional consented upload (S)** |
| Welcome/first run | garuda-welcome (Qt), setup-assistant | yad welcome + `eos-quickstart` | CachyOS-Welcome (Rust, 20+ locales, tweaks page, DNS, services) | `sunshine-welcome` Qt | parity visual; **gap: tweaks/DNS page (S-M)** |
| Settings/tweaks | assistant toggles ~40 services/groups; common-settings | `power-profiles-switcher` | CachyOS-Settings (~35 drop-ins), sysctl-manager, scx-manager, game-performance | `sunshine-performance` 155 lines (zram, sysctl, THP, schedulers, earlyoom, ananicy), toolbox 40/95 catalogue | **gap: scx, oomd slices, audio-pm, writeback, regdomain** |
| Installer UX | Calamares: editions, btrfs, systemd-boot/UKI | Calamares online/offline, DE choice | Calamares: bootloader choice (GRUB, systemd-boot, rEFInd, Limine), FS choice, CLI installer | Calamares + own text installer, GRUB only (?) | **gap: bootloader choice** |
| Error messages | `noinsults` | tips md per tool | per-tool | Sunshine messages are plain and localized-capable | parity |
| Docs/discoverability | assistant/toolbox pages | `eos-update-tips.md`, bash completions for every tool | man pages (arch-update), wiki | `docs/TOOLS-README.md`, FIRST-AID | **gap: shell completions + man pages (S)** |
| i18n | assistant .ts | 11 languages for update/reboot tools (`btr_*`) | chwd 19 .ftl, Hello 23 page locales | **uk only** (`share/sunshine/i18n/uk.tsv`) | **big gap** |
| Tests | none seen | none seen | CI lint only | 284 test files | **better** |

## Ranked gaps (value / effort; small high-value first)

Value: 5 = prevents broken systems or touches every user. Effort: S < half day, M = 1 day, L = several days (all within the 20-hour project only if parallelised).

| # | Gap | Value | Effort | Learn from (file : function) | Licence / mode |
|---|---|---|---|---|---|
| 1 | Reboot hint only when the running kernel/driver was updated | 3 | S | cachy `cachyos-hooks/cachyos-reboot-required` (reads `/proc/version`, skips alternative kernels, `busctl` notify with 2 s activation timeout so pacman never blocks) | no LICENSE: CLEAN |
| 2 | Doctor breadth + severity + `--json` + run before update | 5 | M | garuda `garuda-health/garuda-health` : `check_for_core_packages`, `check_pacman_conf`, `check_nvidia_kernel_modules`, `check_kernels_in_boot`, `check_efi_bootmgr`, `check_initramfs_success`, `check_cpu_temperature`, `check_available_ram`, `check_outdated_system`, `check_snapper_*`, `check_btrfs_timers`, `check_for_packagekit`, `Fixer`/`apply_fixes`; `garuda-update/main-update:launch_health` | GPL-3: CLEAN preferred (check list is ideas); any copied function keeps Garuda header |
| 3 | Signed pre-update "interventions" channel (known breakage fixed before `pacman -Syu`) | 5 | M | garuda `garuda-update/update-helper-scripts` : `update_hotfixes`, `get_intervention_sequence`, `package-replaces`, `update-intervention-sequence`; eos `eos-manual-intervention` + `eos-manual-intervention.interventions` (MI_<date> functions listed as name/description pairs, per-arch) | GPL-3: CLEAN design on top of toolsync's signature |
| 4 | Auto-resolve known pacman conflicts/provider prompts without `expect` | 4 | M | garuda `garuda-update/auto-pacman` (`auto_replace_conflicts` table, provider choice, noconfirm-safe) | GPL-3: CLEAN: pre-flight `pacman -Syu --print` + table inside the signed interventions file, then answer with `--ask`/`--noconfirm` per package |
| 5 | Optional consented log upload + "copy for forum" | 4 | S | eos `eos-log-tool` : `SendToInternet:115`, `RemovePersonalData:190`; cachy `usr/bin/paste-cachyos`, `cachyos-bugreport.sh` | GPL-3 / GPL: CLEAN (20 lines of curl) |
| 6 | i18n beyond Ukrainian | 5 | M (per language S) | eos `eos-update/btr_eos-update_*` (11), cachy `chwd/i18n/*.ftl` (19), cachy `CachyOS-Welcome/data/pages/<lang>` | data only: CLEAN |
| 7 | Package downgrade tool | 4 | S | eos `eos-downgrade/eos-downgrade`, `downgrade` PKGBUILD (cache then Arch Archive) | GPL-3: CLEAN |
| 8 | Update notifier: news filtered by installed packages, orphans, pacnew, reboot flag | 4 | S-M | eos `eos-update-notifier/arch-news-for-you` (days + installed-package filter), `eos-update-notifier` : `GetUpdateCount`, `SystemLockActive`, `CheckInternetConnection`; cachy `cachy-update/src/lib/check*.sh` | GPL-3: CLEAN |
| 9 | Repair presets (`sunshine-fix reset-audio / reset-snapper / keyring / reinstall-native / fullfix`) | 4 | S | garuda `garuda-update/help` (`remote fix/keyring/fullfix/reinstall/reset-snapper/reset-audio`); garuda-assistant Maintenance page | GPL-3: CLEAN |
| 10 | btrfs scrub/balance timers + doctor check | 3 | S | garuda `garuda-common-settings` `etc/garuda/garuda-config-agent/btrfsmaintenance.yaml`, `garuda-health:check_btrfs_timers` | CLEAN (160-adoption listed it as not built) |
| 11 | Tuning drop-ins missing in `sunshine-performance` (oomd slices, audio-pm, writeback limits, regdomain, timeouts, ntsync, DNS) | 3 | S | cachy `CachyOS-Settings/usr/lib/{sysctl.d/70-cachyos-settings.conf,systemd/system/system.slice.d/10-oomd-per-slice-defaults.conf,udev/rules.d/{20-audio-pm,61-writeback-limits,60-ioschedulers,85-iw-regulatory}.rules,modules-load.d/ntsync.conf}` | GPL: write own values after bench, cite |
| 12 | sched_ext (scx) scheduler switch + status | 3 | S-M | cachy `scx-manager` (service + scheduler choice), `scx-scheds` runtime package | GPL-3 for manager: CLEAN wrapper `sunshine-performance scx [name]`; kernel must have sched_ext (zen/cachy do) |
| 13 | Secure Boot enrol + auto-sign via sbctl | 4 | L | garuda `garuda-secureboot/garuda-secureboot` (341 lines), cachy `usr/bin/sbctl-batch-sign`, 160-adoption "report only" | GPL-3: CLEAN; VM test with OVMF; never enable with Windows dual boot without `-m` (Microsoft keys) |
| 14 | Bootloader choice in installer (systemd-boot; Limine later) | 3 | L | cachy `cachyos-calamares/.../packagechooser_bootloader.conf`, `bootloader.conf`; garuda `garuda-systemd-boot`, `garuda-uki` | GPL-3: PORT config shape with header; needs boot-repair/bootguard/snapshot support per loader |
| 15 | Bootable recovery entry without a USB (+ chroot auto-detect polish) | 4 | L | cachy `cachyos-recovery/mkosi.extra/usr/local/bin/cachyos-recovery`, `cachyos-recovery-notifier`, initcpio overlayfs hook; `cachy-chroot/src/{luks,btrfs,block_device}.rs`; spec `160-specs/cachyos-rescue-entry.md` | GPL / BSD-3: CLEAN |

Smaller items not in the top 15 (all S, do when idle): `keyserver-rank` (eos `keyserver-rank/keyserver-rank`, make keyring refresh pick a live keyserver);
bash/zsh/fish completions and `man` pages for the 12 main tools (eos ships `*.completion` for every tool; arch-update ships man + 3 shells);
`pahis` pacman history viewer (eos); `power-profiles-switcher` (eos, GPL-3, 7 files, fits a tray/hotkey); eos `eos-update --other-updates` hook file
(user drop-in `/etc/sunshine/update.d/*.sh`); `sunshine-support` extras listed as "not adopted" in 160 (package list of foreign pkgs, `eos-log-tool:ForeignPkgInfo`);
Athena `cyber-toolkit` role files (MIT) as store "roles" (security tooling collections) and Athena `athena-tweak-tool` `fixes.py` (one-click fixes page, GPL-3);
chwd-style `sunshine-hwdetect list|remove` if missing (?); `garuda-hooks` `pacnew-check.hook`, `orphans.hook`, `foreign.hook` (pacman-transaction notices; Sunshine has `sunshine-pacnew` but no post-transaction summary) - CLEAN.

## Implementation plan, top 15

Conventions: tools live in `sunshine-tools/usr/local/bin` (+ overlay copy via `sync-overlay.sh`), tests are `tests/test_*.py` (python, stub `sudo/pkexec/su`, run under `setpriv --no-new-privs`, never touch the real host), each tool has `--help` text in its header and a 3-line entry in `docs/TOOLS-README.md`. Sizes are new/changed lines. Order of work is the order of the table (1,5,7,9,10,11 first because they are S and independent; 2,3,4 are the core; 6 in parallel by language; 13-15 only after the Suns are stable).

1. **Smart reboot recommendation.** Files: `sunshine-reboot-recommended` (+hook `92-sunshine-reboot-recommended.hook` unchanged). Compare each updated kernel/driver package with the *running* kernel (`uname -r`, `/proc/version`, `nvidia` module in use via `/proc/modules`) and write the marker only when it matters; never block pacman: notification through `runuser ... timeout 2`. Tests: `test_reboot_recommended.py` (alt kernel updated -> no marker; running kernel updated -> marker; no session bus -> exit 0 within 3 s). ~40 lines.
2. **Doctor v2.** Files: `sunshine-doctor` split into `usr/local/lib/sunshine/doctor.d/NN-name.sh` checks, each prints `LEVEL|id|message|fix-id`; loader gives severity (info/low/high/critical), `--json`, `--fix` with per-fix consent, `--before-update` (quiet, only high+, called from `sunshine-update-run` before the transaction, never blocks except critical). New checks: core/important package presence, pacman.conf lint (CheckSpace, ParallelDownloads, repo order), kernels present in `/boot` and in GRUB, NVRAM boot entry exists (`efibootmgr`), last initramfs build success, RAM/swap pressure, CPU temperature, last-update age, deprecated package list (shipped in signed data), PackageKit holding the lock, snapper timers/config, btrfs timers, NVIDIA module/DKMS vs installed kernels. Tests: one fixture dir per check (fake `/proc`, `/sys`, stub binaries) in `test_doctor_checks.py`, JSON schema test. ~700 lines, keep existing output stable (existing tests must pass unchanged).
3. **Interventions channel.** Files: `usr/share/sunshine/interventions.d/*.sh` (data delivered by toolsync, signed by manifest), `sunshine-interventions` (runner, `list|run|status`), call at top of `sunshine-update-run` after toolsync. Format: file name `YYYYMMDD-slug.sh`, header `# applies: arch=x86_64 pkg=linux-firmware<20250621 requires=<pkg state>`, function `apply` idempotent, `check` returns 0 when needed; state in `/var/lib/sunshine/interventions/done`. Always snapshot first when btrfs; a failing intervention stops the update with the file name and a link to the news entry; each one has a test fixture proving idempotence. Seed with the real Arch interventions of the last 12 months (linux-firmware split, plasma x11 session, the ones in `eos-manual-intervention.interventions` as a *list of topics only*). ~250 lines + 1 file per intervention.
4. **Conflict auto-answer.** Files: `sunshine-update-run` function `preflight_conflicts`, table `usr/share/sunshine/pacman-replaces.tsv` (old, new, since-date) inside the signed set. Run `pacman -Syu --print-format '%n'` then `pacman -Sp` dry run; for each known conflict pass `--ask 4`-style answers or pre-remove the old package with `pacman -Rdd --noconfirm` only when the table says so AND the new package is in the same transaction. Unknown conflict: stop and print the exact pair plus how to report it. Tests: fake pacman stub emitting conflict text; table lookup; unknown pair stops. ~150 lines. No `expect` dependency.
5. **Support upload.** Files: `sunshine-support` new flag `--upload` (and toolbox button). After writing the redacted file: show first 40 lines + total size, ask "send to <host>?", default No; host from `/etc/sunshine/tools.conf` `support_paste_url=` (default: none until the owner picks a service, e.g. a self-hosted paste); POST with `curl --data-binary`, print URL and put it in the clipboard (`wl-copy`/`xclip` if present); never upload without the interactive yes (also not in `--print`). `--forum` prints a ``` fenced short report. Tests: stub curl, check consent, check redaction runs before upload, URL printed. ~60 lines.
6. **i18n.** Files: `usr/share/sunshine/i18n/<lang>.tsv` for es, ca (Valencian), de, fr, pt-BR, pl, it, ru, tr, zh-CN (order by user base), loader already exists (`lib/sunshine/i18n.py`, `ui.sh loc`). Extraction script `tools/i18n-extract.py` (all `loc "..."`/`tr(...)` strings -> template). Draft with a model, **native review before shipping** (Spanish/Catalan/Ukrainian by the owner and Liza); untranslated strings fall back to English. Tests: `test_i18n_complete.py` (every locale parses, no broken `%s` counts, no tab/newline damage, coverage report), run in CI. 1 day for infrastructure + checker, then ~1 h per language.
7. **sunshine-downgrade.** New `sunshine-downgrade PKG [VERSION]`: list versions from `/var/cache/pacman/pkg` (and snapshots-free), else fetch from the Arch Linux Archive (`archive.archlinux.org/packages/<l>/<name>/`) verifying the `.sig` with pacman keyring; snapshot first; offer to add the package to `IgnorePkg` and say how to undo; refuse core boot packages without `--force`. Tests: cache fixture, archive stub, signature failure refuses. ~120 lines. Add completion.
8. **Update notifier v2.** Files: `sunshine-update-check`, `sunshine-update-notifier`. Add: news items filtered to installed packages (days window, same python parser as `arch_news` moved to a lib `lib/sunshine/news.py`, cached 6 h, no network on metered), orphans count, pending `.pacnew`, `reboot-recommended` marker in one notification with actions (Update now / Read news / Later); respect `SystemLockActive` (no check while pacman runs); quiet on low battery. Tests: feed fixture, filter, lock. ~150 lines.
9. **Repair presets.** `sunshine-fix` gains `reset-audio` (reinstall pipewire stack packages, re-enable user units), `reset-snapper` (only with the explicit word, destructive: lists what is deleted), `keyring` (calls `sunshine-keyring-ensure`), `reinstall-native` (`pacman -Qqen | pacman -S -` with space check and snapshot), `fullfix` = mirrors+keyring+databases+reinstall. Each prints what it will do first and requires `--yes` or an interactive "yes". Tests with stub pacman. ~200 lines.
10. **btrfs maintenance.** Ship `sunshine-btrfs-scrub.timer` (monthly, `Persistent=true`, low IO class) and balance (usage filter 5/10, quarterly) in `sunshine-snapshot` package, enabled by `sunshine-snapshots-setup` only on btrfs; doctor check from #2 reports last scrub age and errors. Tests: unit files lint (`systemd-analyze verify` in sandbox), setup idempotent. ~80 lines.
11. **Tuning drop-ins.** `sunshine-performance` profiles gain: `10-oomd-per-slice` (only if systemd-oomd enabled; else earlyoom), `audio-pm` udev, `61-writeback-limits`, `DefaultTimeoutStopSec=15s`, `ntsync` module on kernels that have it, regulatory domain from the timezone country (clean-room, `sunshine-detect-location` exists). Each switch is reversible (`sunshine-performance off` removes only files it wrote, tracked in a manifest) and each value is benchmarked with the existing `bench`; drop any that show no gain. Tests: file set added/removed exactly; no file outside `/etc`. ~120 lines.
12. **scx.** `sunshine-performance scx status|list|set NAME|off`: checks `/sys/kernel/sched_ext` present, `scx-scheds` installed (offer), writes `/etc/default/scx` and enables `scx.service` (units from the package); never on kernels without sched_ext; game launcher can request `scx_lavd`. Tests: stubbed sysfs. ~90 lines.
13. **Secure Boot.** `sunshine-secureboot setup|sign-all|status|undo`: `sbctl create-keys`, `enroll-keys -m` (Microsoft keys always kept by default), sign GRUB/kernels/fwupd, pacman hook re-signs on update, firmware must be in Setup Mode (tool explains how; refuses otherwise), snapshot of the ESP first, `sunshine-bootguard` must pass after; doctor shows state. VM matrix: OVMF with and without Setup Mode, with Windows ESP present. Tests: sbctl stubbed + one real OVMF run documented in `research/`. ~350 lines. Only after the ISO is stable.
14. **Bootloader choice.** Calamares `bootloader.conf` + a packagechooser step (GRUB default; systemd-boot UEFI-only second); `sunshine-boot-repair`, `sunshine-bootguard`, `sunshine-snapshot` and `sunshine-kernel` learn the second loader (entry generation via `kernel-install`/hooks). PORT of the chooser config shape from cachyos-calamares keeps the CachyOS notice. Risky: do **not** ship in the first stable ISO; ship as opt-in after an install matrix passes in VMs. Tests: python tests for entry generation + VM install (UEFI) boot test.
15. **Recovery entry.** Phase 1 (S): `sunshine-rescue` auto-detect polish (zfs/lvm/LUKS-on-LVM paths from cachy-chroot `block_device.rs`, `luks.rs`). Phase 2 (L): small recovery initramfs/kernel pair on the ESP or `/boot` with a GRUB entry "Sunshine recovery" that boots to a text shell running `sunshine-rescue` (spec `160-specs/cachyos-rescue-entry.md` already describes it). Tests: VM boots the entry with a broken root.

## Order proposal for the 20-hour window

Hour 0-4 (parallel, all S): #1, #5, #7, #9, #10, plus #6 infrastructure and es/ca/uk review. Hour 4-12: #2 doctor v2, #3 interventions, #4 conflict answers, #8 notifier. Hour 12-16: #11, #12, completions/man pages, i18n languages. Only if every Sun is stable: #13-#15 (they touch boot and must go through the VM matrix). Codex is a good fit for: writing the `test_*.py` for #1, #5, #7, #8, #10, the i18n checker and translations drafts, and running the matrix; Claude subagents for #2-#4 (they decide update safety).

## Risks found while reading

- `sunshine-reboot-recommended` fires for every updated kernel even when it is not the running one (cachy avoids this): noise trains users to ignore the notice.
- The only language file is `uk.tsv`; Calamares has many languages, so the live installer is localized but every post-install tool prints English for non-Ukrainian users.
- `sunshine-secureboot` is report-only: a user who follows Arch wiki advice to enrol keys by hand has no tool support and no hook to re-sign kernels.
- CachyOS `rate-mirrors` fork carries a **non-commercial** licence text; do not vendor or port it (Sunshine only calls the installed binary).
- Upstream facts can drift: all line numbers are from the shallow clones of 2026-12-23.
