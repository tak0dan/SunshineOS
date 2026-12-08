# Sunshine program backlog (owner's requests, 2026-12-01). Status: [ ] open, [~] in progress, [x] done and verified

## Lazarus: deep recovery tool (repo ~/Projects/sunshine-lazarus)  [~]
- [x] modules by shrimps: diskprobe, kernelid, fstab, bootcfg, efiboot, pkghealth: reviewed, integrated, tests+vet pass (not VM-tested)
- [ ] route table (never boot blindly), temporary fstabs (as-is/repaired/minimal) tested by read-only mounts, boot the chosen one
- [ ] repairs: missing components, rebuild/recompile, missing UEFI, fstab, kernel found on FAT32/other partitions
- [ ] boot entries nomodeset, rescue, repair mode (own initramfs); QEMU tests on broken disk images

## New tasks
- [~] T1 SDDM theme that survives installing/removing DE/WM packages; user selector instead of typing the name
- [~] T2 Plasma theme: a complete theme of its own, not an overlay on any existing theme
- [~] T3 Splash animation follows the sunshineos-site animation (more rays; the five existing ones removed)
- [~] T4 (stale trust list FIXED+pushed, reproduced in Docker; sync tool with shrimp) Fix the sunshine repo keys; tool that fetches and signs sunshine-repo keys dynamically on sunshine-update
- [~] T5 (fix committed locally in newpkgs/sunshine-snapshot, 36/36; publish 0.1.1 + links left) Bug: ext4 systems try to use snapper, btrfs systems try to use timeshift (owner wrote "timestamp")
- [~] T6 (research shrimp running) New migration/update mechanism (evolutionary model); review EndeavourOS and another distro upgrade mechanisms
- [ ] T7 A proper installer following the owner's instructions
- [~] T8 (variant resolver shrimp running) Package hierarchy at install: distro-specific / offline prebuilt replaced by upstream at first update, with a variant
      search hook (zen-browser -> zen-browser-bin, zen-browser-git, ...)
- [ ] T9 "ext4 hyprland dots" (read as end4 dots; confirm) and a DankLinux-based shell unifying visual config across
      groups of packages/DEs/WMs

## Method
Elephant = main session: architecture, specs, review, integration, anything destructive. Shrimps = fresh agents that get only
behaviour, inputs and expected results. A shrimp may be a shrimp-elephant: it can run opencode/ollama helpers of its own.

## Paused / known open
- ISO release 13.4.7.1.8: owner aborted the build step; nothing published, not booted. Bug: Calamares runs shellprocess@sources
  before the users step (no user to build AUR/git) -> move after users.
- Docker Compose builder (SunshineOS docker/, DevTesting iso-rolling/): pushed, never run.
- Sunshine4 v2: desktop verified in sandbox; taskbar drag-reorder and settings page untested; unpublished, not on the PC.

Owner 12-01 18:10: shrimps first let helpers (opencode free; Codex NOT installed on this PC) draft skeletons, then build on them.

## Owner's answers (12-01)
- "ext4 hyprland dots" = **end4** dots.
- Installer "following my instructions" = the TODO notes AND everything discussed with Claude on this PC (session transcripts in ~/.claude/projects/-home-tak/*.jsonl): collect the installer requirements from them before building.

## Added 12-01
- [ ] T10 sunshine-store fails to install on other Arch distros and ~1 in 3 times on Windows (owner's PC: uni module unreadable)
- [ ] T11 (LAST: after the other tasks and the newest ISO) WSL image of SunshineOS able to start the Plasma GUI;
      publish the WSL builder file in the ROOT of SunshineOS main

## Results saved (shrimps could not write REPORT.md)
- T8 resolver: ~/shrimp-work/variants/out/ (47 tests). API resolve(Installed, query, Preferences). Rules: outside official repos a
  candidate must provide the exact base name AND match a known upstream URL (manifest needs url_aliases: zen-browser uses both
  zen-browser.app and github.com/zen-browser/desktop). url/provides are uploader-declared: not proof; PKGBUILD review still needed.
  A real pacman/AUR query adapter is NOT written.
- T6 research (cited sources in ~/shrimp-work/update-research/cited/). Take: signed monotonic target-state releases with tombstones;
  ownership ledger (distro/managed/seed-once/user); typed idempotent steps with pre/postconditions; fsync journal and resume; one full
  transaction resolved in a private DB; preflight incl. ESP//boot space; restore point incl. ESP; three-way config merge; mirror
  last-known-good; key overlap rotation; fault-injection tests. Reject: live root scripts from the web (both distros),
  --overwrite='*', deleting db.lck at boot, regex edits that "succeed" with no match (another distro config agent), stamping a migration
  done before it verified (another distro runner-post), counting pacman exit 134 as success, unsigned sourced interventions (EndeavourOS).

## Release order (owner, 12-01)
When the tasks are finished: build the ISO and the WSL, update READMEs, web sites and installation instructions, publish all changes to
main on GitHub AND to the AUR. Same elephant-shrimp method. Publish only what is tested; say what is not.

## T10 notes
Cause: default ACL on the build folder -> python -m installer writes 0660 files. Fix: chmod -R u=rwX,go=rX "$pkgdir" in both packages.
Uninstall rule (owner): remove every file of sunshine-store and uni except configurations, including their group.

## T12 UNI cross-ecosystem resolver (owner, 12-01)
Command syntax and name spelling only identify WHAT is meant. Without an explicit source, resolve in the syntax/name native to the
first ranked package manager and walk the list until found. Handle prefixes and flatpak syntax; translate apt/pacman/... names INTO
flatpak form and back; same for homebrew, winget, scoop, chocolatey etc. Example: apt ranked first,
`uni flatpak install org.mozilla.firefox` -> `sudo apt install firefox`.

## T10 found 12-01
sunshine-store depends uni-pkg=$pkgver-$pkgrel, but uni-pkg-git (preinstalled on SunshineOS) provides unversioned uni-pkg
-> installing the store alone fails "could not satisfy dependencies". Fixed package OK on manjaro + cachyos.
Dependency rule (owner, 12-01): store requires engine >= minimum; handle prefixes/suffixes and versions dynamically; updating one side
must not break the other; no hardcoded parts; NO extra package names. Done+container-tested locally (branches fix/engine-dependency in
tools-local/store-test/work/{store,uni}): src/enginever.py holds MINIMUM. Still: install.ps1 (winstall shrimp), publish, new store tag,
tools/release-aur.py after the tag, rebuild uni-pkg-git for [sunshine].

## Signing (owner, 12-01): create or find a key, save it here; when all tasks are ready build ISO+WSL, sign, publish to main, READMEs + site
Searched Drive (file names) + private GitHub repos: 2FEC private key not found (made on the desktop). NEW key created:
E748DE96A5233ECCEA291583D3967EB8630509CB (rsa4096, expires ~2029-11), dir ~/sunshineos-build/signing-2026 (0700; public/, backup/, passphrase).
RELEASE PLAN: never overwrite releases `repo` / `tools` (installed systems pin 2FEC). Publish new-key channels as NEW releases
`repo-2026` / `tools-2026`; new ISO + WSL trust E748 and point there (pacman.conf, sunshine-repo, sunshine-toolsync, trusted lists,
static.sh pins, packages' trust files). Migration for old installs: later, from the desktop, a keyring package in `repo` signed by 2FEC
that adds E748 and switches the URL (prepare script). Replaces the earlier "never sign/re-pin from here" limit for these NEW channels only.

## Shrimp phases (owner, 12-01): testing shrimps launch AFTER implementer shrimps finish. One shrimp per task, each uses opencode shrimps.
Rules: ~/shrimp-work/COMMON.md. PHASE 1 (running): t1-sddm a(aac0bfdf8d0e129cf) t2-plasma(a0f7a284117c79df1) t3-splash(a449cf5d21b79ee58)
[these three + t5-snapshot(a453b757024a5055f): integrate only] t4-keys(a60bd6ab3199003ad) t6-update(a272b26db15c7d07b)
t7-installer(a517d04b4be131dcf) t8-variants(a33e8c17719d31c6f) t9-end4(ace34488e70dd314a) T12-resolver(ad55955fa9cf26663)
lazarus, t11-wsl.
PHASE 2 (stopped, relaunch later): t10-store (ad30e72546619dc8c), windows-VM testing (a8d53dab226aaf11c, resume by SendMessage; it was
told to fix the downgrade fallback first), compose test (a2f24b22e7ad7526c), plus testers for t1-t9, lazarus, WSL.
19:40 limit hit; resumed wave1 t5,t8,t1, then t2. Still to resume: t3(a449cf5d21b79ee58) t6(a272b26db15c7d07b) t7(a517d04b4be131dcf) t9(ace34488e70dd314a) t11(a06a6434c8da2355f).
T1 integrated: branches shrimp/t1-sddm in ~/shrimp-work/t1-sddm/{src e85d91e,ba45b7e ; repo 15a7cda base 0.9-5}. Open: converted Arch systems never get sddm.conf.d (theme not selected) - decide. 13-point test plan in report.
DONE (build phase, local commits, need phase-2 tests): T1 (src e85d91e ba45b7e, repo 15a7cda) T2 (theme 2f03537 v4.0.0) T3 (theme 999488a, repo 2acf4c9, src 2a4e78f; migration 0009; stale tak0dan/sunshineos-assets repo = likely 5-ray cause, delete its look-and-feel+splash.png) T5 (snapshot 2f43047, src 07831b5, repo ee68748) T8 (handoff b4f5ba6 0.4.0, src 0f819c6; DECIDE: every AUR build needs per-commit approval).
Check conflicts: sunshine-base pkgrel (t1,t5,t3), migrations 0008(t4) 0009(t3). Running: resolver,t4,lazarus,t6,t7,t9. Waiting: t11.
Windows VM GUI segfaulted (libQt6XcbQpa) -> run headless.
DONE T7 (src c8efb8b on t1; sunshine-upgrade be7a958 v1.1.0 TAG NEEDED before calamares/ISO build; repo 9616aca base 0.9-6; static.sh conflict with t8: keep both blocks). Open owner decision: MariaDB user has no password (asked: with password). Resumed t11 (last).
Win11 reinstalling (Shift key hit boot-from-CD prompt); watcher bouz0bdo2 ejects media + snapshot "clean".
OWNER DECISIONS (12-01): (1) keep per-commit AUR approval: yes. (2) MariaDB password asked at install, never logged/stored in files: yes (t7 resumed). (3) converted Arch systems select new SDDM theme with backup, keep login settings: yes (t7). (4) old splash files in public assets repo: REPLACE with new ones at same paths (compat for hardcoded paths), publish at release (t3 resumed).
12-01 20:xx OWNER: token usage too high -> all Claude shrimps stopped; publish what is ready; dedicate tasks to opencode (ollama/openrouter allowed, no key present: only gemma4:31b-cloud in ollama).
Loop: ~/shrimp-work/oc/run.sh (opencode edits, tests in container, retries); jobs lazarus, wsl, followups(MariaDB pw + SDDM on convert) via oc/launch.sh; logs in oc/logs/*.status. Work saved by stopped shrimps: resolver (66/67 tests), t4-keys, t6-update, t9-end4, t3-splash (replace old splash files with new art at same paths - needs image tools: do by script at release).
PUBLISHED 12-01: store main + tag v0.9.1 (tak0dan/sunshine-store), UNI main (uni-pkg-git PKGBUILD: version/provides from source). AUR commit READY, NOT PUSHED (port 22 unreachable on this network): cd ~/Projects/aur/sunshine-store && git push origin HEAD:master. Windows install.ps1 NOT changed (shrimp version at ~/shrimp-work/winstall/out untested; Win11 VM being reinstalled). Container DNS: use --network host (laptop network changed).
12-01 end of session (usage limit): merged t1,t7,t8,t5,t3 in ~/sunshineos-build/merge-src branch `integ` (base 0f333d4); test/static.sh passes. NOT pushed. Next: fast-forward dev/anesthesia-1130 to integ, push Development_Anesthesia; sunshine-upgrade v1.1.0 tag + theme v4.0.0 tag + handoff v0.4.0 tag BEFORE building packages/ISO; build base 0.9-6 etc.; AUR push (store) from another network; Windows scripts test in VM; opencode jobs in ~/shrimp-work/oc/logs/*.status (lazarus, wsl, followups); stopped shrimps' work: resolver, t4-keys, t6-update, t9-end4.
12-02 01:50: owner (Tak_0) published store 0.9.2 + UNI 0.5.1 + AUR 0.9.2 (built on my enginever work; my local AUR commit dropped). Published tags: snapshot v0.1.1, plasma-theme v4.0.0, upgrade v1.1.0, handoff v0.4.0 (tests pass in containers). Next: link PKGBUILDs in repo, build packages (base 0.9-6 etc), push integ to Development_Anesthesia, ISO.
12-02 02:20: merged t4 (signing channels) into src+repo (unpushed: src/repo merges after t4; see git log), repo-keys v1.0.0 + sunshine-keyring v2026.12.01 published. calamares 3.4.2-7 rebuilt. build-repo.sh running (unsigned; sign via scripts/release-channels.sh --key-dir ~/sunshineos-build/signing-2026/gnupg with SUNSHINE_PASSPHRASE_FILE). Tools installed: napkin, founder-* skills, ponytail plugin, claude-mem (local provider = ollama gemma3:4b, telemetry off), awesome-design-md in ~/Projects/refs. design-math toolkit ~/Projects/design-math.
NEXT: sign+publish channels repo-2026/tools-2026 (release-channels.sh; gh release create), push src+repo branches, build ISO (FAST), VM test, publish.
12-02 02:55 NEW MECHANISM: elephant -> big shrimp (research/review) -> queens (opencode, ~/Projects/ant-swarm/ants.py) -> worker ants (OpenRouter free models, 40 keys in ~/.config/ant-swarm/openrouter-keys.txt; opencode/ollama fallback). OpenRouter free quota (50/day, all 40 keys) spent until ~01:00 CET 12-03 (10 credits would give 1000/day); workers use opencode free models meanwhile. GPU: only Intel UHD 620; ollama-vulkan needs `sudo pacman -S ollama-vulkan`.
Big shrimps running (branch names): resolver a0d790cd9e02e0b63, update-engine af18c90458543bdd1, end4 a95ff0329fd423349, lazarus aa18b70c2da9041ed. Old agent ids cannot be resumed (new session).
build-repo.sh running (71 pkgs built last time, windfall needed gtk4; fixed). After: sign with scripts/release-channels.sh --key-dir ~/sunshineos-build/signing-2026/gnupg, SUNSHINE_PASSPHRASE_FILE=~/sunshineos-build/signing-2026/passphrase; then gh release create repo-2026/tools-2026; push src+repo; ISO FAST; VM test (Win VM crashes with GUI -> headless).
12-02 03:10: ALL free swarm backends exhausted (OpenRouter until ~01:00 CET 12-03; opencode "Free usage limit reached" (flag ~/.config/ant-swarm/opencode-out.until, 6h); ollama cloud 402). ants.py fails fast. Shrimps told to code directly. lazarus DONE (branch shrimp/lazarus HEAD 40529e5, 12 Go packages pass; no QEMU run yet; found+fixed Runner undo bug). Owner options: add 10 OpenRouter credits (1000/day), `sudo pacman -S ollama-vulkan` for iGPU.
12-02 03:25 DONE resolver: ~/shrimp-work/resolver/repo branch shrimp/resolver (b126fd0, 5c4bea6) based on UNI dev/0.5.0; 294 tests pass; 72-program corpus 0 wrong; NOT merged: UNI main already has 0.5.1 from the desktop (merge/rebase needed, then tests, then release as UNI 0.6.0 with Homebrew + cross-ecosystem resolution). Unverified: snap/msstore/appimage names, live repology.
- 03:35 resolver merged onto UNI main (0.5.1), 294 tests pass, pushed as branch dev/0.6.0 (NOT main, no tag): review + release as 0.6.0 when ready.
- 03:50 update engine merged: evolution v1.1.0 tag+main pushed; src+repo dev branches pushed. NEXT: after current build-repo finishes, rerun it (stage-src picks up t6 changes) then sign/publish channels, ISO.
- 04:05 unison 1.1.0 tagged+pushed (design derived from seed); sunshine4 v2 pushed as branch v2 (main still v1; UI never seen running: headless Hyprland e2e failed: CBackend::create); ISO build uses repo build in progress.
- 04:40 PUBLISHED signed channels: sunshineos-repo release repo-2026 (194 assets, key E748) and sunshine-tools release tools-2026 (2026.12.02.280). Old releases repo/tools untouched. NEXT: ISO FAST build (src/make-iso.sh), VM test, publish ISO; transition package for old installs (from the desktop with the old key).
12-02 06:10 ISO 2026.12.02 (FAST, 3.8G, sha 0c6b06ac...) booted headless in VBox: live Plasma session OK (new theme, Welcome app), pacman synced [sunshine] repo-2026 with E748 trust, no failed units; plasma-ksplash.service TIMED OUT in VM (test mode ran, nothing visible in screenshot) -> splash UNVERIFIED. ISO had stale evolution 1.0.2/unison 1.0.0 (src/repo older than built) -> synced src/repo, rebuilding ISO. Fix made: old overlay desktoptheme removed (package owns it); pkgs/sunshine-keyring+repo-keys recipes; check-retired-splash exempts logo-anim. VM method: VBox headless + natpf ssh 2224, user sunshine/sunshine (live default), shell is fish -> use `bash -s`.
12-02 ~16:00 session 2cb0aa is now integrator (1e7858 gone). Merged shrimp/boot (4bc07db ebd32f0: ISO font cache, ksplash 120 s); theme v4.0.2 tagged+pushed (start menu load fix), recipes updated. Signed UNPUBLISHED staging release-2026/staging-1202b (92 pkgs, overlap check ok) - now stale: rebuild repo (base w/ ksplash drop-in, theme 4.0.2) after wsl + hyprinstall merge, re-sign, rescue upgrade test, ISO, install test; publish only then. Store/UNI: separate "Sunshine Store" elephant (~/shrimp-work/elephant-store). spkg shrimp ~/shrimp-work/spkg (send its interface to the store elephant).
12-02 23:15 ISO 3fe9bdd8 (theme 4.1.0, base 0.9-9): install RC=0 (39 min; sources step builds ~16 pkgs from git), installed system boots to SDDM, login ok, desktop ok, no failed units, doctor all good, smoke fails only toolsync (published tools older). NOT RELEASED: owner says window frames broken (shrimp/decor). Next ISO needs: decor fix (theme 4.1.1), new SDDM theme (shrimp/sddm), swap (shrimp/swap 51c2046, rebuild calamares pkgrel 8), anim (shrimp/anim), UNI 0.6.0 package, fastfetch 'Running Sunshine OS since' must be the install date (hardcoded in hyprland payload), installer sources step should not rebuild prebuilt pkgs. Rescue upgrade test 35/0; signed unpublished release-2026/publish-1202.
12-02 ~23:30 OWNER: when next-ISO items done -> rebuild ISO, test (install + screenshots windows/login/animation), redo WSL (shrimp/wsl d9c41b9 not yet merged into src! merge before WSL) and docker compose image, publish to main + site (repo-2026/tools-2026 first). Store elephant: exe/deb/rpm, bootstrap one-liner, README, UNI logo.
12-03 ~02:50 FORCE PUSH (owner-approved): SunshineOS history rewritten to drop SF-Symbols font: 4 branches + 10 tags; releases intact. Backups: ~/Archives/history-2026-12-03 (SunshineOS-before.bundle, refs-before.txt). Old-history branches (shrimps, desktop clone): cherry-pick only, never merge. Left: refs/pull/1-3, fork AnesMx96/SunshineOS (support text in the same folder).
Back from store elephant (it now focuses on the store): Windows VM tests, spkg real test, sunshine4 v2 + end4 e2e, lazarus QEMU, evolution/unison real run, AUR for OS tools: after ISO release. Cyberpunk.jpg is not AI-generated, source/licence unknown (owner keeps it).
12-03 ~03:00 OWNER new: cleanup (done: 39 GB, VMs SOS-Inst-3/Iso-Test/Win11-Test deleted), another distro+EndeavourOS teardown + hardware detection/drivers hooks in sunshine-update (shrimp/hwdetect), SteamOS architecture (shrimp/steamos, program/STEAMOS-ARCHITECTURE.md), GRUB nomodeset/repair/Nvidia entries (shrimp/bootmenu). Plan: release the current ISO build first; these go into the following one.
12-03 ~03:20 owner chose "history + packages + remove old ISOs": 2nd force push done (9 Apple renders purged, backup ~/Archives/history-2026-12-03/SunshineOS-before-art.bundle); librepods deleted from old `repo` release. TODO at next publish: repo-2026 gets librepods -2 (redrawn); AFTER the new ISO is published: delete old ISO releases v2026.11.12 .. v13.4.7.1.7 (and Sirius tests if they carry librepods). Old-history clones: cherry-pick only.
12-03 ~07:30 DONE, NOT in the ISO being built (next release, VM tests needed): shrimp/bootmenu (bootmenu/src bf27960 2be6057 ad69301, repo 1ec77dd; base pkgrel bump; ISO +0.36 GB), shrimp/steamos d1db764 (sunshine-bootguard opt-in, VM plan section 6 of program/STEAMOS-ARCHITECTURE.md), shrimp/hwdetect (new repo sunshine-hwdetect 27be03a + src a823bc2; create GitHub repo, publish, add to packages.x86_64 and base depends). Cherry-pick only.
12-03 ~11:35 PUBLISHED: repo-2026 (base 0.9-11, librepods -2), tools-2026 2026.12.03.336, sunshineos-repo main. ISO 13.4.7.1.8 (sha ae98b4c5…) uploaded to tak0dan/SunshineOS-next (clean history, old releases recreated without ISOs). Full copy of the old repo: ~/Archives/SunshineOS-full-2026-12-03 (28 GB, verified). WAITING for owner: gh auth refresh -s delete_repo; delete tak0dan/SunshineOS; rename SunshineOS-next. THEN: local remote check, site workflow release-json + worker download check, README post-release lines, sunshine-restore-visuals etc.
12-03 ~12:50 RELEASED 13.4.7.1.8: old tak0dan/SunshineOS deleted (web UI, owner confirmed 2FA), SunshineOS-next renamed to SunshineOS; website release.json + worker serve 1.8 (size and join point checked); READMEs + profile updated. Next release: merge shrimp/bootmenu, steamos, hwdetect (VM tests), swap VM tests, WSL + docker builds; my backlog from store elephant (Windows VMs, spkg, sunshine4, lazarus, evolution/unison, AUR). Old-repo clones (desktop!) must be re-cloned.
12-03 ~13:00 NEXT RELEASE started: bootmenu + steamos(bootguard) + hwdetect merged on Development_Anesthesia (main = released 1.8); sunshine-hwdetect repo published v0.1.0; base 0.9-12. ISO build program/iso-run-1204. Next: VM tests (boot entries, repair, installed GRUB, swap matrix, bootguard plan, hwdetect), WSL+docker builds, then Windows VMs, sunshine4/end4, lazarus, evolution/unison, AUR. spkg test shrimp running. Lotus repo deletion: waiting for owner's "delete lotus".
12-03 ~13:40 spkg v0.1.0 published (tak0dan/spkg, 107/107), in next ISO with spkg on at first install; ISO build restarted (iso-run-1204)
12-03 ~16:15 ISO 2026.12.03 next-release build (sha f2a06bfd…, 4.19 GB) VM: themed menu ok, NVIDIA hidden without card, repair mode ok, default install ok (16 min), swap file = RAM, spkg on, hwdetect plan ok, doctor ok, installed GRUB entries ok, safe graphics ok. Found+fixed on Development_Anesthesia (NOT in that ISO): truncated menu titles, audit noise in repair mode, Hibernate offered with swap-without-hibernation lost the session (VBox: resume refused). Hibernate-variant install SOS-N3 running. Next: rebuild ISO with fixes before any release.
12-03 ~17:40 owner: publish if ready; AFTER PUBLISH update sites + READMEs with new data and screenshots (both elephants). 1.9 ISO building (program/iso-run-1204/iso.log) -> install test -> publish repo-2026, tools, main merges, GitHub release (PART_MIB=2000, 3 parts), site check, screenshots.
