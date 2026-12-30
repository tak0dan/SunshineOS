# Hooks: the plan for a system that is hard to break and easy to use (audit and design, phase 1)

Owner request (2026-12-30): "a HUGE update on hooks. They have to make the system incredibly sane and almost unbreakable, while also easy to use."
This file is the audit and the design. It builds on what exists (Care framework, `hook-run`, `sunshine-selfheal`, `sunshine-snapshot`, `sunshine-bootguard`,
`care.conf`): see FRAMEWORK-SPEC.md sections 5 and 10 and FRAMEWORK-AUTOMATION.md. **No new framework is proposed.** Nothing here is implemented yet.

## 1. Inventory

Facts below were read from the repository (profile hooks, `automation.d/framework.toml`, `pkgs/`) and from an installed host (read-only).
"hook-run" = goes through `/usr/lib/sunshine/hook-run` (timeout, journal, `/run/sunshine/hook-failures`, always exit 0, kill switch in `care.conf [automation]`).

### 1.1 pacman (alpm) hooks of sunshine-base

| phase | hook | does | hook-run | may abort |
|---|---|---|---|---|
| pre | 00-readonly-open | opens `/usr` (read-only /usr mode) | yes (`--core`) | no |
| pre | 00-snapshot-reject | refuses a transaction running inside a restore point | no (`sunshine-pacman-guard`) | **yes** |
| pre | 01-snapshot-pre | restore point before the transaction (snapper/timeshift/..., `snapshots.conf`) | no | **yes** |
| pre | 05-care-partial-upgrade-guard | warns when the transaction leaves packages out of date | yes (builtin) | no (abort mode "not here yet") |
| pre | 10-modules-pre | saves the running kernel's modules | no (plain sh) | no |
| pre | 60-bootguard | `sunshine-bootguard arm`: keeps a copy of the working system (UEFI+btrfs only) | yes | no |
| post | 10-modules-post | restores the running kernel's modules after a kernel upgrade | no | no |
| post | 90-care-post-state, 91-care-post-restart-check | records the transaction, reboot/services-to-restart list | yes (builtin) | no |
| post | 90-crypto | revalidates the crypto profile against new libraries | no | no |
| post | 90-grub-refresh | matches the GRUB EFI image to the new GRUB | no (`sunshine-pacman-guard`) | no |
| post | 90-identity, 91-repo, 90-nixos-grub, 92-reboot-recommended, 93-nvidia-initramfs, 94-migrate, 94-secureboot, 95-sessions, 96-visuals, 96-wallpapers, 98-state, 99-bootmodes, 99-dual-grub, 99-readonly-close | identity, `[sunshine]` repo ensure, NixOS entry, reboot hint, NVIDIA initramfs, migrations, signing, session list, visuals, wallpapers, update state, boot menu, BIOS+UEFI GRUB, `/usr` read-only again | yes (since PR #26 for the first eight that were bare) | no |
| post | 93-care-post-selfheal | `sunshine-selfheal repair` (final state) | yes | no |
| post | 96-wrappers, 97-handoff, 97-health-partial, 98-sync, 99-snapshot-post, zz-report | wrapper migration (queued), hand components to mainstream packages, partial-upgrade record, `sync`, post restore point, dependency/pacnew report | **no** | no |

Not behind `hook-run` today: 00-snapshot-reject, 01-snapshot-pre, 10-modules-pre/post, 90-crypto, 90-grub-refresh, 96-wrappers (own gate), 97-handoff,
97-health-partial, 98-sync, 99-snapshot-post, zz-report. A failure of any of them (except the two snapshot guards, intended) still fails the upgrade
("error: command failed to execute correctly"). This is the first cheap win: one test that lists every hook Exec and fails when it is neither `hook-run`
nor in a short, reviewed abort allowlist.

User-level pacman hooks installed by older installers, **owned by no package**: `/etc/pacman.d/hooks/91-sunshine-fallback-initramfs.hook`
(runs `/usr/local/bin/sunshine-rebuild-fallback-initramfs`) and `92-sunshine-repo-order.hook` (runs `/usr/local/bin/sunshine-repo-order`). They are
live-installer leftovers: not updated, not behind `hook-run`, not covered by selfheal. They must become packaged hooks (migration: adopt, back up, remove).

### 1.2 Arch and third-party hooks the system relies on

| hook(s) | package | role | risk class |
|---|---|---|---|
| 90-mkinitcpio-install / 90-dracut-install, 60-*-remove | mkinitcpio / dracut | builds the initramfs | failure leaves a kernel without initramfs; nothing verifies the result |
| 60-depmod, 10-sunshine-modules-* (ours) | kmod | module dependency map; keep modules of the running kernel | the running kernel loses its modules until reboot (Arch removes them) |
| 70-dkms-install/upgrade, 71-dkms-remove | dkms | builds out-of-tree modules (NVIDIA, VirtualBox) | fails on a new kernel; headers may not be in the transaction |
| 05-snap-pac-pre, zz-snap-pac-post, 10-snap-pac-removal | snap-pac | pre/post snapshots | **duplicates 01-sunshine-snapshot-pre / 99-sunshine-snapshot-post** on hosts with both; one owner must be chosen from `snapshots.conf` |
| (grub-btrfs: grub.d script only) | grub-btrfs | snapshot submenu | runs inside `grub-mkconfig` (set -e), see 3.11 |
| 20-systemd-sysusers, 21-tmpfiles, 25-*, 30-daemon-reload, 35-*, 36-modules-load | systemd | standard | low |
| 40-update-ca-trust, 10-glibc-*, 11/12-ldconfig/iconv, fontconfig, gtk/gio/glib/mime/icon/desktop caches | various | caches | low |
| 70-openssh-restart-sshd, 35-systemd-enqueue-marked, accounts-daemon-restart, dbus-reload | various | service restarts | restart of a service mid-upgrade |
| grub-initrd-generation-fix, quickshell-check, detect-old-perl-modules, 90-suspcheck | misc | local/AUR | unknown; keep read-only unless listed |
| kernel-install | (not used on the Arch editions) | would conflict with mkinitcpio hooks | not shipped |

### 1.3 systemd units (all outside pacman)

| unit | trigger | job | notes |
|---|---|---|---|
| sunshine-care-selfheal.path/.service | PathChanged `/usr/lib/sunshine`, `/usr/share/sunshine`, `/usr/bin`; boot | verify and repair framework files | **raced a transaction** (2026-12-30, PR #49) |
| sunshine-care-light/deep .timer | daily / weekly | health, scrub, SMART, framework files, journal rotation | must not run during pacman (not enforced) |
| sunshine-care-boot / care-boot-ok | boot / desktop reached | boot counter and "this boot is good" | feeds bootguard |
| sunshine-health.service/.timer, sunshine-mirrors.*, sunshine-update-unattended.* | timers | health, mirror ranking, unattended update | touch pacman state |
| sunshine-btrfs-balance.*, sunshine-timeshift.* | timers | maintenance, restore points | |
| sunshine-bootguard (+ deadline) | every boot | boot tries counter, rollback to `@sunshine-rollback` | UEFI+btrfs only |
| sunshine-readonly.service, sunshine-snapshot-recover.service, sunshine-rescue-boot, sunshine-repair-hint | boot | read-only `/usr`, recovery, repair mode | |
| sunshine-firewall-firstboot, sunshine-apps, sunshine-performance-boot, sunshine-vbox-modules, sunshine-state-notice, sunshine-wrapper-migration | boot / first boot | one-time and boot-time setup | **first-boot units can block boot** (see 3.9) |

### 1.4 Boot, GRUB and session-level

- `/etc/grub.d` scripts of sunshine-base: `11_sunshine_modes` (safe graphics, repair, NVIDIA entries), `42_nixos`, `90_sunshine_power`; plus `15_sunshine_bootguard` written by `sunshine-bootguard enable`. Everything runs under `grub-mkconfig`, which is `set -e`: one failing script leaves **no** `grub.cfg` (PR #26).
- Boot guard and restore points: `sunshine-bootguard` (arm/confirm/deadline/rollback), `sunshine-snapshot`, GRUB entries "repair", "safe graphics", fallback initramfs.
- Update-time scripts: `/usr/lib/sunshine/pre-update.d/*` (run by `sunshine-update` before pacman: the only place that can act before signature and file-conflict checks).
- State hook: `sunshine-state-hook` (update state for `sunshine-doctor`).
- Keyring and pacnew: `sunshine-keyring`, `sunshine-fix-pacman`, `sunshine-pacnew`, the `zz-sunshine-report` hook.
- Session level: `/etc/xdg/autostart/*` gated by `if-sunshine`, `sunshine-sessions sync`, login drop-ins (adopted by `sunshine-identity`), shell `command-not-found` (not shipped as a hook today).
- Migrations: `/usr/share/sunshine/migrations/NNNN-*.sh`, run once by `sunshine-migrate` from hook 94.
- The gate: `/usr/lib/sunshine/if-sunshine` (the package may be a plain dependency on non-Sunshine Arch: act only with `/var/lib/sunshine/flavor` or on the live medium).

## 2. Incidents and the hook that answers each

"Exists" means a mechanism is in the repository today; "gap" means nothing prevents or repairs it automatically.

| # | incident we hit | prevent (before) | repair/contain (after) | exists? |
|---|---|---|---|---|
| 1 | Autumn: boot fails with "disks not found" (initramfs without the storage/root modules or wrong root) | pre: refuse when the transaction removes the last kernel or its initramfs tools | post: **post-initramfs-verify** (list the image: root fs driver, `btrfs`/`encrypt` hooks the current `fstab`/cmdline need) then rebuild once, else keep previous initramfs; boot: bootguard rollback, "repair" entry, fallback initramfs | partial: bootguard, repair entries, fallback initramfs; **verify = gap** (listed "not here yet") |
| 2 | selfheal restored files from the old manifest in the middle of a transaction (108 to 109, PR #49) | any non-pacman worker waits for `db.lck` | rescan when manifests changed | fixed for selfheal only; **generic rule = gap** (care-deep, update-unattended, mirrors, health do not wait) |
| 3 | kernel/initramfs mismatch (new kernel without matching initramfs/modules; running kernel loses modules) | **kernel-keep**: never remove the last good kernel and its initramfs; keep running kernel's modules | post: verify pair (vmlinuz, initramfs, `/usr/lib/modules/<ver>` with `pkgbase`), GRUB entry exists | partial: 10-modules-pre/post; kernel-keep = gap |
| 4 | partial upgrade (`pacman -Sy` then single package; 14 packages left behind) | pre: guard in **abort mode for a core set** (glibc, systemd, kernel, pacman, openssl) | post: health record + "run sunshine-update" notice | warn-only exists (05 guard, 97-health-partial); abort = gap |
| 5 | full ESP or `/boot` (kernel/initramfs cannot be written, half-written initramfs) | pre: **space-guard** (free space on `/`, `/boot`, ESP vs. sizes of kernels and initramfs in the transaction), abort before anything is written | post: prune old fallback initramfs, notice | gap |
| 6 | stale keyring (signature errors, `-Syu` stops) | updater pre-step: update `archlinux-keyring`/`sunshine-keyring` first (hooks run **after** signature checks, so a hook is too late) | `sunshine-fix-pacman` | partial: tool exists; automatic order in `sunshine-update` = gap |
| 7 | `.pacnew` conflicts (config silently diverges) | none possible in a hook | post: **one notice** with the list; auto-merge only when the user never changed the file (hash equals the previous package's file) | partial: zz-report lists, `sunshine-pacnew` merges by hand |
| 8 | DKMS fails on a new kernel (NVIDIA/VirtualBox without module for the new kernel) | pre: **dkms-pair** (a kernel update in the transaction with DKMS packages installed needs the headers package in it, else abort or hold the kernel) | post: verify module exists for every kept kernel, else GRUB default stays on the old kernel | gap (`93-nvidia-initramfs` only rebuilds) |
| 9 | first-boot units blocking boot | lint: every unit of ours has `TimeoutStartSec` (30 s unless justified), no `RequiresMountsFor=` on optional mounts, not `Before=sysinit.target` without reason | boot: bootguard deadline, "repair" entry | partial: bootguard deadline; lint = gap |
| 10 | 13.4.8.1.19 unowned Temple files conflict in `pacman -Syu` (docs/UPGRADING-FROM-13.4.8.1.19.md) | updater pre-step: list unowned files that the new package ships, adopt (identical) or back up; repo publish gate: new package paths vs. unowned files seen on shipped ISOs | none after (pacman stops before hooks) | partial: updater recognises this one case; generic preview = gap |
| 11 | broken GRUB config (grub.d script failure left no menu; stub "bootstrap missing", PR #26) | grub.d scripts never fail and print only menu entries (test exists) | **grub-safe**: build to a temp file, `grub-script-check`, atomic move, keep `grub.cfg.last-good` | partial: `sunshine-bootguard mkconfig` does check+move; the 99-bootmodes hook does not |
| 12 | hook that fails an upgrade by itself (unowned stub, wrong path) | allowlist test: only reviewed hooks may abort; all others behind `hook-run` | warn and continue | fixed for 8 hooks (PR #26); 11 hooks above still bare |

## 3. How others do it (read from their docs, then reduced to what fits us)

- **openSUSE transactional-update / snapper (YaST)**: every change is made in a new snapshot, the running system is untouched, activation is a reboot; a failed boot is rolled back by choosing the previous snapshot. Pre/post snapshot pairs make every change diffable (`snapper status`). Take: pre/post pairs (we have them), "failure = nothing changed" (Altair, A/B root), plain diff of what a transaction changed.
- **Fedora rpm-ostree / greenboot**: health checks are plain scripts in `/etc/greenboot/check/required.d` (must pass, else the boot is red) and `wanted.d` (may fail); `green.d` / `red.d` run after the verdict; a GRUB `boot_counter` reboots a few times, then rolls back to the previous deployment. `GREENBOOT_MAX_BOOT_ATTEMPTS` is the knob. Take: **required vs. wanted checks** as our guard/worker split, a verdict that triggers rollback (we have bootguard), a drop-in directory for extra checks (stage 3).
- **Garuda**: snapper + btrfs-assistant + grub-btrfs, pacman hooks for pre/post snapshots, a "garuda-update" wrapper that does keyring and mirror work *before* pacman. Take: the wrapper does what a hook cannot (keyring, news, file-conflict preview): our `sunshine-update` pre-update.d.
- **EndeavourOS / Manjaro**: `eos-update-notifier`, Manjaro's stable branches plus a news post per update, `pamac` holding back; Arch itself recommends reading news. Take: news shown by the updater before the transaction, not by a hook (hooks cannot ask the user).
- **Arch tools**: `informant` blocks `pacman -Syu` until unread Arch news are read (a pre-transaction hook that aborts: the only accepted "abort for information"); `arch-update` lists news, orphans, `.pacnew`, pending kernel reboot, services needing restart; `pacman-contrib` brings `checkupdates` (read-only sync copy of the db, safe), `paccache` (cache pruning on a timer), `pacdiff`; `snap-pac` is pre/post pairs; `grub-btrfs` rebuilds the menu from snapshots. Take: checkupdates-style read-only checks, a bounded cache (we rely on the cache for selfheal: do not prune below the installed version), news in the updater.
- **Debian apt**: `needrestart` (which services/processes use removed libraries, restart or tell), `apt-listchanges` (changelog/news before install), `apt-listbugs` (show known bugs, offer to cancel), dpkg triggers (a trigger runs once after all packages, not per package). Take: needrestart-style "services to restart" (we have `post-restart-check`), one run per transaction (alpm hooks with `Target=` lists already coalesce), "show known issues before install" (release notes in the updater).
- **NixOS generations**: every switch creates a generation and a boot entry, rollback is a menu choice, GC keeps a set. Take: keep N good boot entries, never garbage-collect the last good one (kernel-keep).

### Principles (what every hook of ours follows)

1. **Snapshot before, verify after.** A restore point before the transaction (existing); after it a cheap verification of what can make the next boot fail (initramfs, grub.cfg, kernel pair, space), with a plain-language result.
2. **Never remove the last good kernel.** Keep the running kernel, its modules and its initramfs until the next boot is confirmed good (`care-boot-ok`).
3. **A hook never fails an upgrade on its own.** Only a *guard* that prevents real damage may abort (space, last kernel, restore-point refusal, partial upgrade of the core set). Everything else warns and continues through `hook-run`. The abort list is a short reviewed allowlist, enforced by a test.
4. **Only act on a settled system.** Workers outside pacman wait for `db.lck`; hooks inside pacman work on the final state of the transaction; nothing reads a manifest, file list or package version once and acts later.
5. **Every hook has an id, a kill switch and a log line.** `hook-run --list|--enable|--disable|--events`; journal `/var/lib/sunshine/care/journal/hooks.jsonl`.
6. **Plain language, one channel, translatable.** The English sentence is the key in `usr/share/sunshine/i18n/<lang>.tsv` (the repo's convention, see localisation.md). A hook prints at most one line per outcome, says what to do next, and uses the Care notifier (`hook-run --notify`), never its own popup.
7. **Do the heavy thing where it belongs.** Keyring, news, file-conflict preview run in `sunshine-update` (pre-update.d) because a hook runs after signature and conflict checks.
8. **Reuse.** New checks are `hook-run --builtin` or `framework.toml` entries; no new daemon, no new registry.

## 4. Design

### 4.1 One registry
`usr/share/sunshine/automation.d/*.toml` (Care catalogue) stays the registry. Today it only generates the four framework hooks and the care units; the other sunshine hooks (about 30) are hand-written. Plan: move every hook into the catalogue (fields: `id`, `phase`, `class = guard|worker`, `exec`/`builtin`, `timeout`, `targets`, `description` as the i18n key, `since`, `doc`), and generate the `.hook` files with `tools/gen-automation.py`. `class = guard` is the only way to get `AbortOnFail` (generator refuses otherwise). `hook-run` IDS are generated from the same file (today a hard-coded list that a test compares).

### 4.2 Hooks by phase and guarantee

| phase | id | class | guarantee | fails safe by |
|---|---|---|---|---|
| pre | `snapshot-reject` | guard | never upgrade inside a restore point | abort (existing) |
| pre | `snapshot-pre` | worker by default | a restore point exists, or the user is told why not | warn; `snapshots.conf: required = yes` turns it into a guard (today it always aborts, which stops every upgrade whenever the snapshot backend fails) |
| pre | `space-guard` | guard | enough free space for kernels/initramfs/ESP before anything is written | abort with the exact numbers and one fix command |
| pre | `kernel-keep` | guard | transaction does not leave the system without a bootable kernel + initramfs pair | abort only when it would remove the last one |
| pre | `partial-upgrade-guard` | worker, guard for core set | no `-Sy` + core package half-upgrades | warn; abort for the core set unless `SUNSHINE_ALLOW_PARTIAL=1` |
| pre | `dkms-pair` | guard | kernel update with DKMS modules installed has its headers in the transaction | abort or hold the kernel, one line |
| pre | `bootguard` | worker | copy of the working system | warn |
| post | `post-initramfs-verify` | worker | every kept kernel has a non-empty initramfs with the root/fs modules the machine needs; one rebuild attempt | warn + keep previous image |
| post | `grub-safe` (replaces the bare grub-mkconfig of `boot-menu`) | worker | `grub.cfg` is checked with `grub-script-check` and swapped atomically, `grub.cfg.last-good` kept | warn, old menu stays |
| post | `post-selfheal`, `identity`, `repo-ensure`, `migrate`, ... | worker | as today | `hook-run` |
| post | `post-pacnew` | worker | one notice, safe auto-merge only for files the user never touched | warn |
| post | `post-verify` | worker | summary line: restore point id, reboot needed, services to restart, partial-upgrade state, hooks that failed (`hook-failures`) | one line, `sunshine-hooks why` |
| boot | `care-boot`, `care-boot-ok`, `bootguard` (+deadline) | worker | boot counter, rollback, "this boot is good" | bootguard design |
| boot | `boot-lint` (test-time, not runtime) | - | no unit of ours can block boot longer than its timeout | CI |
| first boot | `firstboot-*` units | worker | each has `TimeoutStartSec`, runs once, writes a done marker, never `Before=sysinit.target` | lint + marker |
| session | autostart gated by `if-sunshine`, `sessions sync` | worker | acts only on Sunshine systems | gate |
| updater | `pre-update.d`: `keyring-first`, `news`, `conflict-preview`, `cache-keep` | updater step | keyring fresh, news shown, unowned-file conflicts adopted or backed up before pacman runs | the update stops *before* changing anything |

All non-pacman workers (timers, path units, tools) call one helper `sunshine-pacman-idle` (wait for `/var/lib/pacman/db.lck`, default 900 s, then skip with a journal event), the generalisation of the PR #49 fix.

### 4.3 The easy surface: `sunshine-hooks`
A thin front-end over `hook-run` and the journals (about 100 lines of sh; no new state):

- `sunshine-hooks status` : every hook id, phase, class, on/off, last result (ok / failed + when), count of failures this week. Exit 1 when something needs attention.
- `sunshine-hooks why [ID]` : the last failure or skip, in words: what the hook was protecting, what happened, what to do (text from the catalogue's i18n keys), and where the log line is.
- `sunshine-hooks disable ID [--for 1d]` / `enable ID` : `care.conf [automation]`; guards ask for confirmation and say what they stop protecting; `--for` writes an expiry the next `status` re-enables.
- `sunshine-hooks doctor` : runs `lint` plus the verifications (initramfs, grub.cfg, kernel pair, space, unowned hook files), prints one verdict; `sunshine-doctor` shows the same lines.
- `sunshine-hooks log [N]` : `hook-run --events`.
The GUI side is the existing Care window (CARE-UX.md); nothing new is drawn.

### 4.4 Messages
One sentence, active voice, says what and what next, English text is the i18n key. Example: "Not enough free space on /boot (12 MB free, 48 MB needed). Free space with: sudo sunshine-hooks fix space". Hooks print through `hook-run` (stderr, appears in pacman output) and the Care notifier only when the user must act.

### 4.5 Tests strategy
1. **Static (no root, seconds):** every hook goes through `hook-run` or is in the abort allowlist; every `Exec` target exists in the package tree; every catalogue id is in `IDS`; `bash -n`/`sh -n` of grub.d scripts and hooks; units have timeouts; every worker unit calls `sunshine-pacman-idle`. Same style as `test/test_boot_leftovers.py`, `test/test_selfheal.py`.
2. **Fake root (SUN_ROOT, seams `SUN_*`):** each builtin gets a scenario that fails before the fix (like the selfheal race test).
3. **Container with real pacman (Arch image, stub packages, nice, under 2 GB):** build tiny `.pkg.tar.zst` with the real hook files, `pacman -U --root` them in order, assert hook ordering, abort/continue behaviour and exit codes. This proves the alpm contract (a failing non-abort hook does not fail the transaction; a guard does) without a VM.
4. **VM scenarios (shrimp VM loop, `test/fault/scn`, install-matrix):** only for what needs a boot: initramfs missing modules, full ESP, DKMS failure on kernel update, bootguard rollback. One scenario per incident row, run before a release, not per PR.

### 4.6 What needs the Altair A/B root and what works today
| item | today (Sol-derived, one root) | with Altair (A/B root, docs/ALTAIR.md) |
|---|---|---|
| pre/post restore points, space-guard, kernel-keep, dkms-pair, initramfs-verify, grub-safe, pacman-idle, `sunshine-hooks`, lint, updater pre-steps | works | works; guards run in the inactive slot's build instead |
| bootguard rollback | UEFI + btrfs only (`@sunshine-rollback`) | slot flip on any layout; guard becomes the greenboot-style verdict |
| "failure = nothing changed" | not possible (hooks run on the live root) | the transaction happens in the other slot; a failing guard discards the slot |
| `post-verify` offer to roll back | offer + `sunshine-snapshot` restore | slot switch, no copy |
| kernel-keep | needed (one /boot) | needed per slot, simpler (each slot has its own pair) |

## 5. Staged plan (independent, small, ordered by value/size)

**Stage 1: the hooks that would have prevented the incidents above (each one a small PR, no stage-1 item depends on another).**
1. `hooks-contract` test + move the 11 bare hooks behind `hook-run`; abort allowlist (snapshot-reject, snapshot-pre until policy, new guards). *Incident 12. Tiny.*
2. `sunshine-pacman-idle` helper and use it in care-deep/light, health, mirrors, update-unattended, handoff units; test that fails when a worker unit lacks it. *Incident 2 generalised. Small.*
3. `space-guard` (pre, guard). *Incident 5. Small.*
4. `kernel-keep` + `post-initramfs-verify` (pre guard + post worker; builtins in `hook-run`, the two names are already reserved in FRAMEWORK-AUTOMATION.md). *Incidents 1 and 3. Medium.*
5. `grub-safe` replacing the bare `grub-mkconfig` in `boot-menu` (and `sunshine-kernel`, `sunshine-factory-reset`, bootguard's own call share one function). *Incident 11. Small.*
6. Adopt the two unowned `/etc/pacman.d/hooks` files into the package (migration with backup). *Hygiene, small.*
7. `sunshine-hooks status|why|disable|enable` over `hook-run` (no new logic). *The "easy to use" surface. Small.*

**Stage 2:** catalogue holds all hooks (generator, `class`, i18n keys) ; `dkms-pair`; partial-upgrade abort for the core set; `snapshot_required` policy and one snapshot owner (snap-pac vs. ours); `post-pacnew` (safe auto-merge) and `post-verify` one-line summary; `sunshine-hooks doctor|lint` as a user command; first-boot unit lint in CI (incident 9).

**Stage 3 (updater, not hooks):** `keyring-first`, `news`, `conflict-preview` (incidents 6 and 10) in `pre-update.d`, plus the repository publish gate (a new package must not ship a path that an earlier shipped image owns outside a package); cache keeps the installed version for selfheal; greenboot-style `required.d`/`wanted.d` directory for third-party checks and `green.d`/`red.d` actions.

**Stage 4 (Altair):** the A/B transaction wraps the same guards; boot verdict replaces the UEFI+btrfs-only bootguard where the layout allows.

### Open questions for the owner
1. `snapshot-pre` aborts the upgrade today when the snapshot fails. Default to warn (proposed) or keep abort?
2. Partial-upgrade abort for the core set: on by default, with `SUNSHINE_ALLOW_PARTIAL=1` as the escape hatch (proposed)?
3. Own hook for Arch news (informant-style abort) or only in `sunshine-update` (proposed, because hooks cannot prompt and pacman may run from AUR helpers)?
