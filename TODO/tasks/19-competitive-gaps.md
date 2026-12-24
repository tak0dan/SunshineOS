# Competitive gaps before the first published ISO

**Owner goal:** a published ISO that can stand next to EndeavourOS, CachyOS, Garuda Linux and Manjaro. Evidence and sources: `docs/COMPETITION.md`.
Effort: S under a day, M a few days, L a week or more.

## Do before release (ordered)

| # | Gap | Fix | Effort | Where |
|---|---|---|---|---|
| 1 | Installer shows ext4 first; competitors default to btrfs (CachyOS, Garuda) | Make btrfs the preselected filesystem, keep ext4/xfs selectable | S | Calamares `partition.conf` in `pkgs/calamares`, `profile/airootfs` Calamares config |
| 2 | No evidence from real Calamares installs | Run a small click-through matrix (Sol: btrfs, ext4, LUKS, BIOS, UEFI) and publish counts; fix defects found | M | `test/`, task 06 |
| 3 | Real hardware never tested | One run each on the owner's laptops (live boot, install, drivers, suspend); record in README | M | task 08, `README.md` Known limits |
| 4 | ISO size: 9 GB offline budget vs 3.2-3.9 GB | Decide: ship a small online ISO (about 3.9 GB, measured) as the default and the offline payload as a separate download | M | `tools/mkiso-profiles.sh`, `tools/offline-required.py`, `tools/release-budget.json` |
| 5 | Only the Sol and Priorus suns are stable | Release Sol only as "stable", list other suns as "preview" on the site and ISO menu | S | `README.md`, `pkgs/sunshine-starmap/flavors/*.json`, site |
| 6 | No performance kernel by default | Offer `linux-cachyos` (or zen) as a checkbox in the installer, default stays `linux`; reuse `sunshine-kernel` | S | `sunshine-kernel`, `pkgs/sunshine-starmap`, `catalogue/apps.toml` |
| 7 | Optimised repos hidden | Offer the CPU-detected CachyOS v3/v4 repo as an opt-in installer option with the CPU check already in `sunshine-repos` | S | `overlay/system/usr/local/bin/sunshine-repos` |
| 8 | One bootloader | Document GRUB-only as a decision, or add systemd-boot for UEFI later; do not claim a choice | S (doc) / L (feature) | `README.md`, Calamares `bootloader.conf` |
| 9 | No docs site, forum or chat | Publish the docs as pages (existing `docs/` + site), open GitHub Discussions, add a "report a problem" link in Welcome | S | site repo, `.github`, `sunshine-welcome` |
| 10 | No release cadence | Commit to a monthly or two-monthly ISO, a dated changelog, and one news channel (`sunshine-news` already reads it) | S | `docs/RELEASING.md`, `tools/release-notes.py` |
| 11 | Gaming is a script, not an install option | Add a "Gaming" option to the installer calling `sunshine-gaming install base`; mention `sunshine-game-run` in Welcome | S | `sunshine-gaming`, Calamares apps page |
| 12 | Hyprland needs the network at install | State it on the download page, or ship Hyprland offline | S (doc) | `README.md`, site |
| 13 | Secure Boot unsupported | Say so on the download page; plan shim or sbctl later | L | `sunshine-secureboot` |

## Added with the Manjaro comparison (see "What a finished Sunshine OS must have" in `docs/COMPETITION.md`)

| # | Gap | Fix | Effort | Where |
|---|---|---|---|---|
| 14 | No tested update stream (Manjaro stable branch) | Add a `testing` path for `[sunshine]` and promote after a fixed number of days; until then keep dated news and the hold-back list | M | `repo/`, `tools/`, `sunshine-news` |
| 15 | Recovery needs the live USB (CachyOS `cachyos-recovery`) | GRUB entry that boots into `sunshine-rescue` | S | `sunshine-rescue`, GRUB config in `overlay/` |
| 16 | No key-expiry warning (Manjaro keyring record) | `sunshine-health` checks the `[sunshine]` signing key and keyring expiry date | S | `sunshine-health`, `sunshine-keyring-ensure` |
| 17 | Locale and keyboard not in install matrix (reported on Manjaro 26.1) | Add language/keyboard/timezone cases to the Sol matrix (gap 2) | S | `test/`, task 06 |
| 18 | Firewall and AppArmor default state unknown | Boot a built image and record `systemctl is-enabled` for the firewall and apparmor | S | `profile/packages.x86_64`, overlay services |
| 19 | No community or security process files | GitHub Discussions, issue templates, `SECURITY.md`, `CONTRIBUTING.md` | S | `.github/`, repo root |
| 20 | Benchmarks are one run | Five runs each, median and range, before any speed claim | M | `research/695-benchmark.md` |
| 21 | ISO has checksum only | Publish a detached signature next to `.sha256` | S | `tools/release-github.sh` |

## Cheap ones (S): 1, 5, 6, 7, 8 (doc), 9, 10, 11, 12, 15, 16, 17, 18, 19, 21.

## Keep and promote (verified leads)

Starmap suns, restore points before updates, `sunshine-health`, `sunshine-migrate`, repo order, four-language tools, 24 s live boot (with the one-run caveat).

## Rules while closing gaps

- Only claim what a test run shows; keep the README label table and the site identical.
- Competitor facts need a source and a date; items marked "?" in `docs/COMPETITION.md` stay unclaimed until sourced.
- No benchmark numbers without the number of runs and the method.

[← task hub](README.md)

## Status 2026-12-23 (finish branch, 2effb120)

Closed in the repository: 9 (SUPPORT, SECURITY, issue forms, docs index; Discussions and Pages are repository settings for the owner), 10 (`docs/RELEASE-POLICY.md`; no release history yet), 16 (doctor key-expiry check), 18 (firewall and AppArmor enabled by the installer, tests; not booted yet), 19 (`.github`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`), 15 (recovery entries exist: repair mode and Live Rescue). 1 is a config default (btrfs). 8 is documented as GRUB-only.
Left: 2, 3, 17 (need VMs or real hardware), 4, 6, 7, 11 (installer options, not started here), 12, 13, 14 (staging repo needs the repository host), 20 (needs 5 benchmark runs), 21 (needs the site workflow to accept a `.sig` asset).
