# Sunshine OS against EndeavourOS, CachyOS, Garuda Linux and Manjaro

Status: gap analysis, 2026-12-23 (Manjaro added and earlier unverified cells re-checked the same day). Claims about other distributions carry a source and its date; claims about Sunshine OS were checked in
this repository (main at commit 3210c6b). Cells marked "not verified" could not be confirmed from a source that was reachable on this date
(several official pages gave 403/404 or no detail). No claim here says Sunshine OS is better than any of them. Benchmark numbers come from
the repository's own single-run QEMU test (`research/695-benchmark.md`, summarised in the README) and are orders of magnitude only.

## Sources

| Id | URL | What it gave |
|---|---|---|
| E1 | https://endeavouros.com/ | Titan Nova; bootloader choice systemd-boot (default), GRUB, or none; "Welcome" app |
| E2 | https://endeavouros.com/news/whats-new-in-endeavouros-titan-release (Titan, 2026-03-12) | Calamares 26.03.1.3, offline installer, `eos-hwtool` GPU driver tool, ISO grew from about 3 GB to 3.4 GB |
| E3 | https://linuxiac.com/endeavouros-titan-nova-refreshes-the-iso-ahead-of-the-wayland-based-triton/ (2026-08-28) | Titan Nova: Calamares 26.03, Linux 7.1, Plasma 6.7, Budgie removed for now, live ISO moves to Wayland with Triton |
| C1 | https://cachyos.org/ | Packages for x86-64-v3, v4 and Zen 4 with LTO (PGO/BOLT on core); EEVDF, BORE, sched-ext, BMQ, RT; Calamares and CLI installers; 17+ desktops/WMs |
| C2 | https://wiki.cachyos.org/installation/installation_on_root/ | UEFI: Limine, systemd-boot with rEFInd, GRUB; BIOS: GRUB or Limine; one desktop only; manual partitioning preferred |
| C3 | https://wiki.cachyos.org/features/optimized_repos/ | `cachyos-v3/v4/znver4` repos plus `-core-` and `-extra-` variants; `cachyos-repo.sh` detects CPU; "5%-20%" v3 uplift is the wiki's claim; Intel 12th gen+ treat as v3 |
| C4 | https://wiki.cachyos.org/features/kernel/ | `linux-cachyos` default (Clang, ThinLTO, AutoFDO), bore, bmq, deckify, eevdf, lts, hardened, rc, server, rt-bore |
| C5 | https://wiki.cachyos.org/configuration/gaming/ | `cachyos-gaming-meta`, `cachyos-gaming-applications`, `game-performance`, `proton-cachyos` |
| C6 | https://www.linuxtoday.com/blog/cachyos-november-2026-iso-release-brings-cachyos-package-installer-2-0/ (2026-12-03) | November 2026 ISO, Package Installer 2.0 (the same page says kernel 6.18 LTS; a search summary of Phoronix says 7.3.5: conflicting, not used) |
| C7 | https://phoronix.com/news/CachyOS-November-2026 (via search summary only; page returned 403) | `cachyos-recovery` environment, EAC support: not verified first-hand |
| C8 | https://linuxjournal.com/content/cachyos-june-2026-iso-released-hyprland-noctalia-faster-performance-and-smarter-system and https://cachyos.org/blog/2601-january-release/ | June 2026 and January 2026 ISOs (search summaries): release cadence is several ISOs a year |
| G1 | https://forum.garudalinux.org/t/garuda-linux-temeraire-260819/48606 (2026-08-19) | 11 editions, default kernel `linux-garuda` (CachyOS-based, EEVDF) replacing linux-zen, LUKS2 with argon2, Garuda Toolbox replaces legacy tools; "more than a year since the last major release" |
| G2 | https://linuxiac.com/garuda-linux-publishes-first-iso-refresh-of-2026-with-nvidia-590-drivers/ and forum "ISO Release: 260115/260308/260309" | ISO refreshes in 2026 (Jan, Mar) between majors |
| M1 | https://forum.manjaro.org/t/manjaro-26-1-bian-may-released/189526 (26.1.0 on 2026-08-12; 26.1.3 on 2026-10-28) | GNOME, KDE Plasma, Xfce, each Full or Minimal plus LTS-kernel variants; Calamares; kernel 7.1 with 6.18 LTS and 6.12 LTS ISOs; Plasma 6.7, GNOME 50, Xfce 4.20; reported install issues (keyboard layout reverts, minimal ISO ignores GRUB locale/timezone, encrypted btrfs GNOME VM hung at Plymouth, TPM2 LUKS needs manual steps) |
| M2 | https://manjaro.org/products/download/x86 (2026-12-23) | Official: KDE Plasma, Xfce, GNOME 26.1.0; community: Cinnamon, i3, Sway (Cinnamon/i3 still 25.0.3); ISO sizes not listed |
| M3 | https://wiki.manjaro.org/index.php/Switching_Branches (search summary; page body not fetched) | Branches unstable, testing, stable; switched via pacman-mirrors; stable gets packages after a testing period of roughly two weeks |
| M4 | https://forum.manjaro.org/t/stable-update-2026-10-28-plasma-6-75-gnome-50-5-cosmic-1-9-0/190850 and 2026-08-06 stable update | Stable updates published every one to three weeks in 2026; posts flag manual interventions; Pamac still in recommended workflow (dry-run advice) |
| M5 | https://forum.manjaro.org/t/maintainer-pgp-keys-expired/76545 and https://forum.manjaro.org/t/manjaro-keyring-error-today-11-11-2024/170515 | Maintainer PGP key expiry (2021-08-02) and later keyring errors needing `pacman-key --init/--populate`; SSL certificate expiry on Manjaro infrastructure in 2015 (community thread); factual record of past incidents, not current state |
| M6 | https://forum.manjaro.org/t/package-manager-discussion-off-topic-for-stable-updates-thread/189180 | Pamac can crash on big updates; advice to update with pacman first |
| M7 | https://wiki.garudalinux.org/en/maintenance/restoring-snapshots/ (reached on retry) | Garuda: Snapper plus Btrfs Assistant, snapshot before each update, "Garuda Linux snapshots" GRUB entry, home and log excluded, Timeshift no longer used |
| M8 | https://discovery.endeavouros.com/ (reached on retry; Discovery wiki) and forum.endeavouros.com threads | EndeavourOS: documented Timeshift or snapper plus grub-btrfs setups; community-documented, not an installer default |
| M9 | https://phoronix.com/news/CachyOS-November-2026 (via search result: released 2026-11-22; cachyos-recovery, EAC v2 kernel, Package Installer 2.0) and https://linuxiac.com/cachyos-november-2026-release-adds-easy-anti-cheat-support/ | Confirms C7 second-hand; ISO kernel version still conflicting (7.3.5 vs 6.18 LTS) |
| S  | this repository: README.md, docs/EDITIONS.md, docs/ROADMAP.md, profile/packages.x86_64, profile/pacman.conf, tools/release-budget.json, overlay/system/usr/local/bin/sunshine-* | Sunshine OS facts |

Re-check result: the Garuda wiki restore page (M7) and the EndeavourOS Discovery wiki (M8) were reached through search; CachyOS Phoronix (M9) appears in search with a date but its page still returns 403, so its details are second-hand. DistroWatch returned no usable content; **DistroWatch rank is not verified**. The Manjaro wiki main page and MHWD page returned 404 on direct fetch; Manjaro wiki claims come from search summaries (M3) and are marked as such. Manjaro ISO sizes, offline/online installer mode and Timeshift defaults could not be confirmed: marked '?'.

## Feature matrix

yes = documented source or checked in repo; partial = exists with a stated limit; no = not found; ? = not verified.

| Capability | Sunshine OS | EndeavourOS | CachyOS | Garuda | Manjaro |
|---|---|---|---|---|---|
| Base / release model | Arch, rolling, own repo `[sunshine]` (S) | Arch rolling (E3) | Arch rolling (C1) | Arch rolling (G1) | Arch-based with own delayed branches: unstable, testing, stable (M3); stable updates every 1-3 weeks (M4) |
| Graphical installer | partial: Calamares (patched build) with Starmap page; no real click-through matrix (README Known limits) | yes: Calamares 26.03 (E2) | yes: Calamares plus CLI (C1) | yes: Calamares (G1 mentions installer disk/LUKS defaults) | yes: Calamares (M1); install issues reported on 26.1 (M1) |
| Offline install | yes: payload on the ISO, "about 9 GB" budget (`release-budget.json`); but Hyprland is fetched online in the installer (README) | yes: offline installer (E2) | ? (C2 silent) | ? | ? |
| Edition choices | yes: 8+ suns, 7 moons; only Sol and Priorus labelled stable (README) | partial: desktop choice at install; Budgie out for now (E3) | yes: 17+ desktops/WMs, one per install (C1, C2) | yes: 11 editions (G1) | yes: official KDE, Xfce, GNOME (Full/Minimal, LTS variants); community Cinnamon, i3, Sway (M1, M2) |
| Filesystems in installer | partial: ext4, btrfs, xfs; ext4 shown first (README) | partial: ext4, btrfs per README benchmark | yes: btrfs, xfs, ext4, f2fs, zfs per README benchmark; wiki: "any" (C2) | partial: btrfs only per README benchmark | ? |
| Bootloaders | partial: GRUB (UEFI + syslinux BIOS); no choice | yes: systemd-boot default, GRUB, none (E1) | yes: Limine, systemd-boot + rEFInd, GRUB (C2) | partial: GRUB per README benchmark; G1 links a GRUB LUKS2 discussion | partial: GRUB seen in M1 threads; choice not verified |
| Full-disk encryption | yes: LUKS, one passphrase (README) | ? | ? | yes: LUKS2 with argon2 (G1) | partial: LUKS on btrfs reported in use; TPM2 unlock needs manual steps with mkinitcpio 42+ (M1) |
| Secure Boot | no: explicitly unsupported (README, `sunshine-secureboot`) | ? | ? | ? | ? |
| Driver / hardware detection | yes: `sunshine-drivers` + `sunshine-hwdetect` (NVIDIA open, PRIME, Broadcom, VM tools); VM-tested only (task 08) | yes: `eos-hwtool`, drivers installed for all GPUs (E2) | yes: chwd (CachyOS tool; first-hand page not fetched) | ? | yes: MHWD (Manjaro Hardware Detection), driver removal/downgrade via `mhwd` (M3 search summary) |
| Kernel choice | partial: `sunshine-kernel` installs linux, lts, zen, hardened, rt, cachyos from enabled repos; default is plain `linux` (profile/packages.x86_64) | partial: stock Arch kernel (E3 mentions Linux 7.1) | yes: tuned default plus ~10 variants (C4) | yes: `linux-garuda` (G1) | yes: kernel 7.1 default at 26.1.0 with 6.18 LTS and 6.12 LTS ISOs (M1); kernels managed in the Settings Manager (not fetched) |
| Scheduler tuning (BORE, sched-ext) | partial: `sunshine-performance scx` switches sched_ext only on a kernel that has it; default off | no | yes (C1, C4) | partial: EEVDF-based kernel (G1) | ? |
| Optimised x86-64-v3/v4/znver4 repos | partial: optional via `sunshine-repos` (CachyOS repos, CPU check), off by default | no | yes, default (C3) | ? | no (not found in sources) |
| Snapshots / rollback | yes on btrfs: snapper, grub-btrfs, btrfs-assistant, Timeshift; restore point before updates; `sunshine-bootguard` rollback VM-tested only | partial: documented Timeshift or snapper with grub-btrfs setups, not shown as installer default (M8) | ? (C2 silent) | yes: snapper + Btrfs Assistant, snapshot before each update, GRUB snapshot entry (M7) | ? (Timeshift in forum guides; ISO default not verified) |
| Gaming setup | yes: `sunshine-gaming`, `sunshine-game-run`, gamemode, mangohud, Steam in image; no custom Proton | no (not documented in sources) | yes: gaming meta + applications, `game-performance`, `proton-cachyos` (C5) | yes: Dr460nized-gaming edition (G1) | ? |
| Update tooling / news | yes: `sunshine-update`, `sunshine-news` (Sunshine and Arch news), pacman guard, pacnew handling, downgrade | ? | partial: Package Installer 2.0 (C6) | partial: Garuda Toolbox (G1) | partial: Pamac GUI (M4, M6); Pamac can crash on large updates (M6); AUR via Pamac (not fetched) |
| Repair / recovery | yes: `sunshine-rescue`, `sunshine-fix`, health checks with reasoning, migration/convert-any-Arch | ? | yes: `cachyos-recovery` bootloader/UEFI environment, works with LUKS (M9, second-hand) | ? | ? |
| Welcome / assistant | yes: Sunshine Welcome, Toolbox, Starmap | yes: Welcome (E1) | yes: CachyOS Hello (C5) | yes: Toolbox (G1) | ? (Manjaro Hello exists; not fetched) |
| Terminal and theming defaults | yes: Sunshine palette across Plasma, terminals, SDDM, GRUB | ? | ? | ? | ? |
| Localisation of own tools | yes: en, uk, es, fr (README, `catalogue/i18n`) | ? | ? | ? | ? |
| Documentation | partial: 24 docs, 4 languages for README, no wiki/forum | ? | yes: wiki (C2-C5) | ? | yes: wiki and forum (M3, M1) |
| Community / forum | no: GitHub only, one maintainer | yes: forum (E3 links) | ? | yes: forum (G1, G2) | yes: forum.manjaro.org (M1) |
| Release cadence (2026) | no regular cadence; 13.4.8.1.17 published, RC unpublished (README) | Titan 2026-03-12, Titan Nova 2026-08-28 (E2, E3) | Jan, Jun, Nov 2026 ISOs at least (C6, C8) | Jan, Mar refreshes, Temeraire 2026-08-19 (G1, G2) | 26.0 in Jan 2026, 26.1 on 2026-08-12, 26.1.3 on 2026-10-28 (M1); stable updates every 1-3 weeks (M4) |
| ISO size | published 4.71 GB; candidate 3.88 GB (benchmark) but offline payload makes the budget about 9 GB | 3.4 GB at Titan (E2); 3.90 GB measured in README | 3.23 GB measured in README | 3.56 GB measured in README | ? (not listed on M2) |
| Live boot to desktop | about 24 s | about 96 s | about 90 s | about 90 s | not measured |
| Idle RAM (live) | 1271 MB | 1155 MB | 1045 MB | 1330 MB | not measured |

The Manjaro column has no benchmark rows: not measured. The Sunshine OS and first three competitors' benchmark rows are the repository's own one-run QEMU measurements (4 vCPU, 4 GB, no GPU), 2026-12-23. No variance data.

## Manjaro: strongest and weakest points (sourced)

Strongest: delayed-branch model (unstable, testing, stable) gives a published testing window (M3); MHWD hardware detection with a known driver workflow (M3); tidy edition set of three official desktops with LTS-kernel variants (M1, M2); wiki and forum with regular, itemised stable-update posts every 1-3 weeks (M4); a very current base (kernel 7.1, Plasma 6.7, GNOME 50, M1).

Weakest (factual record only): past maintainer PGP key expiry in 2021 and recurring keyring errors needing manual `pacman-key` repair (M5); an SSL certificate expiry on its infrastructure in 2015 (M5, community thread); delayed repositories can break AUR packages built against newer upstream (user report, not official); Pamac crashes on large updates (M6); stable-update posts often require manual intervention (M4); 26.1 install issues reported in the release thread (M1); community editions lag (25.0.3 versus 26.1.0, M2). Manjaro does not advertise a built-in pre-update snapshot (not verified).

## Where Sunshine OS leads (verified in the repo)

- **Suns and moons / Starmap**: purpose-built editions with an installer page; the other three offer desktops or editions, not a layered purpose model. Quality caveat: only Sol and Priorus are `stable`.
- **Migration and add-ons**: convert-any-Arch (`sunshine-migrate`, `sunshine-converge`), `sunshine-upgrade`, `sunshine-repos` for optional repositories (CachyOS, Athena, Garuda, SteamOS).
- **Health with reasoning**: `sunshine-health`, `sunshine-diagnose`, `sunshine-sanity` with explanations; the other distros have not been shown to ship the equivalent (not verified).
- **Repository order** kept by one module (`repo_order.py`), with `[sunshine]` signed.
- **Restore points**: automatic btrfs restore point before updates, `sunshine-snapshot`, `sunshine-bootguard`.
- **Localisation** of its own tools in four languages.
- **Temple**: a TempleOS conversion CD; unique, but beta and not a competitive feature for the three-way comparison.
- Live image boots to the desktop in about 24 s in the repo's single QEMU run, against about 90 s for the three; treat as indicative only.

## Where it lags (honest)

1. **Hardware coverage**: no real-hardware test at all (README); drivers, hibernation, bootguard are VM-only (task 08).
2. **Performance kernel and optimised repos**: default is stock `linux`; v3/v4 repos and scx are opt-in; no tuned kernel of its own. CachyOS ships these by default (C1, C3, C4); Garuda ships a CachyOS-based kernel (G1).
3. **Installer maturity**: Calamares break rounds still found medium defects; install matrix incomplete (3 of 300 cases on the candidate ISO); one bootloader; ext4 is shown first; no f2fs/zfs; Secure Boot unsupported; Hyprland needs the network.
4. **Install size**: README's 9 GB offline budget against 3.2 to 3.9 GB ISOs of the others; an 8 GB stick is not enough once the offline payload ships.
5. **Docs**: no wiki, no FAQ site beyond README and docs/; CachyOS has a wiki (C2-C5).
6. **Community**: no forum or chat; no issue-response process documented.
7. **Testing breadth**: only Sol and Priorus stable; eight suns dilute the testing.
8. **Release cadence**: none; the other three published roughly 2-4 images in 2026 (E2, E3, C8, G1, G2).
9. **Gaming**: no Proton build, no gaming "meta" package as one install; `sunshine-gaming` is a script.

## What a finished Sunshine OS must have

Checklist derived from the strongest point of each rival (EndeavourOS: plain Arch, polished Calamares, Welcome, forum; CachyOS: tuned kernel and repos, gaming, recovery environment, wiki; Garuda: snapshot before every update with a GRUB entry, one-click Assistant; Manjaro: tested delayed branches, MHWD, wiki and forum). Status: done = verified in this repository; partial = exists with a limit; missing = not found. "Done" never means tested on real hardware (README Known limits).

| Area | Item (rival it comes from) | Status | Evidence | Cheapest way to close |
|---|---|---|---|---|
| Installer | Calamares offline install (EndeavourOS, Manjaro) | done | offline payload, `release-budget.json` | none |
| Installer | Click-through proof on btrfs, ext4, LUKS, BIOS, UEFI | partial | 3 of 300 cases on candidate ISO | run the small Sol matrix, publish counts (gap 2) |
| Installer | Sensible default filesystem (CachyOS, Garuda: btrfs) | done (config) | `partition.conf` `defaultFileSystemType: btrfs`; `test_installer_defaults.py`; not click-tested on a new ISO | re-measure on the next ISO |
| Installer | Locale, keyboard, timezone carried into the installed system (Manjaro 26.1 had reports, M1) | ? | not checked in the repo | add the case to the install matrix |
| Installer | Bootloader choice (EndeavourOS, CachyOS) | partial | GRUB only, stated in README Known limits | decision: GRUB-only for now (gap 8); a second loader is L |
| Hardware | Automatic GPU driver detection (EndeavourOS `eos-hwtool`, Manjaro MHWD, CachyOS chwd) | partial | `sunshine-drivers` plan tested for NVIDIA Turing/older/hybrid/zen-DKMS, AMD, Intel, VM (`test_drivers_plan.py`, 2effb120); installer runs it (`shellprocess-drivers.conf`) and first-update repeats it; no real-hardware run | one run on each of the owner's laptops (gap 3) |
| Hardware | Kernel choice with an LTS fallback (Manjaro, CachyOS) | done | `sunshine-kernel` installs linux, lts, zen, hardened, rt, cachyos | list it in Welcome |
| Hardware | Secure Boot | missing | `sunshine-secureboot` says unsupported | say so on the download page (gap 13); sbctl later |
| Update safety | Snapshot before updates and bootable rollback (Garuda) | partial | restore point, snapper, grub-btrfs; `sunshine-bootguard` VM-tested only | test rollback on real btrfs install; default btrfs |
| Update safety | Tested update stream (Manjaro stable branch) | missing | one `[sunshine]` repo, no staging; policy written honestly in `docs/RELEASE-POLICY.md` (2effb120) | publish a `testing` path and promote after N days (needs the repo host, not this repository) |
| Update safety | Known-breakage notices before updates (Manjaro stable posts, Arch news) | done | `sunshine-news`, pacman guard, pacnew handling | none |
| Update safety | Keyring and signing hygiene (Manjaro's key expiry record, M5) | done | `sunshine-keyring-ensure`, `sunshine-trust-repair`, signed `[sunshine]`; `sunshine-doctor` warns 30 days before a Sunshine signing key expires (`test_doctor_key_expiry.py`, 2effb120) | none |
| Recovery | Recovery environment bootable without the live USB (CachyOS `cachyos-recovery`) | done | GRUB entries on installed systems: "Sunshine OS: repair mode (text console)" (`etc/grub.d/11_sunshine_modes`, boots the installed kernel into the repair menu that runs `sunshine-rescue`/doctor/boot-repair) and safe graphics; plus "SunshineOS Live Rescue (last resort)" from `sunshine-rescue-boot` when the rescue image is on disk (`test_boot_menus.py`, `test_rescue_boot.py`); VM-tested only | none |
| Docs | Public wiki (CachyOS, Garuda, Manjaro, EndeavourOS Discovery) | partial | `docs/README.md` index in 4 languages, generated `docs/index.html` for GitHub Pages (`tools/build-docs-index.py`, 2effb120); not a wiki, and Pages must be switched on in repository settings | enable Pages from `main` `/docs` (owner) |
| Docs | Release notes per image | done | `tools/release-notes.py`, `docs/RELEASE-NOTES-*.md` | none |
| Community | Forum or chat, issue process | partial | `.github` issue forms (bug, feature, test report), `SECURITY.md` (private reporting), `SUPPORT.md`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md` (2effb120); no forum | enable Discussions and private vulnerability reporting in repository settings (owner) |
| Community | Welcome app with a report-a-problem link | done | Help & tips dialog has "Report a problem or ask (online)" to `SUPPORT.md` (2effb120) | none |
| Defaults | Tuned performance (CachyOS, Garuda) | partial | zram configured; kernel plain; v3 repos and scx opt-in | installer checkbox for `linux-cachyos` and v3 repos (gaps 6, 7) |
| Defaults | Gaming out of the box (CachyOS, Garuda) | partial | `sunshine-gaming` script; Steam in image | installer option (gap 11) |
| Defaults | Firewall and MAC on by default | done (by inspection and unit tests) | `ufw` and `apparmor` are in the image; installer enables `apparmor.service`, adds `lsm=...apparmor` to the kernel line and enables `sunshine-firewall-firstboot.service` (default deny incoming; KDE Connect and mDNS open; `test_security_defaults.py`, 2effb120); not booted on a built ISO yet. Stock Arch AppArmor ships few profiles | boot a built ISO and record `systemctl is-enabled ufw apparmor` and `aa-status` |
| Performance | Own measured numbers with runs and method | partial | one QEMU run each | repeat 5 runs, report median and range |
| Release | Regular cadence (all four) | partial | policy committed: dated ISO every 1-2 months, changelog per release, channel table (`docs/RELEASE-POLICY.md`, 2effb120); no release history yet | publish on schedule |
| Release | Checksummed downloads, signed packages | partial | `.sha256` per ISO, signed installer packages; detached ISO signature not done (the site workflow reads the release assets: coordinate before adding a `.sig` asset) | sign `.sha256` in `tools/release-github.sh` with the site side ready (S) |
| Release | Stable-only claims | partial | only Sol and Priorus stable | label rest "preview" (gap 5) |

Release gate suggestion: no published ISO until every "installer" and "update safety" row is done or partial with the limit stated on the download page.

## Priorities

See `TODO/tasks/19-competitive-gaps.md` for the actionable list with effort and file locations.

## Risks to avoid

- Marketing superlatives ("fastest", "lightest"): the benchmark is one QEMU run each; the README already says so.
- Quoting CachyOS performance gains ("5%-20%") as ours; they are the CachyOS wiki's claim for its own repos (C3).
- Publishing a "9 GB ISO" without saying why; competitors are about 3.2 to 3.9 GB.
- Calling suns "supported" that the README labels beta or alpha; keep the README label table identical to the site.
- Claiming Secure Boot, real-hardware, or btrfs-default support before they exist.
- Claiming features of other distributions that are marked "?" above: fill them only from a source.
- Staleness: all competitor data is from 2026-12-23 searches; re-check before publishing. Conflicting reports exist (C6 vs C7 for the CachyOS kernel version).
