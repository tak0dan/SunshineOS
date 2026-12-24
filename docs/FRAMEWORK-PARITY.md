# Update, repair and health: parity with other systems

Status: first version, 2026-12-24. Public documentation only. "Checked" = page fetched and read on this date. "Search only" = seen in a search summary, page body not read. "Not verified" = could not be confirmed.
Sunshine column = repo `main` at the time of cloning, found by file names and `grep`, **not behaviour-tested** (QA owns that). No claim says we are better or worse overall.

## Sources
| Id | URL | State |
|---|---|---|
| W1 | https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/repair-a-windows-image | checked (DISM) |
| W2 | https://support.microsoft.com/en-us/topic/use-the-system-file-checker-tool-to-repair-missing-or-corrupted-system-files-79aa86cb-ca52-166a-92a3-966e85d4094e | checked (SFC) |
| W3 | https://support.microsoft.com/en-us/windows/recovery-options-in-windows-31ce2444-7de3-818c-d626-e3b5a3024da5 | checked (recovery options) |
| W4 | https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-recovery-environment--windows-re--technical-reference (updated 2026-10-28) | checked (WinRE) |
| W5 | https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-re-troubleshooting-features | checked (Automatic Repair, failure flag) |
| W6 | https://learn.microsoft.com/en-us/windows/configuration/quick-machine-recovery/ (updated 2026-12-17) | checked |
| W7 | https://support.microsoft.com/windows/0c5ac9a2-1600-4539-b9d0-069e71f9040a | search only (MSDT/troubleshooter deprecation; final removal status not confirmed) |
| A1 | https://support.apple.com/guide/disk-utility/repair-a-storage-device-dskutl1040/mac | checked (First Aid) |
| A2 | https://support.apple.com/en-us/102518 | checked (macOS Recovery) |
| A3 | https://support.apple.com/en-us/104984 | checked (Time Machine) |
| A4 | https://support.apple.com/en-us/108382 | checked (Software Update; page says nothing on rollback) |
| A5 | https://support.apple.com/en-us/102551 | checked (restore with Migration Assistant) |
| U1 | https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/ | checked (do-release-upgrade) |
| U2 | https://manpages.ubuntu.com/manpages/noble/man1/needrestart.1.html | checked |
| U3 | https://github.com/canonical/ubuntu-drivers-common/blob/master/README | search only (README text via summary) |
| U4 | https://ubuntu.com/project/docs/contributors/debugging/apport/ | search only |
| U5 | https://wiki.ubuntu.com/RecoveryMode | checked, but covers only `root` and `network` entries |
| F1 | https://dnf-plugins-core.readthedocs.io/en/latest/system-upgrade.html | checked |
| F2 | https://www.freedesktop.org/software/systemd/man/latest/systemd.offline-updates.html | checked (the mechanism Fedora's offline updates use) |
| S1 | https://doc.opensuse.org/documentation/leap/reference/html/book-reference/cha-snapper.html | search only |
| S2 | https://kubic.opensuse.org/documentation/man-pages/transactional-update.8.html | search only |
| P1 | https://system76.com/support/articles/pop-recovery | search only (page itself not reachable from this machine) |
| P2 | https://www.github.com/pop-os/upgrade | search only |
| G1 | https://forum.garudalinux.org/t/garuda-assistant-testing-round-2/12146 and https://gitlab.com/garuda-linux/applications/garuda-assistant/-/merge_requests/4 | search only |
| G2 | https://wiki.garudalinux.org/en/maintenance/restoring-snapshots/ | via `docs/COMPETITION.md` M7 |
| E1 | https://discovery.endeavouros.com/endeavouros-tools/endeavouros-update-notifier/2021/03/ , https://discovery.endeavouros.com/pacman/automatically-ranking-the-mirror-list/2021/03/ | search only, 2021 pages |
| C1 | https://wiki.cachyos.org/ (Hello: tweaks, fixes, package install, mirrors) | search only; Hello's own page 404 |
| M1 | https://forum.manjaro.org/t/package-manager-discussion-off-topic-for-stable-updates-thread/189180 | via `docs/COMPETITION.md` M6 |

Not verified at all: `zypper verify` behaviour (no source reachable), Ubuntu recovery-menu entries other than root/network, Fedora's own offline-update page (bot wall), Garuda Assistant full feature list, CachyOS Hello full list, Manjaro tooling beyond Pamac. These rows say "not verified" instead of guessing.

## Matrix

Legend for Sunshine: **have** = tool exists; **part** = exists, narrower than the reference; **none** = nothing found.

### Updating
| Capability | Reference (source) | Sunshine today | Gap |
|---|---|---|---|
| Update before reboot, apply in a minimal boot (offline update) | systemd offline update: package manager stages files, symlink makes the next boot run `system-update.target`, reboot after success or failure; the service may take a snapshot and revert on failure (F2). `dnf system-upgrade download / reboot / log / clean` (F1) | `sunshine-update` (online, running system); no offline-boot mode found | **offline apply at boot** |
| Resume / diagnose an interrupted upgrade | `dnf system-upgrade log` lists boots where an upgrade was attempted (F1); F1 states nothing about rollback | `sunshine-update-run` has `partial_upgrade` state file (health spec) | resume + per-attempt log |
| Pre-upgrade checks with a go/no-go summary, third-party sources disabled | `do-release-upgrade` runs checks, shows summary, asks `Continue [yN]`; PPAs disabled during the upgrade (U1) | `sunshine-update` + `sunshine-pacman-guard`, `sunshine-preflight` packages exist; content not reviewed | summary + foreign-repo policy |
| Rollback of a bad update | Windows: uninstall updates in WinRE (W3); Windows point-in-time restore, 24H2+ (W3); openSUSE snapper undo / boot from snapshot (S1) | `sunshine-snapshot`, `sunshine-bootguard`, `sunshine-downgrade` (btrfs only for snapshots, VM-tested only per COMPETITION.md) | rollback on ext4/xfs, one-command "undo last update" |
| Service/library restart detection after update | needrestart lists daemons using upgraded libs and kernels; modes list / interactive / automatic; falls back to list when non-interactive (U2) | `sunshine-services`, `sunshine-reboot-recommended`; owner's host still showed "services use replaced libraries" | detector + safe auto-restart policy |
| Quality-update remediation from the vendor | Windows quick machine recovery: after repeated boot failures WinRE joins the network, scans Windows Update for a fix, applies it, retries; on by default for unmanaged Home/Pro (W6) | none | **cloud fix feed** (Sunshine channel "fix packs") |
| News / manual-intervention warning | not in Windows/macOS references; Arch news is a Sunshine feature (COMPETITION.md) | `sunshine-news`, `sunshine-interventions` | have |
| Mirror ranking and failover | EndeavourOS: `eos-rankmirrors` ranks EOS list, hook on package update; `reflector-auto` weekly for Arch (E1, 2021 pages) | `sunshine-mirrors` package, `sunshine-fix-pacman` | failover ladder, bundled static list |
| Update notifier on a timer | EndeavourOS `eos-update-notifier`, systemd user timer, configurable (E1) | `sunshine-update-check`, `sunshine-update-gui` | have (verify) |

### Repair
| Capability | Reference (source) | Sunshine today | Gap |
|---|---|---|---|
| Two-step system file repair: check, then repair from a source, with alternative sources | `DISM /ScanHealth`, `/CheckHealth`, `/RestoreHealth` with `/Source` list (first source holding the file wins) and `/LimitAccess` to skip Windows Update; Microsoft says run DISM first, then `sfc /scannow` (W1, W2) | `sunshine-health` checks pacman db, "missing package files"; fix ladders not yet defined | **verify installed files against package hashes, reinstall from ordered sources** (cache, mirror, other mirror, ISO payload) |
| Automatic repair of an unbootable system | Windows sets a boot status flag; if not cleared, next boot starts WinRE and Automatic Repair; fails to start if boot manager/BCD is damaged, then needs media (W5). WinRE starts after 2 failed boots, 2 unexpected shutdowns or Secure Boot error (W4) | `sunshine-bootguard` (VM-tested only), `sunshine-boot-rebuild` (not found on owner's PATH: the `sunshine-boot-rebuild: command not found` bug), `sunshine-rescue` from live USB | **boot-attempt counter + automatic fall back to previous kernel/snapshot** |
| Recovery environment on the disk | WinRE on its own partition so it works with an encrypted system partition (W4); macOS Recovery on disk, Internet Recovery as fallback (A2); Pop!_OS recovery partition (P1); CachyOS `cachyos-recovery` (COMPETITION.md C7, second-hand) | `sunshine-rescue-boot` (on-disk 1.1 GB rescue image, older installs only, per FIRST-AID.md); live ISO | rescue entry for every install, small |
| Network recovery as fallback | macOS Internet Recovery via Option-Command-R (A2); Windows cloud rebuild (W3, W4) | live ISO only | rescue that can fetch (Sunshine channel) |
| Disk First Aid | Disk Utility First Aid: checks volume, then container, then device; cannot detect all problems; failing disks are not repaired, advice is to back up and replace (A1) | `sunshine-fix storage`, SMART use in `sunshine-fix`/`sunshine-rescue`, `sunshine-btrfs-timers` (scrub), scheduled fsck in health | order volume > container > device, "back up and replace" verdict |
| Guided troubleshooters | Microsoft is retiring MSDT troubleshooters in favour of Get Help (W7, not confirmed final) | `sunshine-fix audio\|network\|display\|gpu\|storage\|all` | have; keep the ones that work offline |
| Boot menu / recovery menu | Ubuntu recovery mode: root shell, network (U5; other entries not verified) | GRUB; "safe graphics" entry (FIRST-AID.md) | menu of repair actions (not only a root shell) |
| Dependency verification of installed set | `zypper verify` (not verified, no source) | `pacman -Dk`-style checks inside health (not read) | not verified |

### Health, diagnostics, reports
| Capability | Reference (source) | Sunshine today | Gap |
|---|---|---|---|
| Crash and error reporting | Ubuntu apport collects crashes locally; sending is separate (whoopsie) and has a user setting; reports may hold private data (U4, search only, defaults disputed) | `sunshine-support` (report with personal data removed, manual) | local crash capture (coredump summary) without upload |
| Driver detection and install | `ubuntu-drivers devices` lists devices and candidate packages; `autoinstall` installs recommended (U3, search only; one Launchpad bug says `autoinstall` is deprecated) | `sunshine-drivers`, `sunshine-hwdetect` | have |
| Health overview with evidence | not in the references (no major tool shows reasoning per check) | `sunshine-health` 2.0: id, evidence, reasoning, severity, n/a reason, JSON (health-spec.md) | ahead on explainability; behind on auto-fix ladders |
| Deep scheduled checks | Windows/macOS: not found in the pages read | `sunshine-btrfs-timers` (scrub), health timer | weekly deep check incl. SMART |

### Restore points and reset
| Capability | Reference (source) | Sunshine today | Gap |
|---|---|---|---|
| Restore points | System Restore: system files and settings, personal files kept (W3, W4); Time Machine: hourly for 24 h, daily for a month, weekly after; oldest deleted when disk is full (A3); snapper pre/post snapshots around zypper, rollback by booting a snapshot (S1); Garuda snapshot around updates, GRUB entry, prompt to restore in Garuda Assistant (G1, G2) | `sunshine-snapshot`, `sunshine-snapper-tools`, grub-btrfs on btrfs; `sunshine-backup` (restic) | **restore points without btrfs** (rsync/hardlink), retention policy shown to the user |
| Reset keeping personal data | Windows Reset this PC: keep or remove files, apps removed; cloud variant (W3). Pop!_OS refresh install keeps /home, needs recovery partition updated first (P1, search only) | `sunshine-factory-reset` | verify it keeps /home and re-installs the package set; add "refresh" |
| Restore to a new machine | macOS Migration Assistant from a Time Machine backup (A5) | `sunshine-migrate`, `sunshine-backup` | have (test) |
| Boot-time rollback after a bad update | Windows "Go back" 10 days after an upgrade (W3) | `sunshine-bootguard` | have, widen |

### Arch-based assistants
| Tool | What is documented (source) | Notes |
|---|---|---|
| Garuda Assistant | Snapper tab, btrfs balance advice, disk-space view, prompt to restore the snapshot picked in GRUB (G1). Full list not verified | Btrfs-only; snapshot-centred |
| CachyOS Hello | "controls enhancements, applies fixes, installs packages", mirror sorting, update, optional services, Cachy Update toggle (C1, search only) | Exact fix list not verified |
| EndeavourOS | `eos-update-notifier`, `eos-rankmirrors`, `reflector-auto` (E1, 2021 pages) | Small tools, no repair ladder found |
| Manjaro | Pamac GUI; can crash on big updates, advice to use pacman first (M1) | No repair tool found in sources read |

## Gaps ranked
Impact = how often a user is saved or hurt. Effort: S (days), M (a week or two), L (more).

| # | Gap | Impact | Effort | Why |
|---|---|---|---|---|
| 1 | Self-repair of the framework itself (manifest, restore of missing libs) | very high | M | Every real bug in the brief is "tool needs something not there"; none of the references expose this because they are monolithic |
| 2 | Boot guard: boot-attempt flag and automatic fall back to previous kernel/snapshot | very high | M | Windows does this (W4, W5); owner's host had kernel/initramfs mismatch |
| 3 | Ordered fix ladders with verify after each step (DISM `/Source` idea) | very high | M | `--fix` failed with one dead command and stopped |
| 4 | Verify installed files against package hashes, reinstall from cache/mirror/payload | high | M | SFC + DISM equivalent (W1, W2) |
| 5 | Restart detection after update, and safe service restart (needrestart-like) | high | S | Owner's report listed 5 services on old libraries; needrestart already defines the modes (U2) |
| 6 | Restore points on ext4/xfs | high | M | Most installs are ext4 first (COMPETITION.md) |
| 7 | Rescue entry on every install, with network fetch of the repair set | high | M | WinRE/macOS Recovery/Pop recovery all have one on disk (W4, A2, P1) |
| 8 | Offline apply at boot (`system-update.target`) | medium | M | Safer than in-session; F2 gives the recipe |
| 9 | "Undo last update" in one command with plain reason | medium | S | Have pieces (snapshot, downgrade) |
| 10 | Fix feed from our channel (quick-machine-recovery idea) | medium | L | Needs infrastructure; W6 is the model, off by default for managed machines |
| 11 | Local crash summary (apport idea) without upload | medium | S | Fits "no telemetry" |
| 12 | Refresh install keeping /home | medium | L | Pop!_OS and Windows both offer it (P1, W3) |
| 13 | Disk First Aid order and "replace this disk" verdict | low | S | A1 |

## Design ideas worth borrowing
1. **DISM source list**: each repair names an ordered list of sources, first one that has the file wins, and an `--offline` switch (like `/LimitAccess`) skips the network (W1).
2. **Boot status flag** (W5): set a flag early in boot, clear it when the session is up; if still set at the next boot, run recovery. Beware the false positive the page itself notes (power loss).
3. **Two-failure rule** (W4): recover after 2 failed boots, not 1, to avoid reacting to a single power cut.
4. **needrestart modes** list / interactive / automatic, falling back to list when there is no terminal (U2): use the same for services after an update.
5. **systemd offline-update contract** (F2): remove the trigger symlink first to prevent a reboot loop; `FailureAction=reboot`; snapshot first, revert on failure.
6. **Time Machine retention** (A3): hourly, daily, weekly thinning, delete oldest only when the disk is full; tell the user the rule.
7. **First Aid order** (A1): volume, then container, then device; say plainly when a disk must be replaced.
8. **Recovery on its own partition** so it works when the main one is damaged or encrypted (W4).
9. **Cloud remediation is opt-out for unmanaged, best effort, and says so** (W6): ours would be opt-in, signed, no telemetry.
10. **Say what is not fixed**: A1 and W6 both state limits; our reports should too.

## Open questions for the team
- Does the Sunshine channel have a place for signed "fix packs" (gap 10)?
- Who owns the boot-attempt counter: AUTOMATION (boot guard) or REPAIR?
