# Sunshine Care Framework: specification (v1 draft)

Owner of this document: the framework ARCHITECT. Interfaces here are decisions; implementers follow them and propose changes by message to the
architect. MUST is binding, SHOULD is a default that needs a stated reason to break. Licence of all code: GPL-3.0-or-later.
Clean-room: no code or text of garuda-health, garuda-update, needrestart, apport, snapper or others is copied; behaviour is designed from public docs.

## 0. Goals and the one rule

Every tool of the family (update, health, doctor, fix, boot-repair, cleanup, drivers, toolsync, snapshots, migration) becomes a client of one
**engine**. The engine implements `Detect -> Plan -> Fix -> Verify -> Record -> Rollback`, with fallbacks at every step and self-repair of the
framework itself.

**The one rule (the bug class we are killing): a tool never assumes something exists.** Libraries, helper commands, units, hooks and data files are
declared, checked in preflight, and if absent are restored by selfheal or replaced by a built-in fallback. A hook never fails a pacman transaction.

## 1. Layers

```
L5  Front ends      sunshine-care (front door), sunshine-update/-health/-doctor/-fix/-boot-repair (thin aliases), GUI (Qt), notifier, tray
L4  API             JSON documents + NDJSON event stream on stdout, or a unix socket (/run/sunshine/care.sock) for GUI/notifier   (section 7)
L3  Engine          python package sunshine_care: planner, runner, ladder executor, verifier, journal, transactions, policy
L2  Content         registries (data): checks, fixes, ladders, hooks, timers, policies   (sections 3, 4, 6)
L1  Primitives      sc_pkg (pacman/cache/mirror), sc_boot, sc_fs, sc_unit, sc_snapshot, sc_net, sc_disk: each primitive has >=2 backends
L0  Bootstrap       bootstrap.sh (POSIX sh, zero deps beyond /bin/sh + coreutils) + embedded fallback payload + selfheal   (section 5)
```

L5 never calls L1 directly; L2 content is data (TOML + small python functions), no hidden state; L0 must work when everything above it is
broken, including python. The engine is invoked as `sunshine-care <verb>`; there is no separate `sunshine-engine` binary.

## 2. Vocabulary (shared with the visual team: the complete status set)

- **Check result** (`result`): `ok`, `issue`, `not-applicable` (always with `reason`), `could-not-run` (always with `error`; never counted healthy).
- **Severity** (issues only): `info`, `low`, `medium`, `high`, `critical`.
- **Step / fix / strategy state** (`state`): `pending`, `running`, `succeeded`, `failed`, `skipped` (with `why`: `needs-yes`, `no-tty`, `not-applicable`,
  `dry-run`, `policy`, `earlier-strategy-worked`, `no-root`, `no-network`, `no-issue`), `verified`, `unverified` (ran, but the check still reports the issue), `manual` (guided steps shown),
  `rolled-back`, `cancelled`, `timed-out`.
- **Run / hero status** (`status`): `idle`, `checking`, `planning`, `working`, `waiting` (lock, user input, network), `success`, `success-with-warnings`,
  `needs-reboot`, `needs-restart` (services), `needs-logout`, `needs-attention` (manual step), `failed`, `rolled-back`, `offline`.
- **Ladder step kinds**: `strategy` (automatic), `alt-source` (same action, other source: mirror, cache, ISO), `escalation` (heavier: reinstall kernel),
  `manual` (guided, exact commands), `external` (needs live ISO or another machine).
- **`blocked_by`**: `lock`, `no-network`, `no-space`, `no-root`, `no-tty`, `live-medium`, `container`, `partial-upgrade-risk`, `battery`, `policy`,
  `user-declined`, `held-package`.
- **Transaction state**: `open`, `committed`, `aborted`, `rolled-back`. **Restore point kinds**: `btrfs`, `rsync` (critical paths on ext4/xfs),
  `config-only` (tar of /etc + package list), `none` (always with a stated reason).

Do not add states without telling the architect: CLI, GUI, notifier and the i18n catalogue key on exactly these strings.

## 3. Check registry (Detect)

One check = an entry in `checks.d/<id>.toml` plus a python function (`sunshine_care.checks.<module>:<fn>`) or a shell snippet. Fields: `id`, `category`,
`name`, `what`, `why`, `applies` (predicate with explanation text), `deep`, `budget_s`, `requires` (commands/files, preflighted), `fix` (fix id or empty), `since`.
The 68 checks of `docs/health-spec.md` keep their ids; the engine reads them. A result carries `evidence[]`, `reasoning` (looked at, value found, rule applied),
`severity`, `cause`, `fix_id`. At most 8 checks in parallel; a check over budget is `could-not-run`.

## 4. Fix registry: ordered strategies and verification

```toml
# fixes.d/boot-kernel-image.toml  (valid TOML: one key per line; the skeleton in sunshine-care/fixes.d/example-demo.toml is linted)
id       = "boot-kernel-image"
fixes    = ["initramfs"]                 # check ids whose issue this repairs
risk     = "medium"                      # none|low|medium|high ; high needs --yes or a typed word
needs    = ["root", "network?"]          # "?" = optional (selects strategies)
snapshot = true                          # open a transaction (restore point) first
verify   = { check = "initramfs", timeout_s = 60 }     # default: re-run the triggering check

[[strategy]]
id   = "mkinitcpio-all"
kind = "strategy"
run  = "sc_boot.rebuild_initramfs"
args = { kernels = "installed" }
undo = "sc_boot.restore_initramfs"

[[strategy]]
id   = "reinstall-kernel-cache"
kind = "alt-source"
run  = "sc_pkg.reinstall"
args = { pkgs = "$KERNELS", source = "cache" }
undo = "none: reinstalling a package is its own undo"

[[strategy]]
id   = "reinstall-kernel-mirror"
kind = "alt-source"
run  = "sc_pkg.reinstall"
args = { source = "mirror" }
when = "net"
undo = "none: reinstalling a package is its own undo"

[[strategy]]
id    = "manual-live-iso"
kind  = "manual"
steps = ["boot.chroot-repair"]           # i18n keys with exact commands
```

**Execution contract (engine MUST):** for each strategy in order: check `when`/`needs`; skip with reason if unmet (recorded); run with timeout and capture
output; on exit 0 run `verify`; `verified` stops the ladder (later strategies are recorded `skipped: earlier-strategy-worked`); `unverified` or `failed`
continues. **The last strategy of every fix MUST be `kind=manual`** (exact commands, why, how to confirm); a fix without one fails registry lint.
A strategy MUST be idempotent and MUST declare `undo` (function, or `none` with a reason) when risk >= medium. Destructive strategies require `--yes` and a
restore point of a kind other than `none`, else they downgrade to `manual`.
**Chaining:** `depends_on` other fix ids (keyring before package reinstall); the planner orders by dependency, then risk, then cost; cycles fail lint.
**Self-heal precondition:** before any ladder, the engine preflights the strategy's `needs` (command present? provider via `pacman -F` or built-in
`providers.toml`; install it if cache/network allow, otherwise pick a strategy that does not need it).
**Direct call:** `sunshine-care fix --id <fix-id>` runs one registry fix with its ladder (shell tools such as the update runner call this on failure).
**Lint:** `sunshine-care lint` (in the pre-publish gate) rejects unknown ids, missing manual rung, missing verify, a command used but not declared in `needs`
or in any package's depends/optdepends, and a sourced file not shipped by a package.

## 5. Selfheal and integrity manifest

### 5.1 Manifest (generated at package build, never hand-written)
`/usr/share/sunshine/integrity/<package>.manifest` (JSON, schema 1): `{package, version, generated, files:[{path, sha256, mode, kind: code|data|hook|unit|config, repair: restore|regenerate|ignore}]}`.
`config` files are compared against the packaged default for reporting only; they are never overwritten without a backup (`.sunshine-save`). Generated by
`tools/make-manifest.sh` from each package's `package()`; the gate fails if a Sunshine package ships none. The framework's own manifest hash is in
`/usr/share/sunshine/integrity/ROOT.sha256`; trust anchors in pacman's package database (`pacman -Qkk`) and package signatures.

### 5.2 Restore sources, in this order (backends of `sc_pkg.restore_file`)
1. pacman cache (`/var/cache/pacman/pkg/<pkg>-<ver>*`): extract the single member, check sha256 against the manifest.
2. `pacman -Sw` / `-S --needed` of the owner package (online, signed).
3. Fallback payload `/usr/share/sunshine/fallback/framework.tar.zst` (minimal: bootstrap, selfheal, lint, offline health core, en i18n; hash in ROOT.sha256).
4. Second copy `/var/lib/sunshine/fallback/framework.tar.zst` (written by the post hook; survives damage to `/usr/share`); third copy on the ESP (`<esp>/sunshine/fallback.tar.zst`) when >=16 MiB are free.
5. Sunshine channel (`[sunshine]`, URL from `/etc/sunshine/channels.conf`; signed tools release via `sunshine-toolsync`).
6. Offline payload (ISO `/run/archiso/bootmnt/sunshine/payload/`, or `SUNSHINE_PAYLOAD`).
7. Manual: print exact commands (`sunshine-selfheal manual`).
A restored file is accepted only when its sha256 matches the manifest. Each attempt is journaled.

### 5.3 Commands
`sunshine-selfheal verify [--json] [--full]` (read only; fast stat check by default), `repair [--only PKG] [--dry-run]`, `manifest PKG`, `status`,
`refresh-fallback`, `manual`. Exit codes: 0 clean, 1 problems (verify) / still broken (repair), 2 usage, 3 could not verify. `verify` and `repair` work with
`sha256sum` + `tar` alone, no python.

### 5.4 Bootstrap contract (L0)
`/usr/lib/sunshine/bootstrap.sh`, POSIX sh, sourced as the first line of every shell tool and called by the python launcher. It provides
`sc_need LIB` and `sc_require CMD [package]`; when a library path is missing it calls `sunshine-selfheal repair --only <owner>` and retries; when selfheal
itself is missing it runs the **embedded repair** (self-contained function: extract the fallback payload copy 3, 4 or ISO with `bsdtar`/`tar --zstd`,
verify against the in-script hash list); if all fails it prints, with `printf` only, what is missing, the provider package and exact recovery commands,
and exits 4. A tool never prints "No such file or directory" from a failed `source`. Bootstrap stays under 150 lines, shellcheck-clean, with its own test
(QA deletes every library in a container and runs each tool). `sunshine-care self-test` reports bootstrap, manifest and fallback availability.
Shell tools that cannot yet depend on sunshine-care carry the same function as a 20-line inline stub.

### 5.5 Preflight (every tool, every run)
Declared per tool in `/usr/share/sunshine/tools.d/<tool>.toml`: `requires.commands|files|units`, `min_versions` (minimum-or-higher, detected, never pinned),
`works_offline`. The result is a `preflight` event. A missing optional command degrades the feature and says so; a missing required one triggers
selfheal/installation, then alternatives, then a clear stop naming the provider package.

## 6. Fallback ladders (minimum rungs; REPAIR and UPDATE own the content)

| domain | ladder |
|---|---|
| package corruption / missing files | reinstall from cache -> from mirror -> from second mirror -> from Sunshine channel -> from offline payload -> rebuild sync db -> manual |
| pacman db / lock | wait for holder (timeout) -> if holder gone and `db.lck` stale remove it -> restore `/var/lib/pacman/local` from restore point -> manual `pacman -Dk` guide |
| keyring | refresh -> `--init --populate` -> keyring package from cache -> keyring tarball in fallback payload -> ISO payload -> manual (relaxing `SigLevel` is never automatic) |
| mirrors | rank (reflector, else built-in ping rank) -> bundled static list -> Sunshine mirror -> cache-only/offline |
| partial upgrade | complete `-Syu` -> hold offending packages -> downgrade the newer ones from cache -> restore point -> manual |
| boot: kernel / initramfs | `mkinitcpio -P` -> reinstall kernel (cache) -> reinstall (mirror) -> another installed kernel as default -> regenerate loader config -> grub-install (+ ESP fallback path) -> chroot repair from live ISO (manual) |
| boot: update never booted | bootguard rollback (btrfs) -> previous kernel entry -> fallback initramfs entry -> repair-mode entry -> live ISO |
| disk full | `paccache` keep 2 -> journal vacuum -> orphans (confirm) -> user caches (confirm) -> old snapshots (confirm) -> manual top consumers |
| failing services | restart -> reset-failed + restart -> dependency units -> reinstall owner package -> disable (confirm) -> manual |
| restart needed | safe-list service restart -> `daemon-reexec` -> reboot recommendation (notify) |
| network (for updates) | NetworkManager restart -> DNS stub restore -> alternate resolver -> offline mode (cache/payload/bundle) |
| framework itself | selfheal order of 5.2, then bootstrap embedded repair, then manual |
| filesystem | read-only checks -> scrub/online repair -> schedule offline fsck at next boot -> rescue entry (manual) |

The CLI shows a ladder as a list ("1 failed -> 2 failed -> 3 verified").

## 7. JSON API between engine and front ends

Transports with identical documents: (a) CLI `--json` (final document) or `--events` (NDJSON, one event per line, flushed); (b) unix socket
`/run/sunshine/care.sock` (socket-activated `sunshine-care-daemon`, exits when idle; only GUI/notifier use it, the CLI never requires it).
Every document has `"schema": 1`. Consumers ignore unknown fields; producers only add fields within a schema version.

### 7.1 Verbs
`status`, `check [--deep] [--only ids]`, `plan`, `fix [ids | --id FIX] [--dry-run] [--yes]`, `update [--check|--plan|--apply|--offline BUNDLE]`, `verify`,
`rollback [TXN]`, `restore-points list|create|delete` (alias `restore`), `selfheal verify|repair`, `history [--last N]`, `explain ID`, `report [--share]`,
`reset-defaults [--keep-data]`, `lint`, `self-test`, `automation list|on|off ID`.
Exit codes (all verbs): 0 ok, 1 issues remain, 2 usage/refused, 3 could not verify, 4 framework damaged (guided), 5 needs reboot/attention (nothing broken),
6 blocked (`blocked_by` set), 130 interrupted.

### 7.2 Events (NDJSON). Common fields: `schema`, `ts` (RFC3339), `run` (uuid), `seq`, `type`.
| type | fields |
|---|---|
| `run.start` | `verb`, `argv`, `dry_run`, `root`, `lang` |
| `preflight` | `items:[{need, kind: command/file/unit/package, ok, provider, action: none/restored/installed/degraded}]` |
| `status` | `status` (section 2), `hero_text_key`, `progress:{done,total,eta_s}` |
| `check.start`, `check.result` | `id`, `name`, `result`, `severity`, `reasoning`, `evidence[]`, `reason`, `fix_id`, `duration_s` |
| `plan` | `steps:[{fix_id, risk, needs, strategies:[ids], reboot, est_s}]`, `restore_point:{kind, will_create}` |
| `txn` | `id`, `state`, `restore_point:{kind, id, path}` |
| `fix.start` | `fix_id`, `check_ids`, `strategies:[ids]` |
| `strategy` | `fix_id`, `strategy`, `kind`, `n`, `of`, `state`, `exit`, `stderr_tail`, `skipped_why`, `duration_s` |
| `verify` | `fix_id`, `check`, `result`, `state` (`verified`/`unverified`) |
| `fix.skipped` | `fix_id`, `why` (`no-issue`: every check of the fix already reports ok; the fix is `skipped`, never counted as fixed) |
| `plan.rung` | `fix_id`, `strategy`, `plan:[[argv...]]` (dry-run only: what the rung would run; a rung that returns a plan MUST change nothing when `ctx.dry_run` is true) |
| `ladder` | `fix_id`, `outcome:[{strategy, state}]` (summary after the last rung) |
| `manual` | `fix_id`, `title_key`, `steps:[{text_key, command, why, confirm_by}]` |
| `update.stage` | `stage` (`preflight trust mirrors news snapshot download install migrations foreign verify restart-check health`), `state`, `pkgs_done`, `pkgs_total`, `bytes`, `eta_s`, `duration_s` |
| `notice` | `level` (`info`/`warn`/`error`), `text_key`, `args` |
| `question` | `id`, `text_key`, `default`, `timeout_s`; answer: stdin line `{"answer":{"id":..,"value":..}}` or socket call; `--yes` takes defaults |
| `restart` | `services:[{unit, reason}]`, `reboot:{needed, reason, kernel_running, kernel_installed}`, `logout:bool` |
| `run.end` | `status`, `exit`, `counts:{ok,issue,not_applicable,could_not_run,fixed,failed,manual}`, `duration_s`, `timings:[{stage, seconds}]`, `journal_id` |

User-visible text travels as i18n **keys** plus `args`; producers MAY add English `text`. Durations use a monotonic clock started at stage start; waiting for
input pauses the clock (`waiting`). A duration over 24 h is an error and is written as `null`: this is the fix of the "34228s" bug class.

Rung entry points (python): a strategy `run = "module:name"` is called as `module.care_rung(name, args, ctx) -> (ok, info)` (`info`: `error`, `exit`, `plan`); verification uses `module.care_check_runner(ctx) -> (check_id -> bool)`; per-check rows come from `module.care_checks(ids, ctx)`. `fix` counts: `fixed`, `failed`, `manual`, `not_needed`.

### 7.3 Final document (`--json`)
`{schema, run, verb, status, exit, counts, checks:[...], fixes:[{fix_id, state, ladder:[{strategy, kind, state, error, seconds}], before, after, manual:[command]}], transaction, restart, reboot, timings, journal_id}`.
`status` returns the cached last result (`/var/lib/sunshine/care/last.json`) in <50 ms with no daemon: the notifier, tray and Welcome tiles read it.
Compatibility: `sunshine-health --json` keeps schema 1 of docs/health-spec.md as a projection; `sunshine-doctor --json` keeps v2.

## 8. Journal, transactions, rollback
- Journal: `/var/lib/sunshine/care/journal/<run>.jsonl` (the event stream as written), retention 90 days / 50 MB, rotated by the weekly timer. Shell code that
  runs before the engine exists (the legacy update runner) appends the same event shape (`run`, `ts`, `type`, `stage`, `state`, `exit`, `duration_s`) to that
  directory, so one reader serves both. Reports for sharing (`report --share`) redact user names, hostnames, IPs, MACs, serials.
- Each fix stores `before` and `after` check results and a package-version diff; `history` shows them.
- Transaction = restore point + journal id, opened by the first strategy with `snapshot=true`. Restore point backends in order: snapper/btrfs (`sunshine-snapshot`) ->
  direct btrfs snapshot -> `rsync` of `/etc`, `/boot`, `/var/lib/pacman/local` + package list -> `config-only` tar. `rollback [TXN]`: btrfs: switch subvolume/boot entry;
  others: restore saved paths and reinstall versions from cache; rollback is itself laddered and verifies that `/boot` and installed kernels match afterwards.
- Boot guard: `update apply` arms `sunshine-bootguard` before touching packages and the boot-ok unit confirms the first good boot (existing tool; the engine only calls it).
- Reset to Sun defaults (`reset-defaults`): reinstall Sunshine-owned packages, restore packaged configs (user edits saved to `~/.local/state/sunshine/saved-configs/`), re-run first-boot integration; never touches user data.

## 9. Update engine contract (UPDATE implements)
Stages: `preflight` (lock waiting with holder names and timeout, clock, space, battery, selfheal verify) -> `trust` (keyring, repo key) -> `mirrors` (failover per section 6) ->
`news` (Arch news needing manual action blocks, typed override) -> `snapshot` -> `download` (`-Sw` first, resumable, so a network failure never leaves a half-installed system) ->
`install` (`-Syu` only; partial-upgrade protection; held packages; conflict helper) -> `migrations` -> `foreign` (AUR, flatpak, optional) ->
`verify` (kernel + initramfs match, boot entries, `pacman -Qkk` of touched packages) -> `restart-check` -> `health` (quick).
Resume: `/var/lib/sunshine/care/update.state` (JSON: stage, package list, txn id) is read first on the next run; an interrupted `install` is verified (`pacman -Dk`, `-Qkk`) and continued.
Unattended policy: no kernel/bootloader/driver majors, snapshot first, bootguard armed, never on battery or metered links, never when `high` issues exist.
Offline bundle: `sunshine-update --make-bundle DIR` and `--offline DIR` (local repo, signatures verified). Until the engine runs the stages, `sunshine-update-run`
keeps working: it may source a shell helper library (`update-lib.sh`) with an inline fallback when it is missing, writes the journal events of section 8 and
state to `update.state`, and on a stage failure calls `sunshine-care fix --id <fix>` when the engine exists, else its own inline ladder.

## 10. Hooks, timers, switches
Units and hooks are generated from `/usr/share/sunshine/automation.d/*.toml` by `sunshine-care automation install` (idempotent; the package `.install` calls it);
each has a switch in `/etc/sunshine/care.conf` (`[automation] <id> = on|off`).

**Hook rules (binding):** hooks run `/usr/lib/sunshine/hook-run ID -- command`, which (a) loads bootstrap, (b) enforces a timeout (default 20 s, pre-transaction 60 s),
(c) turns every failure or missing file into a journal event and a `/run/sunshine/hook-failures` marker and exits 0 unless the hook is declared `abort_on_fail=true`
(only `partial-upgrade-guard`, and `pre-snapshot` in strict policy), (d) never reads stdin, (e) skips with `SUNSHINE_NO_HOOKS=1` or in a chroot/container without systemd.

**Where hooks act (binding): only on a Sunshine system.** `sunshine-base` can sit on a plain Arch system as a dependency, so installing it changes nothing there. The one marker is
`/var/lib/sunshine/flavor` (the sun; written by both installers, by `sunshine-flavor`, and by `sunshine-identity apply`, which is what `sunshine-converge --convert` runs); the live medium counts
through `/run/archiso`. Gate: `hook-run` checks it for every hook and unit it starts (also `--core`); a hook that does not use `hook-run` starts `/usr/lib/sunshine/if-sunshine CMD...`; grub.d scripts and
the palette autostart carry the same one-line check. System-wide behaviour that a plain file drop would change (SDDM theme and session list, systemd watchdog) is not shipped into `/etc`: the package carries templates in
`/usr/share/sunshine/adopt/` (same tree as `/`) and `sunshine-identity apply` installs them, on adoption and (by the identity hook) on every `sunshine-base` update. Systems installed before the marker existed
are adopted by the package's upgrade scriptlet and by migration `0026` when their os-release says `ID=sunshineos`.

| id | pacman hook | does |
|---|---|---|
| `pre-snapshot` | PreTransaction | restore point (txn); skipped if the update engine already made one |
| `partial-upgrade-guard` | PreTransaction | refuses `-Sy <pkg>` partial upgrades of core libraries (existing pacman-guard logic moves here), override by env |
| `kernel-keep` | PreTransaction on linux* | keeps the old kernel + modules copy so modules of the running kernel survive until reboot |
| `post-state` | PostTransaction | `last-transaction.json` (packages, versions, time) |
| `post-initramfs-verify` | PostTransaction on kernel, mkinitcpio, nvidia, microcode | image exists, non-empty, matches kernel; else runs the `initramfs` ladder |
| `post-restart-check` | PostTransaction | services using replaced libraries and reboot-required (kernel, systemd, glibc, microcode) into `restart.json` |
| `post-health-partial` | PostTransaction | quick subset (db, keyring, kernel, space) into `last.json`; keeps `partial_upgrade` state as today |
| `post-selfheal` | PostTransaction on Sunshine packages | verify manifests of touched packages, refresh fallback payload |
| `post-boot-entry` | PostTransaction on kernels, grub | regenerate loader config only if entries changed |

| unit | schedule | does |
|---|---|---|
| `sunshine-care-light.timer` | daily, `RandomizedDelaySec=1h`, `Persistent=true`, on AC | light check into `last.json`, notification on issues |
| `sunshine-care-deep.timer` | weekly | deep checks (scrub schedule, SMART, `pacman -Qkk`), full selfheal verify, journal rotation |
| `sunshine-care-selfheal.path` + `.service` | PathChanged on `/usr/lib/sunshine*`, `/usr/share/sunshine`; and at boot | selfheal verify; repair when `auto_selfheal=on` (default on) |
| `sunshine-care-boot.service` | every boot, after local-fs, before display-manager, 30 s limit | boot guard: if the last update never booted, run the boot ladder; records failed units; `sunshine-care-boot-ok.service` writes `boot-ok` at graphical target |
| `sunshine-care-updates.timer` (user) | 6-hourly | `sunshine-care update --check --json` cached for the notifier |
| `sunshine-care-notify.path/.service` (user) | on change of `last.json` | desktop notification (D-Bus), action opens the GUI |
| `sunshine-care-restart.service` | on change of `restart.json` | safe-list services restarted when `restart_policy=auto`, others asked via notifier; display manager, logind and dbus only ever with a reboot recommendation |
| `sunshine-care-fsck.service` | boot, when the `fsck-scheduled` flag is set | consumes the scheduled filesystem check |

Notification policy (`care.conf [notify]`): `level=issues|updates|all|off`, quiet hours, at most one notification per kind per 6 h, no network calls.

## 11. File and package layout
New package `sunshine-care` (own repo `tak0dan/sunshine-care`, `arch=('any')`, depends only on `bash python coreutils pacman util-linux`; the rest is optdepends or detected).
It owns the engine and registries. `sunshine-health` keeps its checks and CLI (its `sunshine_health` package is the check backend until checks move to `checks.d`);
`sunshine-update` keeps the wrapper and Evolution Engine as the trust/state back end; `sunshine-base` keeps the Sunshine tools, which source `bootstrap.sh`.

```
/usr/bin/sunshine-care                     front door: sh -> bootstrap -> python (verbs of 7.1)
/usr/bin/sunshine-selfheal                 sh only for verify and tarball repair
/usr/bin/sunshine-update|-health|-doctor|-fix|-boot-repair   aliases of `sunshine-care <verb>`; old flags kept (compat table in 12)
/usr/lib/sunshine/bootstrap.sh, hook-run
/usr/lib/sunshine-care/sunshine_care/      engine, api, journal, txn, selfheal, primitives sc_*, checks/, fixes/
/usr/share/sunshine/{checks.d,fixes.d,ladders.d,tools.d,automation.d,providers.toml}
/usr/share/sunshine/integrity/*.manifest, ROOT.sha256
/usr/share/sunshine/fallback/framework.tar.zst
/usr/share/sunshine/i18n/{en,uk,es,fr}.tsv  existing keys plus the care.* namespace (UX/L10N owns)
/usr/lib/systemd/{system,user}/sunshine-care-*
/usr/share/libalpm/hooks/NN-sunshine-care-*.hook   (05-09 pre, 90-99 post)
/etc/sunshine/care.conf
/var/lib/sunshine/care/{last.json, update.state, restart.json, boot-ok, journal/}
/var/lib/sunshine/fallback/framework.tar.zst
/run/sunshine/{care.sock, hook-failures}
```
The GUI is its own package `sunshine-care-gui` (VIS-GUI) and talks only to the API. `sunshine-update-gui` keeps working until ported.

## 12. Migration path from the current tools
Each step leaves the system working and ships with tests and a compatibility shim.
1. **Stop the bleeding (RELEASE shrimp, in progress):** stage `common.sh`/`ui.sh`, ship `sunshine-boot-rebuild`, fix timing, gate "no tool calls an unshipped command or sources an unshipped file". Do not duplicate.
2. **Bootstrap, selfheal, manifests (AUTOMATION):** `bootstrap.sh`, `sunshine-selfheal`, `tools/make-manifest.sh`, fallback payload. Shell tools replace `. $(dirname $0)/../lib/sunshine/common.sh` by bootstrap + `sc_need common.sh`; `common.sh` keeps its API (`sec ok bad loc t sun_*`).
3. **Engine skeleton + API (ARCHITECT/UPDATE/REPAIR):** `sunshine_care` runs the existing 68 checks through an adapter and emits the events; `sunshine-health`/`doctor` become front ends with identical output; new `sunshine-care status|check|history`.
4. **Fix registry (REPAIR):** the `sunshine-health --fix` actions and `sunshine-fix` presets move to `fixes.d` with >=2 strategies and a manual last rung; `sunshine-doctor --fix` becomes `sunshine-care fix`. `sunshine-boot-rebuild` stays shipped as a command and as strategies.
5. **Update engine (UPDATE):** stages become `update.stage` events; the shell runner stays as legacy fallback for one release (`SUNSHINE_UPDATE_ENGINE=legacy`).
6. **Hooks and timers (AUTOMATION):** generated from `automation.d`; existing hooks (`00-readonly-open`, `60-bootguard`, `92-reboot-recommended`, `97-health-partial`, `98-sync`, `99-readonly-close`) are wrapped by `hook-run` and keep working without the engine.
7. **Front ends (UX/L10N, VIS):** CLI via `sunshine_ui.py` consuming events; GUI and notifier consume `last.json` and the socket.
8. **Retire:** legacy entry points removed one release after the engine is the only implementation.

Compat: `sunshine-health --check|--fix|--json|--only|--skip|--deep|list|run|explain` map to `sunshine-care check|fix|...` with exit codes 0/1/2/3/130 (4/5/6 only for new verbs);
`sunshine-update` flags `--check --plan --apply --verify --repair --history --yes --window` unchanged; `sunshine-doctor [--fix] [fs]` unchanged.

## 13. Cross-cutting rules
- Offline first: every verb states whether it needs network and degrades to cache/payload; `--offline` forces it.
- No telemetry; reports are local files.
- Privilege: the engine is the only privileged code; front ends elevate once via sudo/pkexec; the GUI never runs shell as root.
- Environment (live, container, chroot, WSL) is detected once (`env.kind`); checks and fixes declare `applies`.
- Performance: `status` <50 ms; light check <10 s warm; no busy loops.
- Tests: every registry entry has a fixture test; QA fault injection covers the brief's list; the gate runs `lint`, `shellcheck`, the command/source gate, manifest generation and compat tests.
- Style: output through `sunshine_ui`/`ui.sh` only; strings through i18n keys `care.<area>.<id>`; en/uk/es/fr complete before release.

### 13a. Honest reports (binding)
Every report and final document ends with a "Not fixed / not checked" block: unresolved issues, `not-applicable` checks with their reason, `could-not-run` checks, and the limits of the
tool (repair is best effort). "All good" is never printed while anything is `could-not-run`. A fix that ran from a weaker source (cache older than the repo, offline) says so. Disk repair order
is volume, then container, then device; when SMART reports failure the status is `needs-attention` with action "back up now and replace", never a repair. Boot guard: recover after 2 failed
boots; a power loss is not a failed boot (the flag is set only after the loader started the kernel and cleared at the graphical target; an unclean shutdown flag alone does not count).
Restart modes (needrestart-style): `list` (default without a tty), `interactive`, `auto` (`restart_policy` in care.conf).

### 13b. Backlog (not yet specified in detail; owners decide with the architect)
ext4/xfs restore points with a visible retention rule (hourly 24 h, daily 30 d, weekly after; oldest deleted only when the disk is full); on-disk rescue entry on every install able to fetch the repair set;
offline apply at boot via `system-update.target` (trigger symlink removed early to prevent reboot loops, `FailureAction=reboot`, snapshot first and revert on failure, hooked in by a `.wants/` symlink);
opt-in signed fix feed from the Sunshine channel, no telemetry; local crash summary (coredump), never uploaded; refresh install keeping `/home`; disk "replace this disk" verdict. Gap 10 (signed fix feed) is a **proposal only**: it needs the owner's decision and is not to be built. Parity matrix: `docs/FRAMEWORK-PARITY.md`.

## 14. Status (2026-12-24, checked against main)
Merged in SunshineOS: design system v2 (#3), update engine ladders (#4, #12), first-aid timeline library (#5), health 2.1.0 with fix ladders (#6), visual QA (#7), CLI UI v2 (#8), UX words (#9), fault-injection harness (#10), Qt care windows (#11), selfheal, bootstrap, hook-run, generated hooks and timers (#14), QA ratchet updates (#15, #16), bootstrap through `sc_need` (#17).
Engine: tak0dan/sunshine-care 0.1.0 (tag `v0.1.0`) has the engine skeleton, the `module:name` resolver, the care_ui wiring and the front door (`check`, `update`, `restore`, `selfheal`, `status`, `report`, `self-test`); `pkgs/sunshine-care` packages it and `sunshine-base` depends on it. Both are published since 2026-12-25 (`repo-2026d`, sunshine-care 0.1.0; installed systems get them with `sunshine-update`); the 13.4.8.1.18 ISO does not carry them.
Decisions: unattended policy lives in `/etc/sunshine/care.conf` section `[update]`; `update.conf` is read as a fallback only. The boot-attempt counter is owned by AUTOMATION (`sunshine-bootguard` state in the GRUB environment block); REPAIR and the engine read it, never write it.

| area | state |
|---|---|
| spec v1 | published |
| engine (events, lint, ladder, resolver, care_ui wiring) and front door | merged in sunshine-care 0.1.0; no engine-native `plan`, `verify`, `history`; the real repair ladders live in `sunshine-health` |
| parity matrix + gap list | merged (gap 10, the signed fix feed, is a proposal only) |
| update engine | merged |
| health/doctor/fix registry | merged (`sunshine-health` 2.1.0) |
| selfheal, bootstrap, hooks, timers | merged; not yet: `kernel-keep`, `post-initramfs-verify`, `post-boot-entry`, user notification units, the Sunshine-channel restore source (see FRAMEWORK-AUTOMATION) |
| fault-injection harness, gate | merged; scenarios that need a VM are not covered (see FRAMEWORK-TESTS) |
| UX/strings/docs | merged |
| visual design, CLI, GUI, QA | merged |
| published | the tools and packages above went to `repo-2026d` and `tools-2026d` on 2026-12-25 (installed systems via `sunshine-update`); the ISO that carries them is not published yet (13.4.8.1.18 does not) |
