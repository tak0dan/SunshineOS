# 550 - Whole-distro gap audit: Sunshine OS vs EndeavourOS, AthenaOS, Artix (2026-12-23)

Method: research only. Sunshine side from research/130, 135, 144, 360, 370, 390, 410, 440, 450, 460, ux-compare, perf, unpack-endeavouros, the README and the starmap flavor files. Competitor side from live official pages and shallow clones (EndeavourOS-ISO, EOS calamares fork, athena-nix/athena-iso, artools) read on 2026-12-23, plus GitHub release metadata. No ISO was downloaded or booted by me; nothing on the host was changed. Clones in /var/tmp/audit-distros were deleted at the end.
Garuda, Manjaro and CachyOS were NOT re-read this round; where they appear it is from earlier knowledge and marked "(memory)".

## 0. Facts that change the picture

- **AthenaOS is no longer an Arch ISO distro.** The Athena-OS/athena-iso repo (last push 2026-10-18) now contains the same tree as athena-nix: a NixOS flake with home-manager, roles (blue, red, bugbounty, cracker, forensic, malware, network, osint, web, mobile, dos, student), `aegis-nix`/`aegis-tui`, `athena-welcome`, a "pentesting-patched" `linux-aegis` kernel (pushed 2026-12-22). The latest ISO release is v26.03 (1.8 GB, 2026-03-30); the site says "Arch/Nix" and "Chaotic and Nixpkgs" but the build tree is Nix. So the fair comparison for Athena is Sunshine's **Polaris + Eirwen**, not Sol.
- **Artix** ships 4 inits (openrc, runit, s6, dinit) and no systemd, weekly ISOs, official release 2026-11-04 (Plasma Wayland default), base ISO 1.2 GB, DE ISOs 2.0-2.2 GB, community ISOs 4.2 GB. Its own repos ([system]/[world]/[galaxy], gremlins = testing).
- **EndeavourOS** latest ISO "Titan Nova" 2026.08.15, 3.63 GiB (site). The ISO repo and calamares fork are pushed in the last 3 days (Dec 20) so development is alive; the ISO itself is 4 months old (cadence is slow, 2-4 ISOs a year). Ships dracut, systemd-boot default or GRUB, firewalld, eos-hwtool, Welcome, yay, nvidia-open, reflector + rate-mirrors, power-profiles-daemon. No tuning layer, no snapshots, no rescue system (research/unpack-endeavouros.md, verified from the 2026.08 ISO).
- **Sunshine's own latest ISO** (release-2026c/.../sunshineos-2026.12.22-x86_64.iso) is **5.0 GB**; the README still says "about 2.9 GB". That is the largest in this comparison (EOS 3.63, Athena 1.8, Artix 1.2-4.2).

## 1. Where Sunshine already wins

| Area | Sunshine | Best competitor | Evidence |
|---|---|---|---|
| Recovery | `sunshine-rescue` (LUKS, btrfs @, ext4, XFS), bundled rescue image in GRUB, `sunshine-boot-repair`, `sunshine-doctor --fix`, self-repair/boot guard | EOS: none; Artix: wiki only; Athena: Nix generations only | 135, 210-360, self-repair.md |
| Restore points | snapper + snap-pac + grub-btrfs, "system from before the last update" entry; ext4 gets Timeshift copy | EOS none, Artix none, Athena: NixOS generations (strong, but only on Eirwen-like systems) | 360 "What did not break" |
| Update safety | preflight, one retry with cause, Arch-news stop, pacman guard, snapshot around every update, kernel/NVIDIA mismatch stop | EOS `eos-update` (similar checks but no snapshots) | unpack-endeavouros |
| Installer scope | Calamares with upgrade-in-place page, offline install + "Finish now", swap/DB pages, disk guard, preflight, repair mode, text installer, 301/301 matrix cases (130) | EOS has online/offline + bootloader choice; Artix has Calamares on graphical ISOs only | 130, 360 |
| Editions ("suns") | 10 flavors: Sol/Eliz/Polaris/Betelgeuse/Capella/Canopus/Sirius/Eirwen/Priorus/Midra, one ISO | EOS: DE choice only; Artix: DE x init matrix; Athena: roles | starmap/flavors |
| Tuning | `sunshine-performance` (zram, sysctl, schedulers, earlyoom, ananicy), `sunshine-gaming` | EOS: defaults only | perf.md |
| Crypto/boot | PQ crypto profiles (hybrid/strict/compat, tested on Arch and Debian containers, 45 tests), boot guard, LUKS prompted once | nobody has an equivalent | 144, 135 |
| Declarative option | Eirwen = NixOS `configuration.nix` (no flakes, readable), Sirius = declarative.toml | Athena: flakes + home-manager (harder) | starmap |
| Tools breadth | doctor, fix-pacman, cleanup, diagnose, kernel manager, drivers, desktops, Store, Welcome, uk strings | EOS: Welcome + eos-* scripts | ux-compare |
| Docs | FIRST-AID EN+UK, README, ARCHITECTURE, MANIFESTO | EOS discovery site, Artix wiki (both larger) | README |
| Ukrainian | updater + docs in Ukrainian | none of the three | ux-compare |

## 2. Where Sunshine loses

| Area | Gap | Competitor reference |
|---|---|---|
| **Stability proof** | Latest published ISO (13.4.8.1.17) failed the boot-guard step on ext4/BIOS (fixed in 135, in the 2026.12.22 ISO but only matrix-tested at the text-installer level); Calamares GUI break tests keep finding MEDIUM bugs each round (360: Hyprland keyboard layout, 2 GiB no shell). Midra preview, Eirwen alpha, Sirius alpha. Matrix 440 has only 2 results so far. | EOS: boring, mature ISO; Artix weekly tested ISOs |
| **ISO size** | 5.0 GB; README says 2.9 GB (wrong). Slow download, USB needs 8 GB, VM RAM. | EOS 3.63, Artix 1.2-2.2, Athena 1.8 |
| **Boot time / RAM** | Never measured (perf.md: "nothing booted or benchmarked"). 2 GiB RAM installed Hyprland has no shell (360 B3; only a restarter shipped, root cause unknown). | EOS min 4 GB RAM stated; Artix lowmem ISO boots in 300 MB |
| **Secure Boot** | README: "Secure Boot must be disabled". No shim/sbctl/MOK path. | Athena/NixOS: lanzaboote option; EOS: also none, but widely known; CachyOS/Garuda: sbctl guide (memory) |
| **Init choice** | systemd only. No OpenRC/runit/dinit/s6 option. | Artix: all four |
| **Bootloader choice** | GRUB only (+ systemd-boot only for the rescue entry) | EOS: systemd-boot default or GRUB or none |
| **Hardware** | NVIDIA via `sunshine-drivers`, but no live-boot nouveau/NVIDIA resolver: EOS ships a boot option `nouveau-boot` and a service that installs matching open/closed modules per GPU generation, and a Broadcom-WL prompt in the live session. Hybrid graphics (PRIME) only after install. Wifi firmware relies on `linux-firmware` + broadcom prompt not verified in the live image. | EOS iso CHANGELOG (Ganymede, Titan Nova entries) |
| **Release cadence** | ISO rebuilds are manual and each needs a break-test round; no weekly/automated ISO, no stable-vs-testing ISO channel. | Artix weekly + gremlins; EOS several/year |
| **Package repo trust** | Own repo signed with key 2026-C (good), but the key history had an exposed passphrase in the public repo (older key, TODO); `[chaotic-aur]` is in the default pacman.conf (third-party, same trust as EOS using it optionally; Athena links to Chaotic too). | Artix/EOS: single signing team keyring |
| **Documentation/community** | No forum, wiki or news feed; system does not point to FIRST-AID; no What's-new/changelog window; log tool has no section choice and redaction leaks (ux-compare). | EOS forum + news + log tool; Artix wiki, forum, IRC, Telegram, status page |
| **Accessibility** | Only the stock archiso speech boot entry (`02-archiso-speech-linux.conf`, espeak/brltty not in packages.x86_64 as far as grep shows); no Orca on live ISO; no high-contrast, no screen-reader path documented. Artix ships an a11y MATE ISO (2026-05-17). | Artix mate-a11y |
| **i18n** | Updater strings: English + Ukrainian only. Calamares inherits upstream translations; tools, Welcome, Store, doctor are English/Ukrainian. | EOS Welcome has many translation files and a language button |
| **Pentest depth vs Athena** | Polaris: XFCE + nmap/wireshark/metasploit/ghidra + BlackArch repo at first update + Tor/kill switch + lab mode. Athena: 12 role bundles, own pentest kernel (linux-aegis), nist-feed, htb-toolkit, `aegis` TUI. Polaris tools need network, not available offline. | athena-nix modules/cyber/roles |
| **Tools GUI parity** | Terminal y/N questions in update (ux-compare); no GUI progress; no channel picker; doctor asks two optional y/N in the guided flow (360 N4). | Garuda Assistant, CachyOS Hello/Kernel Manager, EOS Welcome (memory) |
| **Offline resilience** | Offline "Finish" works, but Polaris/Eliz extras need network; "repair offline ends fast with a clear message" still NOT TESTED (360 3c). | EOS offline ISO installs the whole DE set |
| **Midra/Priorus vs Redcore** | Priorus is Arch base + Portage with UNSANDBOXED builds (no sandbox package); Midra only a roadmap entry (preview, boot test not run, push to main refused). | Redcore is real Gentoo binary distro (memory) |

## 3. Ranked top 15 improvements that fit in the remaining hours

Sizes: S = under 1 h, M = 1-3 h, L = 3-6 h. "Owner" is the area to touch (file names confirmed where I could, otherwise the repo/area).

| # | Improvement | Size | Files / area | Why now |
|---|---|---|---|---|
| 1 | **Rebuild ISO from current main and run one full Calamares-GUI break round** (UEFI btrfs, BIOS ext4, LUKS, offline) with the fixes of 370/390 inside; verify handoff 0.4.5, calamares 3.4.2-24+, sunshine-kbd-layout, shell-watch are in the image | L | build.sh, make-iso.sh, test/qvm.py, research/440-* | Stability is the stated goal; every round so far found a MEDIUM |
| 2 | **Shrink the ISO** below 4 GB: audit squashfs for live-only/duplicate packages (zstd level, drop docs/locales/firmware not needed live, move Hyprland dots and big apps to the install step), drop extra kernels; report size per layer | M | profile/packages.x86_64, profile/airootfs, profiledef.sh (mksquashfs opts), research/perf.md | 5.0 GB loses to all three; also fixes README claim |
| 3 | **Fix README/site facts**: ISO size, Secure Boot status, edition stability labels (Eirwen alpha, Midra preview), 4 compression formats on the site | S | README.md, README.uk.md, sunshineos-site | Honesty is part of beating Artix/EOS pages |
| 4 | **Secure Boot guided path**: `sunshine-secureboot` that detects state, installs sbctl, enrols keys, signs GRUB/kernel and re-signs via pacman hook; Calamares notice when SB is on | L | new tool in sunshine-tools, overlay hook, Calamares finish note (patch 0014 mechanism), docs | Largest hardware-compat gap vs NixOS/Athena; Windows dual-boot users hit it |
| 5 | **Live NVIDIA/nouveau + Broadcom resolver** (EOS pattern): boot entry `nouveau-boot`, a service that reads the PCI id and offers open/closed module, Broadcom-WL prompt on the live session; reuse `sunshine-hwdetect` | M | sunshine-hwdetect, sunshine-drivers, profile/efiboot + grub entries, airootfs systemd units | Black screen on NVIDIA live boot is the classic first-impression failure |
| 6 | **GUI/notification progress for `sunshine-update`** (no y/N in the guided flow, notification result, news/changelog link) | M | sunshine-update-run, sunshine-update-notifier, Welcome tile, i18n/uk.tsv | Closes the Garuda/CachyOS tools-quality gap visibly |
| 7 | **"What's new" + news feed in Welcome** (JSON from the site, shown after update, Arch manual-intervention news already parsed) | M | sunshine-toolbox-qt Welcome, sunshineos-site (news.json) | EOS has it; cheap community feature |
| 8 | **Cold-boot and RAM measurement + 2 GiB shell fix**: `systemd-analyze` and `free` for live and installed, in the test runner; find the real cause of the missing quickshell at 2 GiB; if not fixable, auto-select Plasma below 3 GiB with a notice | M | test/qvm.py (add a metric step), sunshine-shell-watch, sunshine-hyprland-session, tools/sunshineos-edits.py | Boot time was never measured; low-RAM black screen is a MEDIUM open bug |
| 9 | **Accessibility baseline**: speech entry (espeak-ng, brltty, orca in live ISO), a documented screen-reader boot path, high-contrast/large-text toggle in Welcome, Calamares accessibility note | M | profile/packages.x86_64, profile/efiboot/loader/entries, syslinux/grub entries, FIRST-AID.md | Artix has an a11y ISO; cheap and credible |
| 10 | **Hybrid graphics (PRIME/Optimus) prepared at install**: detect hybrid, set `switcheroo`/prime-run, nvidia-open + modeset, write a test with fake lspci | M | sunshine-hwdetect, sunshine-drivers, hooks.sh/initcpio-dropins.sh | Laptops are the support-ticket generator |
| 11 | **Bootloader choice page** (GRUB default; systemd-boot offered on UEFI+ext4/btrfs without LUKS-GRUB) | L | calamares-sunshine modules (bootloader step), settings.conf, boot guard compat | EOS parity; only do it if #1 is green, else downgrade to documented "no" |
| 12 | **Service-manager honesty page + `sunshine-init` doc**: state that systemd is required (tools, snapper, greeter), link Artix for OpenRC/runit; add a Welcome FAQ and the Manifesto line | S | docs/FAQ, README, MANIFESTO.md | Better to decline openly than half-ship; costs 30 minutes |
| 13 | **Polaris/Athena parity bundle**: role meta packages (web, network, forensics, osint) installable offline from the repo, `sunshine-lab` roles list, apparmor/auditd profile and PQ strict profile enabled in Polaris | M | sunshine-edition-polaris, starmap polaris.json, sunshine-crypto-profile | Gives a real answer to Athena without a custom kernel |
| 14 | **Automated nightly ISO build + smoke test** (build in container, boot QEMU, check SUNSHINE_INSTALL_OK, publish to a "testing" channel, only promote after a break round) | L | build.sh, test/run_install_matrix.py, release-2026c scripts, repo channel | Gets closer to Artix weekly/gremlins model; can start with build only |
| 15 | **Translations pass**: extract tool strings to the same tsv mechanism for Spanish/German/French (machine-translated, tagged unreviewed), language button in Welcome | M | overlay/system/usr/share/sunshine/i18n/*.tsv, Welcome | i18n gap vs EOS; Valencian/Spanish fits the owner's audience |

Order logic: 1-3 make the claim "stable" true and visible; 4-5, 8, 10 remove first-boot failures on real hardware; 6-7, 9, 15 are tool-quality wins; 11, 13-14 are optional if time remains.

## 4. Honest "cannot beat in this time"

- **Alternative inits (OpenRC/runit/s6/dinit)**: Artix owns this (own repos, init scripts, AURIS, 4 ISOs). Sunshine's tools, snapper, greeter and polkit flows assume systemd. Decline openly (#12). Possible long term: an Artix-compatible flavor, not in 20 h.
- **Weekly tested ISOs and mirrors network**: Artix has 15+ mirrors and weekly builds; EOS has 26 mirrors and torrents. Sunshine uses GitHub releases/site. Only #14 starts this.
- **Community, forum, wiki, IRC/Telegram, years of Arch Wiki-grade docs**: not buildable in hours. Partial: news feed (#7), first-aid (#3).
- **Pentest depth of Athena** (own patched kernel, 12 roles, HTB toolkit, years of curation): Polaris can match the tool list at best (#13), not the kernel.
- **Real hardware validation** (Secure Boot, hibernation, hybrid GPU, Broadcom, Wi-Fi): only QEMU is available; the claims need real laptops. Say "tested in VM only".
- **Garuda/CachyOS performance claims** (v3/v4 optimized repos, BORE kernel, benchmarks): needs a build farm and measurement; the audit has none. Do not claim faster than them.
- **Redcore parity for Midra/Priorus**: needs a real Gentoo binhost, sandbox and weeks of testing. Keep Midra preview, Priorus beta with the sandbox gap documented.
- **Eirwen stable**: NixOS-as-primary needs Nix store handling in the installer; keep alpha.
- **Beating EOS ISO simplicity at 5 GB**: even after #2 expect about 4 GB.

## 5. Evidence and hygiene

External sources (public, read-only): endeavouros.com (home, download), github.com/endeavouros-team (EndeavourOS-ISO CHANGELOG, packages.x86_64, org repo push dates), athenaos.org, github.com/Athena-OS (athena-iso, athena-nix, linux-aegis, release list), artixlinux.org (home, download.php), iso.artixlinux.org/isos.php (ISO list and sizes), gitea artools clone. The Artix `artix-iso` repo needs a login and was not cloned. Disk used by clones about 77 MB; removed at the end. No ISO downloaded, no host changes, no keys, nothing published.
Not verified: Garuda, Manjaro, CachyOS current state (memory only); Athena v26.03 contents (the release asset is 1.8 GB, not unpacked); exact EOS install-time options on the current Calamares build.
