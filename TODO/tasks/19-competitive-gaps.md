# Competitive gaps before the first published ISO

**Owner goal:** a published ISO that can stand next to EndeavourOS, CachyOS and Garuda Linux. Evidence and sources: `docs/COMPETITION.md`.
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

## Cheap ones (S): 1, 5, 6, 7, 8 (doc), 9, 10, 11, 12.

## Keep and promote (verified leads)

Starmap suns, restore points before updates, `sunshine-health`, `sunshine-migrate`, repo order, four-language tools, 24 s live boot (with the one-run caveat).

## Rules while closing gaps

- Only claim what a test run shows; keep the README label table and the site identical.
- Competitor facts need a source and a date; items marked "?" in `docs/COMPETITION.md` stay unclaimed until sourced.
- No benchmark numbers without the number of runs and the method.

[← task hub](README.md)
