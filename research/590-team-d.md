# 590 - Team D (core tools): report, 2026-12-23

Branch `team-d/tools` (13 commits on top of origin/main d1902911), worktree `senior/wt-team-d`. **Not pushed**: `git push` hangs on the
credential helper (`gh auth git-credential` blocks on the keyring in this sandbox). The planner pushes it:
`git fetch /home/tak_0/Projects/sunshine-elephant/senior/wt-team-d team-d/tools && git push origin FETCH_HEAD:main` (fast-forward, rebased on d1902911).

Upstream code was not cloned this time: the audit (540) already names the functions, every port here is clean-room (no GPL text copied),
so no Garuda/Endeavour/Cachy copyright lines were needed. `sunshine-health` (existing, derived from garuda-health) keeps its NOTICE.

## What was found before writing (changes the audit)

- **#2 and #10 were half done.** `pkgs/sunshine-health` (Python port of garuda-health: 38 checks, CRITICAL/HIGH/LOW/INFO, `--json`, per-fix consent,
  `btrfs_timers`, `check_cpu_temperature`, `check_ram`, `kernels_in_boot`, `efi`, `initramfs_success`, `packagekit`...) is already called by
  `sunshine-doctor`. The audit only grepped `sunshine-tools`. The real gaps were: doctor itself had no severity/JSON, nothing ran it before an update,
  and the btrfs timers needed the `btrfsmaintenance` package that nothing installs by default.
- `sunshine-toolsync` already delivers `usr/share/sunshine/**` signed (manifest signature + per-file sha256, no downgrade replay), so #3 needed no new
  signing code, only the file format, a verifying runner and the publish list.

## Done (all with tests; 1057 passed in the full suite)

| # | What | Files |
|---|---|---|
| 1 | Reboot notice only when it matters: another installed kernel, kernel headers/docs, NVIDIA packages with no loaded `nvidia` module are ignored; running kernel replaced (its `/usr/lib/modules/$(uname -r)` is gone) counts; the notification is backgrounded with 2 s timeouts so pacman never waits. Unit names from `sunshine-services` still pass through. | `sunshine-reboot-recommended`, `test_reboot_recommended.py` (6) |
| 2 | Doctor v2: every finding has a severity (info/low/high; critical comes from sunshine-health), `--json` (schema 1: status, counts, issues[]), `--before-update` (prints high+critical, exit 3 only on critical, skips the "outdated" check), the updater runs it before anything else (`SUNSHINE_SKIP_DOCTOR=1` overrides). | `profile/airootfs/usr/local/bin/sunshine-doctor`, `sunshine-update-run`, `test_doctor_report.py` (5) |
| 3 | `sunshine-interventions run|list [--dry-run]`: files `interventions.d/YYYYMMDD-slug.sh` with `# id/title/news/applies` header and `check()`/`apply()`; runs only when the signed manifest of the installed tools release lists the file with the same sha256 (or a package owns it); conditions `arch=`, `pkg=NAME[<>=VER]`, unknown condition fails closed; restore point first; failure stops the update with file name + news link and is not recorded; state `/var/lib/sunshine/interventions/done`. **Content is empty** (README + format only). `publish-tools.sh` now includes `interventions.d/*.sh` and `pacman-replaces.tsv`. | `sunshine-interventions`, `interventions.d/README`, `tools/publish-tools.sh`, `test_interventions.py` (11) |
| 4 | `sunshine-conflicts`: `pacman -Su --print --noconfirm` look-ahead, parses `:: A and B are in conflict`, answers only pairs in the signed `pacman-replaces.tsv` (old must be installed) with `--ask 4` (pacman removes the old package inside the transaction; no `expect`, no `-Rdd`). Unknown pair: updater stops without a terminal, with a terminal prints the pair and lets pacman ask. Table is empty. Checked once against the real pacman on this host (no conflict, exit 0); the conflict text is from pacman's documented format, **not yet seen in a VM**. | `sunshine-conflicts`, `pacman-replaces.tsv`, `sunshine-update-run` (`run_update`), `test_conflicts.py` (8) |
| 5 | `sunshine-support --forum` (fenced block, clipboard if `wl-copy`/`xclip`) and `--upload` (preview of the first 40 lines + size, typed `y` from the tty, https only, host from `support_paste_url=` in tools.conf, empty by default, redaction run again right before sending, link printed and copied). `--print` never uploads. The strong redaction is untouched. | `sunshine-support`, `tools.conf`, `test_support_upload.py` (7) |
| 7 | `sunshine-downgrade PKG [VER] [--yes --force --ignore]`: cache first (name match is exact: `foo` is not `foo-bar`), then the Arch Linux Archive; archive files need a `.sig` that passes `pacman-key --verify` or nothing is installed; restore point first; boot-critical packages need `--force`; `--ignore` adds to `IgnorePkg` once. | `sunshine-downgrade`, `test_downgrade.py` (10) |
| 9 | `sunshine-fix keyring | reset-audio | reinstall-native | fullfix | reset-snapper`: plan printed first, `--yes` or typed `yes`; `reset-snapper` needs `--yes-delete-snapshots` or the typed word `reset-snapper` and refuses when booted from a restore point; `reinstall-native` checks free space and makes a restore point first (stops if it fails); `reset-audio` moves state aside instead of deleting. | `sunshine-fix`, `test_fix_presets.py` (10) |
| 10 | `sunshine-btrfs-balance.{service,timer}` (quarterly, `-dusage=10 -musage=5`, idle IO, `ExecCondition` btrfs only; `systemd-analyze verify` clean). Doctor `check_btrfs_maintenance`: scrub timer (btrfs-progs `btrfs-scrub@-` or btrfsmaintenance) + balance timer on, last scrub age (>60 days warns), scrub errors (high), `--fix` enables the timers. `sunshine-health`'s `btrfs_timers` now accepts the native units and no longer asks for a defrag timer (defrag unshares snapshot extents). | units, doctor, `checks.py`, `test_btrfs_maintenance.py` (6), health test |
| 11 | Only one drop-in added: Wi-Fi regulatory domain from the time zone (`options cfg80211 ieee80211_regdom=ES`, own file, skipped when `/etc/conf.d/wireless-regdom` sets one, removed by `off`). The rest of the audit list already existed in `sunshine-performance` (ntsync, writeback limits, timeouts, NOFILE, NTP, zram udev). Not added, on purpose: oomd per slice (earlyoom already runs; two OOM killers fight), audio power-save off (costs laptop battery, no measurement), DNS (privacy choice). **No benchmark was run** (no VM time), so no new value is claimed as faster. | `sunshine-performance`, `test_performance_profile.py` (+4) |

## Versions to publish (planner signs/publishes; nothing was published)

- `sunshine-base` 0.9-89 -> **0.9-90** (stage-base.sh now stages `downgrade interventions conflicts` and the two data files)
- `sunshine-health` 1.0.0-7 -> **1.0.0-8**
- **A new signed tools release** (`tools/publish-tools.sh`) is what delivers all of the above to installed systems (reboot, doctor, fix, support, update-run, performance, new tools, balance units are in base only).

## Not done / open

- No VM test of the updater path (`sunshine-update` with the doctor, interventions and conflicts steps) - `bash -n` and unit tests with stubs only. A VM run needs the ISO from these commits.
- Codex was tried for `sunshine-downgrade` (headless `codex exec`): it read the repo and stopped twice without writing anything, so I wrote it myself. No Codex output is in the branch.
- Tests for conflicts and the regdom drop-in were written together with the code, not watched failing first; the others failed first.
- `test/test_visuals.py::PerUser::test_manifest_matches_the_shipped_logos_and_the_branding` fails in the full suite on this branch; the branch touches no logo/branding file (the failure is a logo colour mismatch), so I believe it predates this work, but I did not run main to prove it.
- Missing from the audit's list and not in my items: completions/man pages, interventions seed content (empty by order), `sunshine-doctor` translations (strings go through `loc` and fall back to English).
- `reinstall-native` estimates the download as half the installed size; it is a guard, not an exact check.
