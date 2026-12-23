# Sunshine OS against EndeavourOS, CachyOS and Garuda Linux

Status: gap analysis, 2026-12-23. Claims about other distributions carry a source and its date; claims about Sunshine OS were checked in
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
| S  | this repository: README.md, docs/EDITIONS.md, docs/ROADMAP.md, profile/packages.x86_64, profile/pacman.conf, tools/release-budget.json, overlay/system/usr/local/bin/sunshine-* | Sunshine OS facts |

Not reachable or without detail on 2026-12-23: DistroWatch (403), garudalinux.org and the Garuda wiki (no content or 404), EndeavourOS docs host
(DNS failure). Forum size, DistroWatch rank, and EndeavourOS/Garuda snapshot defaults are therefore **not verified** here.

## Feature matrix

yes = documented source or checked in repo; partial = exists with a stated limit; no = not found; ? = not verified.

| Capability | Sunshine OS | EndeavourOS | CachyOS | Garuda |
|---|---|---|---|---|
| Base / release model | Arch, rolling, own repo `[sunshine]` (S) | Arch rolling (E3) | Arch rolling (C1) | Arch rolling (G1) |
| Graphical installer | partial: Calamares (patched build) with Starmap page; no real click-through matrix (README Known limits) | yes: Calamares 26.03 (E2) | yes: Calamares plus CLI (C1) | yes: Calamares (G1 mentions installer disk/LUKS defaults) |
| Offline install | yes: payload on the ISO, "about 9 GB" budget (`release-budget.json`); but Hyprland is fetched online in the installer (README) | yes: offline installer (E2) | ? (C2 silent) | ? |
| Edition choices | yes: 8+ suns, 7 moons; only Sol and Priorus labelled stable (README) | partial: desktop choice at install; Budgie out for now (E3) | yes: 17+ desktops/WMs, one per install (C1, C2) | yes: 11 editions (G1) |
| Filesystems in installer | partial: ext4, btrfs, xfs; ext4 shown first (README) | partial: ext4, btrfs per README benchmark | yes: btrfs, xfs, ext4, f2fs, zfs per README benchmark; wiki: "any" (C2) | partial: btrfs only per README benchmark |
| Bootloaders | partial: GRUB (UEFI + syslinux BIOS); no choice | yes: systemd-boot default, GRUB, none (E1) | yes: Limine, systemd-boot + rEFInd, GRUB (C2) | partial: GRUB per README benchmark; G1 links a GRUB LUKS2 discussion |
| Full-disk encryption | yes: LUKS, one passphrase (README) | ? | ? | yes: LUKS2 with argon2 (G1) |
| Secure Boot | no: explicitly unsupported (README, `sunshine-secureboot`) | ? | ? | ? |
| Driver / hardware detection | yes: `sunshine-drivers` + `sunshine-hwdetect` (NVIDIA open, PRIME, Broadcom, VM tools); VM-tested only (task 08) | yes: `eos-hwtool`, drivers installed for all GPUs (E2) | yes: chwd (CachyOS tool; first-hand page not fetched) | ? |
| Kernel choice | partial: `sunshine-kernel` installs linux, lts, zen, hardened, rt, cachyos from enabled repos; default is plain `linux` (profile/packages.x86_64) | partial: stock Arch kernel (E3 mentions Linux 7.1) | yes: tuned default plus ~10 variants (C4) | yes: `linux-garuda` (G1) |
| Scheduler tuning (BORE, sched-ext) | partial: `sunshine-performance scx` switches sched_ext only on a kernel that has it; default off | no | yes (C1, C4) | partial: EEVDF-based kernel (G1) |
| Optimised x86-64-v3/v4/znver4 repos | partial: optional via `sunshine-repos` (CachyOS repos, CPU check), off by default | no | yes, default (C3) | ? |
| Snapshots / rollback | yes on btrfs: snapper, grub-btrfs, btrfs-assistant, Timeshift; restore point before updates; `sunshine-bootguard` rollback VM-tested only | ? | ? (C2 silent) | ? (G1 silent) |
| Gaming setup | yes: `sunshine-gaming`, `sunshine-game-run`, gamemode, mangohud, Steam in image; no custom Proton | no (not documented in sources) | yes: gaming meta + applications, `game-performance`, `proton-cachyos` (C5) | yes: Dr460nized-gaming edition (G1) |
| Update tooling / news | yes: `sunshine-update`, `sunshine-news` (Sunshine and Arch news), pacman guard, pacnew handling, downgrade | ? | partial: Package Installer 2.0 (C6) | partial: Garuda Toolbox (G1) |
| Repair / recovery | yes: `sunshine-rescue`, `sunshine-fix`, health checks with reasoning, migration/convert-any-Arch | ? | partial: `cachyos-recovery` (C7, unverified) | ? |
| Welcome / assistant | yes: Sunshine Welcome, Toolbox, Starmap | yes: Welcome (E1) | yes: CachyOS Hello (C5) | yes: Toolbox (G1) |
| Terminal and theming defaults | yes: Sunshine palette across Plasma, terminals, SDDM, GRUB | ? | ? | ? |
| Localisation of own tools | yes: en, uk, es, fr (README, `catalogue/i18n`) | ? | ? | ? |
| Documentation | partial: 24 docs, 4 languages for README, no wiki/forum | ? | yes: wiki (C2-C5) | ? |
| Community / forum | no: GitHub only, one maintainer | yes: forum (E3 links) | ? | yes: forum (G1, G2) |
| Release cadence (2026) | no regular cadence; 13.4.8.1.17 published, RC unpublished (README) | Titan 2026-03-12, Titan Nova 2026-08-28 (E2, E3) | Jan, Jun, Nov 2026 ISOs at least (C6, C8) | Jan, Mar refreshes, Temeraire 2026-08-19 (G1, G2) |
| ISO size | published 4.71 GB; candidate 3.88 GB (benchmark) but offline payload makes the budget about 9 GB | 3.4 GB at Titan (E2); 3.90 GB measured in README | 3.23 GB measured in README | 3.56 GB measured in README |
| Live boot to desktop | about 24 s | about 96 s | about 90 s | about 90 s |
| Idle RAM (live) | 1271 MB | 1155 MB | 1045 MB | 1330 MB |

The last three rows are the repository's own one-run QEMU measurements (4 vCPU, 4 GB, no GPU), 2026-12-23. No variance data.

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
