# Work reports

Newest last. Every report:

```
[Device]-[git local name]-[email]-[user]-[date]-[task]-[commit message]:

Detailed description and message

Tests / Results / Dependencies / Following steps (if any) / Additional
```

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Identity check reported a changed identity in a terminal]-[sunshine-identity: ui.sh's colour R no longer replaces the target root]:

`sunshine-identity` kept the target root in `R`, then sourced `ui.sh`, which sets `R` to the colour red. In a terminal every path started with a colour code: the check reported a changed identity and `apply` failed in `ln`. `R` is now set after sourcing.

**Tests:** `test_system_tools` identity tests, with a new one that sources a `ui.sh` defining `R`.

**Results:** 7 tests pass.

**Dependencies:** None new.

**Following steps:** Publish the tools release.

**Additional:** Commit b695216.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Take illogical-impulse from end-4's repository]-[illogical-impulse packages are rebuilt from end-4's recipes, not from SunshineOS copies]:

`preinstalled.toml` pointed the three illogical-impulse packages at recipe copies in SunshineOS. The generator now points at end-4/dots-hyprland `sdata/dist-arch`; migration 0021 rewrites the list on installed systems.

**Tests:** `test_preinstalled`; the migration run twice on a copy of this PC's list.

**Results:** 2 tests pass; exactly the three entries change; the second run does nothing.

**Dependencies:** git.outfoxxed.me (quickshell upstream) must be reachable when quickshell is rebuilt; it answered today.

**Following steps:** Publish the tools release.

**Additional:** The SunshineOS quickshell copy used a GitHub mirror; end-4's recipe does not. Commit b140eb9.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Add work reports and link them from the README]-[docs: WORK_REPORTS.md, linked from the tools README; keep the owner's TODO in the README source]:

Created this file and linked it from the tools README source. Copied the owner's TODO into `docs/TOOLS-README.md`, so the next tools publish does not delete it.

**Tests:** None (documentation).

**Results:** The README source matches the published README plus the reports section.

**Dependencies:** None.

**Following steps:** Publish so the link works.

**Additional:** Commit c9514c5.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Config merge prompt before the final animation; handover after the last upgrade]-[sunshine-update: review waiting config files before the end; hand preinstalled packages over after the upgrades]:

`sunshine-update` now runs `sunshine-pacnew review` (keep mine / take new / merge / skip, per file) before the final animation when `.pacnew` files are waiting and a person is at the terminal. `sunshine-sources apply` moved from before the system upgrade to after the last upgrade (after the AUR step). Two Ukrainian strings added.

**Tests:** 55 unit tests (update run, update report, end-4 update, UI fallbacks, system tools), `guardrails.sh`, `skip-broken.sh`.

**Results:** All pass. No full update run on a machine yet.

**Dependencies:** `sunshine-pacnew` (already shipped).

**Following steps:** Run a real `sunshine-update` on this PC after review; publish the tools release.

**Additional:** Handover should become unneeded once prepacked packages ship one upstream version behind.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Prepacked third-party packages one upstream version behind]-[build: prepack AUR packages from the previous upstream version]:

New `tools/previous-recipe.sh` checks out the recipe of the previous upstream version in an AUR recipe clone; `build-prepacked.sh` uses it and falls back to the current version if the old one does not build.

**Tests:** `test_previous_recipe` (2), plus a read-only run on the real `paru-bin` and `wlogout` AUR repositories.

**Results:** Tests pass; paru-bin goes 2.2.1 -> 2.2.0, wlogout 1.2.2 -> 1.2.1. No ISO build yet.

**Dependencies:** Full (not shallow) AUR clones.

**Following steps:** Build the ISO and check which packages fell back.

**Additional:** `-git` recipes and recipes copied from `pkgs/` have no previous version and ship the current one with pkgrel 0.1. An older version may carry bugs fixed since, until the first update.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[AUR packages come from the AUR; no handover for them]-[preinstalled: hand over only the git packages; AUR packages keep their own source]:

The handover list now names only packages that live in git (SunshineOS and end-4). AUR packages are installed under their own names at image build and updated from the AUR. In `sunshineos-repo`, `scripts/build-repo.sh` no longer publishes the prepacked AUR copies (pkgrel 0.1) in `[sunshine]`.

**Tests:** `test_preinstalled`; the publish filter run on the file names of the current channel.

**Results:** Tests pass. No ISO or repository build yet. No `sunshine-app-*` wrapper is in the ISO package lists.

**Dependencies:** `sunshine-base` still needs `uni-pkg-git` and `sunshine-store-git` from `[sunshine]`. Chaotic keyring and mirrorlist fall back to the Chaotic CDN in `sunshine-repo`.

**Following steps:** Build ISO and repository, then publish both together: the new handover list relies on the repository no longer carrying the copies.

**Additional:** Systems already installed keep their old list and behaviour. The Store and UNI stay in `[sunshine]`.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Installer options for the end-4 dots; native touchpad taps]-[dots: choices script, native taps with fallback daemon (Sunshine_end4_Dots 4a27f6b)]:

New `scripts/configure.sh` in Sunshine_end4_Dots asks about keyboard layouts, terminal/close keys (sun or end4 preset), autorotation (Lenovo only, off by default), fastfetch logo, wallpapers and which apps take wallpaper colours; `install.sh` runs it and `services.sh` respects the choices. The patch now uses libinput's native tap-to-click and tap-and-drag; `tak0-touchpad-taps` is an opt-in fallback offered on libinput 1.33.0.

**Tests:** `tests/test-configure.sh` (throwaway home); on LAPTOP-TAK0 the end4 key preset and a layout list applied to the live config, checked with `hyprctl binds` / `configerrors`, then restored; logo and theming on a copy of the config.

**Results:** All pass; user files restored identical. `install.sh` as a whole was not run.

**Dependencies:** `chafa` for a sun logo, `spicetify-cli` for Spotify colours, `iio-hyprland-git` for autorotation without `sunshine-autorotate`; installed only when chosen.

**Following steps:** Run `install.sh` on a clean system or VM; push.

**Additional:** With native tapping a bottom-right *tap* is not a right click (two-finger tap or physical press is). libinput 1.33.0 can abort Hyprland.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Touchpad taps and Telegram autostart on LAPTOP-TAK0]-[desktop: native tap-to-click and tap drag; Telegram autostarts on workspace 7]:

Live config only. `general.lua`: `tap_to_click` and `tap_and_drag` on; `tak0-touchpad-taps` disabled. `execs.lua`: Telegram was started through an undefined variable (`Telegram` without quotes); now `"Telegram"` on workspace `7 silent`.

**Tests:** `hyprctl reload`, both options read true, no config errors; Telegram launched with the same rule opened on workspace 7.

**Results:** Set. Physical tap/drag and a fresh login not yet checked.

**Dependencies:** libinput 1.33.0-1.

**Following steps:** Log out and in; try tap, double-tap-drag and multi-finger gestures.

**Additional:** The owner accepted the risk of the libinput 1.33.0 crash. Backups: `~/sunshineos-build/backups/taps-telegram-20261216-165746`.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Touchpad taps: bottom-right right click, automatic fallback; on the ISO too]-[touchpad: tap daemon is the handler, native tapping its automatic fallback; enable it on the ISO]:

Hyprland crashed again (17:02) with native tapping on, then restarted in safe mode, which defaults to native tapping. The tap daemon is now the handler: tap = left click, bottom-right tap = right click, tap then hold = drag. When the service stops or fails, native tapping switches on automatically, except on libinput 1.33.0 (notification instead). The daemon switches native tapping off again when a new Hyprland instance appears. `import-end4.sh` enables the service on the ISO. Sunshine_end4_Dots a7db0a7.

**Tests:** `tests/test-taps.py` (simulated events), `tests/test-configure.sh`; on LAPTOP-TAK0 start/stop of the service with `hyprctl getoption`.

**Results:** Pass. Physical touch and a fresh login not checked. The safe-mode guard was not exercised with a real restart.

**Dependencies:** `ydotool` service; libinput 1.33.0-1 installed here.

**Following steps:** Log out and in (the session is in safe mode).

**Additional:** Replaces the native-first setup reported above.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[ISO build from end-4's newest recipes]-[build: take the illogical-impulse recipes from end-4's current HEAD]:

Merged the readme-todo branches into main and pushed (no rebase needed): SunshineOS 1511e73, sunshineos-repo 8e18e68, Sunshine_end4_Dots a7db0a7.
New tools/end4-recipes.sh puts end-4's HEAD recipes (cbd6bd0) into build/pkgs-override for quickshell-git, microtex-git and bibata; they keep end-4's pkgrel.
The one local edit: qt6-avif-image-plugin (not in the official repositories) is replaced by kimageformats + libavif, as before. git.outfoxxed.me answers again, so the GitHub mirror is not used.

Tests: the script was run once; the dependency replacement is present in the fetched recipe.
Results: package build follows in the next report.
Dependencies: network access to github.com and git.outfoxxed.me.
Following steps: publishing needs the secret half of the 2026-D key (D529E172...), which is not in ~/.gnupg, signing or signing-2026 on this PC.
Additional: the ISO payload installs the official quickshell package, not illogical-impulse-quickshell-git.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Telegram autostart in the ISO payload]-[hyprland: keep Telegram on workspace 7 in the SunshineOS startup apps]:

Sunshine_end4_Dots main 55124b0 ("Autostart Telegram on workspace 7 when installed") adds Telegram to execs.lua, silent, only when the binary exists (patch/dots-hyprland.patch and tools/examples).
SunshineOS rewrites that startup block in its own patch, so the same lines were added to tools/sunshineos-edits.py and hyprland/patches/sunshineos.patch was rebuilt.

Tests: tools/build-sunshineos-patch.sh (applies both patches to a clean end-4 2f2a376f checkout and compares).
Results: rebuilt and verified; the Telegram block is in the patch. Behaviour at login was not tried in a session.
Dependencies: Sunshine_end4_Dots 55124b0 or newer; Telegram installed (otherwise nothing happens).
Following steps: the payload of the next ISO is built from this.
Additional: none.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Publish the newest sunshine-update ahead of the ISO]-[release: sunshine-base 0.9-64, sunshine-update 1.0.0-10]:

Version bumps so installed systems receive today's fixes (identity check, config merge prompt, handover after upgrades, migration 0021) before the ISO is ready. The signed tools release and these two packages are published to the 2026-D channels.
Coupling with the ISO: the repository keeps every package already published (including the AUR copies); only sunshine-base and sunshine-update are replaced and the database is re-signed, so no system loses a source. The AUR copies are dropped together with the ISO.

Tests: in the next report, after verification from the public URLs.
Results: see the next report.
Dependencies: 2026-D key in ~/sunshineos-build/signing-2026d.
Following steps: publish, verify, continue the ISO.
Additional: test/smoke.sh expects sunshine-update 1.0.0-10.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Publish the newest tools and packages (results)]-[docs: tools 2026.12.16.668, sunshine-base 0.9-64 and sunshine-update 1.0.0-10 are published]:

Signed tools release `tools-2026d` and the `[sunshine]` channel `repo-2026d` published with the 2026-D key. In the channel only `sunshine-base` and `sunshine-update` changed; all other packages, including `calamares` and the AUR copies, stay until the ISO ships. `release-channels.sh` leaves `calamares-*` out, so the set was signed again with `sign-repo.sh` including it.

**Tests:** manifest and archive signatures and all 143 file hashes from the public URLs; a clean container with `SigLevel = Required` synced the channel and downloaded both packages.

**Results:** Pass. Tools differ from 648 only in identity, update-run, uk.tsv and migration 0021.

**Dependencies:** `~/sunshineos-build/signing-2026d`; keyring checkout; a `repo-keys` checkout for `check-channels.sh` (`SUNSHINE_REPO_KEYS_SRC`).

**Following steps:** Build all packages for the ISO, then the ISO; drop the AUR copies when it ships.

**Additional:** `release-channels.sh` should not drop `calamares` silently.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Prepack AUR packages by relabelling; end-4 from GitHub]-[packaging: relabel finished AUR packages instead of editing recipes; no handover for end-4]:

AUR packages are built from their newest recipe, unchanged; only the finished package is relabelled to release `0.1`, so the first update rebuilds it from the AUR. The previous-version logic (`tools/previous-recipe.sh`) is removed. end-4 `illogical-impulse` packages keep their real version and are no longer listed for handover: they come from GitHub and `sunshine-update` rebuilds them from there. Sunshine packages keep their versions.

**Tests:** `test/prepacked-version.sh` in the Arch builder (fixed, VCS, recipe using `$pkgrel`, release 0, native); `test_preinstalled` (2).

**Results:** Pass.

**Dependencies:** `fakeroot`, `bsdtar`, `zstd` (in the builder).

**Following steps:** Full package build, then the ISO.

**Additional:** This replaces the n-1-by-version approach of earlier reports.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[sunshine-update leaves end-4 alone]-[sunshine-update: end-4 is not part of the distro, do not manage it (sunshine-base 0.9-65)]:

end-4 `illogical-impulse` is a separate project. Removed `sunshine-end4` and its step in `sunshine-update-run`, and replaced migration 0021 with 0022, which drops end-4 entries from `preinstalled.toml`.

**Tests:** update run/report, system tools, UI, preinstalled and the new migration test (65); the AUR has no `illogical-impulse*` package, so the AUR step does not touch them either.

**Results:** Pass.

**Dependencies:** none.

**Following steps:** Publish tools and `sunshine-base` 0.9-65 when the package build finishes.

**Additional:** The published 0.9-64 and tools 2026.12.16.668 still update end-4 until then.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Updater leaves visual projects alone]-[sunshine-update: do not install the Plasma theme; visual projects are external]:

Projects shipped in the ISO, visual ones included, are not components of the distro. The updater no longer installs `sunshine-plasma-theme` on Plasma systems that lack it, and migration 0009 keeps the old theme copy without failing when the package is absent. The ISO still ships the theme.

**Tests:** update run/report and system tools (49), `bash -n`.

**Results:** Pass.

**Dependencies:** none.

**Following steps:** Publish with `sunshine-base` 0.9-65.

**Additional:** Packages installed from their own repositories are still updated as packages.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Theme: adopt old unpackaged files only]-[sunshine-update: package an already present Plasma theme, never add a missing one]:

`sunshine-update` manages the distro and every package from pacman, AUR and `[sunshine]`; external projects installed otherwise are left alone. The Plasma theme step is back only for systems that already have the unpackaged theme files.

**Tests:** update run/report and system tools (49), `bash -n`.

**Results:** Pass; the step itself was not run on an old install.

**Dependencies:** `sunshine-plasma-theme` in `[sunshine]`.

**Following steps:** Publish with `sunshine-base` 0.9-65.

**Additional:** Replaces the removal in the previous report.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Plasma theme comes from package resolve]-[plasma: list sunshine-plasma-theme in the profile, drop the updater step (sunshine-update 1.0.0-11)]:

`sunshine-plasma-theme` is part of the package list when Plasma is enabled: added to the engine's `plasma.toml` profile (it was already in `profile/packages.x86_64`, which the converter list is generated from). The special step in `sunshine-update-run` is removed.

**Tests:** engine tests in the builder (169), update run/report and system tools (49), `bash -n`.

**Results:** Pass.

**Dependencies:** `sunshine-plasma-theme` in `[sunshine]`.

**Following steps:** Publish with `sunshine-base` 0.9-65 and `sunshine-update` 1.0.0-11.

**Additional:** A normal update does not resolve profiles, so an old install with unpackaged theme files gets the package only when the engine resolves Plasma.

## [LAPTOP-TAK0]-[Tak on Laptop ([Thinkpad T480] [GarudaOS] [user [tak]])]-[tmtroshko@gmail.com]-[tak]-[2026-12-16]-[Package builder: readable files and epoch check; publish 0.9-65]-[build-aur: copied packages are readable, epoch versions count as built]:

Built packages are made readable for pacman's download user (a default ACL broke `illogical-impulse-microtex-git`), and an epoch no longer makes a package rebuild on every pass. `sunshine-base` 0.9-65, `sunshine-update` 1.0.0-11 and tools 2026.12.16.674 are published to the 2026-D channels, built in a separate tree.

**Tests:** package diffs against the previous release (only the intended files); a clean container with `SigLevel = Required` downloaded both packages and `calamares`; tools manifest version.

**Results:** Pass.

**Dependencies:** 2026-D key.

**Following steps:** Build the AUR packages in a new tree (some in the old one are stale previous versions), then the ISO.

**Additional:** `release-channels.sh` still leaves `calamares` out; it was signed in by hand again.

## [DESKTOP]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak_0]-[2026-12-17]-[Install on BIOS or ext4 failed at the boot guard step]-[installers: skip the boot guard on BIOS and ext4 instead of failing]:

`sunshine-bootguard enable` exits 3 on a system it cannot protect; both installers skip that and still report other failures. Self-repair tests 1 and 3 follow the renumbered migrations. `sunshine-base` 0.9-66.

**Tests:** `pytest test`, `test/static.sh`, `bootguard.sh`, the new `bootguard-installers.sh`, self-repair stages 1, 2, 3 and 5 and the other container-free shell tests.

**Results:** Pass. No VM install was run.

**Dependencies:** None new.

**Following steps:** Publish `sunshine-base` 0.9-66 and a tools release, then install on BIOS and on UEFI with ext4 in a VM.

**Additional:** `test/desktop-sessions.sh` (needs a disposable container) and `test/desktop-groups.sh` (needs arguments) were not run.

## [DESKTOP]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak_0]-[2026-12-17]-[Merge the post-quantum profiles]-[sunshine-crypto-profile 0.2.0: review fixes]:

Merged `feat/pq-framework`. Review fixes: the previous generation is deleted only after the change is through (an interrupt during the hook could leave sshd with a dangling Include); sshd is reloaded only when its own drop-in changed (a reload also applies unapplied admin edits); an edited 0.1.x drop-in is left in place, not renamed over a backup. README tells how to clean up after a downgrade.

**Tests:** `tests/run-in-docker.sh` (Arch 47 tests, Debian 47), `tests/package-lifecycle.sh` (build, install, upgrade from 0.1.0, reinstall, remove), `pytest test`.

**Results:** Pass, three new tests failed before the fixes. No VM or ISO run.

**Dependencies:** `sunshine-base` already depends on `sunshine-crypto-profile` (unversioned).

**Following steps:** Publish `sunshine-crypto-profile` 0.2.0-1 to the SAUR, build the ISO and run the smoke test.

**Additional:** Downgrading to 0.1.x without running `off` first still leaves 0.2 settings behind (README).

## [LAPTOP-TAK0]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak]-[2026-12-22]-[Updater: vim merge, missing fastfetch logo, sudo prompt freeze]-[sunshine-base 0.9-82: nano merge, fastfetch logo step, detached diagnosis]:

`sunshine-pacnew` merges in nano (both versions marked in one file) or meld/kdiff3, reading the terminal instead of the file list. `sunshine-update-run` rebuilds the installed fastfetch with the Sunshine logos and Sun names before the config merge. The diagnosis it starts in the background has no controlling terminal, so it cannot ask for sudo.

**Tests:** `test_pacnew_merge` (pty, real nano), the update, desktop, stage-base and packaging policy tests; patched fastfetch 2.73.1 built unprivileged.

**Results:** Pass. No full `sunshine-update` run, no root run of the logo build, meld only stubbed.

**Dependencies:** `nano`; for the fastfetch rebuild `cmake`, `gcc`, `make`, `patch`, `pkgconf` and the headers Arch builds fastfetch with (without `efl`).

**Following steps:** Update an installed system and check the logo and a real merge.

## [LAPTOP-TAK0]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak]-[2026-12-22]-[Fastfetch logos without a rebuild]-[sunshine-base 0.9-83: launcher and one link replace the patched build]:

`/usr/local/bin/fastfetch` links to `sunshine-fastfetch`, which passes to stock fastfetch through the existing Sun alias wrapper and adds the Sun's logo when no config or option names one. Nothing is compiled; the patch and the build dependencies are gone.

**Tests:** `test_fastfetch_launcher`; the launcher against fastfetch 2.15.0, 2.16.0 and 2.73.1 release binaries.

**Results:** See the release.

**Dependencies:** `nano`; `chafa` optional for image logos.

Logos: every Sun as `<Sun>` (picture) and `<Sun>-ascii` (keyboard characters), Priorus, Midra and Temple added (sources and descriptions in `sunshineos_suns_logos.json`, read at each build; Temple art is in sunshineos-wallpapers), `Sunshine` shipped as a file, the broken `SunshineOS` art regenerated, the Sun list printed before the custom logos.

**Following steps:** None.

## [LAPTOP-TAK0]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak]-[2026-12-22]-[Release the day's commits in sunshine-base]-[sunshine-base 0.9-83: Priorus installer, Eirwen boot and catalogue changes]:

Built from `main`, so it carries the Priorus, Eirwen and catalogue commits that 0.9-82 left out.

**Tests:** `pytest test` in the builder container; package diff against 0.9-82; signed download in a clean container.

**Results:** See the release. No VM or ISO run.

**Dependencies:** The Priorus packages already in `repo-2026d`.

**Following steps:** VM install of a Priorus and an Eirwen system.

## [LAPTOP-TAK0]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak]-[2026-12-22]-[fastfetch]-[reversible add-on]:
`sunshine-fastfetch` 3.0.0 adds the Sun logos on top of stock `fastfetch` through one link, removed with the package. `sunshine-base` 0.9-84 no longer injects anything; `sunshine-update` installs the add-on once.
**Tests:** unit tests for the launcher, the package and the install script; package install and removal in a container.
**Dependencies:** `fastfetch`; logo files from `sunshine-base`.
**Following steps:** None.
Pictures are chosen by asking the terminal for sixel support; `SunshineOS`, `Sunshine` and `Sunshine_OS` share one art.
Sol's default logo is the original SunshineOS art, shipped in the add-on until upstream fastfetch carries it.

## [LAPTOP-TAK0]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak]-[2026-12-22]-[fastfetch]-[removal respected]:
`sunshine-fastfetch` stays in the image package list. `sunshine-update` no longer installs it: while the add-on is absent and upstream fastfetch has no SunshineOS logo, it only makes that logo the default (`sunshine-fastfetch-default`).
**Tests:** `test_fastfetch_default`, package and stage tests. No ISO build.
**Dependencies:** `fastfetch`; the art from `sunshine-base`.
**Following steps:** check an installed system from the next ISO.

## [LAPTOP-TAK0]-[tak0dan]-[200241398+tak0dan@users.noreply.github.com]-[tak]-[2026-12-23]-[team A hardware]-[secure boot, live drivers, hybrid graphics, low memory]:
`sunshine-secureboot` setup/enroll/sign/reinstall/undo (sbctl, own keys, GRUB with modules inside, no shim lock, enrolment last) with a pacman re-sign hook, a `grub-install` wrapper and a doctor check; `sunshine-live-wifi` (Broadcom wl list from hwdetect); "open-source graphics only" boot entry (`driver=free`); `sunshine-gpu-order` (integrated card first for Hyprland on hybrid laptops); under 2.3 GB RAM the session starts Plasma with a notice; the matrix runner records boot time and memory.
**Tests:** test_secureboot, test_live_wifi, test_lowmem_session, test_boot_metrics, test_boot_menus; test/secureboot-vm.sh (OVMF Secure Boot).
**Dependencies:** `sbctl` (live medium and offline setup), `nvidia-prime`, `switcheroo-control`, `egl-wayland` on the medium.
**Following steps:** ISO rebuild; sunshine-base 0.9-90 to publish; real hardware not tested.
