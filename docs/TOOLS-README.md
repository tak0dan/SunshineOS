# sunshine-tools

### TODO :
prepack packages from AUR from their original source and original repo, AUR-first with priority over sunshineos-repo with version n-1.
Fix sunshine-update by preloading the illogical-impulse from end4 repository instead of tak0dan's repository.
- The fuck is this?:
```
☀ Restore points
  ✔ snapper configured for /
  ✔ snapper-timeline.timer enabled
  ✔ snapper-cleanup.timer enabled
  ✔ grub-btrfsd.service enabled
  ✔ 12 restore point(s) available
  ✔ Snapper limits keep the boot menu short
  ✔ no old restore points
  ✔ 12 restore point(s): within the 20 that are kept
  ✔ automatic snapshot before/after every update (snap-pac)
  ✔ snapshots appear in the GRUB menu

☀ System health checks (sunshine-health)
  ✔ 56 of 70 checks passed, 14 not applicable, 0 could not run (3.1 s)

1 problem(s) found
```
and

```

☀ Identity
  ✘ system identity was changed (an update replaced os-release/issue)
ln: failed to create symbolic link ''$'\033''[31m/etc/os-release': No such file or directory
Identity could not be restored
```
^
|__ OS: Sunshine OS x86_64 (Sol) is long supported identity and, on top of that, it is a default MAIN identity of the system. (To fix the check and database of identities).


- sunshine-update before displaying the animation HAS to run the merge of packages. (!!!)

- Need to update the .patch for end4 Hyprland Dotfiles or switch it to bootstrap that will add:
1. Language selection.
2. Setting of the default keybinds:
    Call button (Enter/Q(def))  <__. -- Dependency of the selection so those can be packed into a presets (end4/sun) 
    Kill button (Q/C(def)) ________|
   Add AUTOROTATION? (For users of Lenovo Yoga 9) (if lenovo detected, never setted up automatically)
   Enables per-window switcher and language usage tracker on default.
   Fastfetch logo?:
     Current (Logo that user uses)
     Sun (Current logo for the project)
     SunshineOS (Default ASCII logo for SunshineOS_Sol)
     Suns (calls submenu with presets for suns)

3. Install additional wallpapers? <-- Pulls the sunshineos-wallpapers repo into the default wallpapers directory
4. wallust color generation enable?
    (Y   /   n)
     ^
     |______Calls a submenu of the selection (supports multiple choices):
                     btop
                     spotify (installs spicetify, runs setup script)
                     icons

5. Other changes that are not listed here are to be preserved.
6. tap-to-click enabled on default
7. right click and right tap replaces two fingers tap to call RBM actions.


   
The tools of [Sunshine OS](https://github.com/tak0dan/SunshineOS), laid out exactly as they are installed (`usr/local/bin/...`).
Every Sunshine OS system pulls them with `sunshine-toolsync`, which `sunshine-update` runs first: a repair tool fixed today works on
every installed system tomorrow, without a new ISO and without waiting for a package.

| Tool | What it does |
|------|--------------|
| `sunshine-update` | updates the system, AUR, Flatpak (and Nix on Sirius); ranks mirrors; first pulls the newest tools |
| `sunshine-doctor` | checks identity, package manager, boot, disk, services, snapshots; `--fix` repairs what is safe; `--json` lists every finding with a severity (critical/high/low/info, sunshine-health merged in); `--before-update` is what the updater runs first (exit 3 only on critical) |
| `sunshine-rescue` | from the **live session**: finds the installed system (LUKS, btrfs `@`), mounts it and repairs package database, kernel, initramfs, GRUB, fstab; resets passwords; fsck; chroot |
| `sunshine-fix-pacman` | repairs pacman: locks, keyring, mirrors, databases, the AUR helper |
| `sunshine-fix` | one area at a time (`network audio display gpu storage`) and repair presets (`keyring reset-audio reinstall-native fullfix reset-snapper`): each prints its plan and needs `--yes` or a typed yes; `reset-snapper` needs its own word |
| `sunshine-interventions` | pre-update fixes for known breakage; files arrive with the signed tools release, run once after a restore point, only when the signed manifest lists them (`run`, `list`, `--dry-run`); format in `usr/share/sunshine/interventions.d/README` |
| `sunshine-conflicts` | looks ahead at `pacman -Su` conflicts and answers only the pairs in the signed `pacman-replaces.tsv` (`--ask 4`); an unknown pair is never answered |
| `sunshine-support` | the redacted support report; `--forum` prints a ``` block, `--upload` sends it to `support_paste_url` (https, none by default) after a preview and a typed yes |
| `sunshine-downgrade` | goes back to an older version of one package: cache first, then the Arch Linux Archive (signature checked), restore point first |
| `sunshine-boot-repair` | GRUB and initramfs repair on the running system |
| `sunshine-kernel` | several kernels side by side (linux, lts, zen, hardened, CachyOS ...), default entry, remove |
| `sunshine-performance` | one switch for zram, sysctl, I/O schedulers, earlyoom, ananicy, TRIM, journal; `bench` shows the numbers |
| `sunshine-gaming` | graphics stack for the detected GPU, Steam, Proton, Lutris, Gamemode, MangoHud, Gamescope, tuning |
| `sunshine-desktops` | install KDE, GNOME, Xfce, Cinnamon, MATE, Budgie, LXQt, COSMIC, i3, Sway, Hyprland, niri, Openbox, Qtile, bspwm, Awesome next to Plasma |
| `sunshine-sddm-theme` | select the Sunshine SDDM login theme in a drop-in, leave autologin/sessions alone, `undo` puts the old one back |
| `sunshine-welcome`, `sunshine-apps` | graphical entry points |

Restore points (`sunshine-snapshot`) and the toolbox (`sunshine-toolbox`) are separate packages in `[sunshine]`, not files of this repository.
This repository is generated: change this text in `docs/TOOLS-README.md` of the Sunshine OS repository.

## How a release works

`tools/publish-tools.sh` in the Sunshine OS repository collects the files, writes `manifest.json` (version + SHA-256 and mode of every file)
and signs the manifest and the archive (`--build`, with the key directory given as a parameter); `--publish` replaces the assets of the release
`tools-2026d`. `sunshine-toolsync update` downloads the manifest, verifies the signature with `repo-keys` against the keys this system trusts
now (pins of the `sunshine-keyring` package and accepted key statements), and installs a file
only if its SHA-256 matches the signed manifest **and** its path is one of the Sunshine paths. Changed files are backed up
(`/var/lib/sunshine/tools-backup`) so `sunshine-toolsync rollback` puts the previous ones back.

Convert any Arch system: add the `[sunshine]` repository from [sunshineos-repo](https://github.com/tak0dan/sunshineos-repo), install `sunshine-base`
(or run `sunshine-converge`), then `sunshine-update` keeps the tools current. Installing `sunshine-base` alone does not turn the system into Sunshine OS:
its hooks, boot-menu scripts and login drop-ins act only where `/var/lib/sunshine/flavor` exists, which `sunshine-converge --convert` (through `sunshine-identity apply`) and the installers write.

`sunshine-converge --convert` also selects the Sunshine SDDM login theme, in a drop-in under `/etc/sddm.conf.d/` that contains only
`[Theme] Current=sunshine`. Autologin, the session directory and every other login setting are left alone. If another theme was chosen,
its file is copied to `<file>.pre-sunshine` first. Undo the change with `sudo sunshine-sddm-theme undo` (or remove
`/etc/sddm.conf.d/zz-sunshine-theme.conf`); the old theme comes back with the backup.

The earlier release `tools` stays as it is, for systems that still trust the earlier key; they move over through a package update.

## Licence

Code: GPL-3.0-or-later ([text](https://github.com/tak0dan/SunshineOS/blob/main/LICENSE)). Third-party material keeps its own notices.

## Work reports

Every action on these tools is reported in [WORK_REPORTS.md](https://github.com/tak0dan/SunshineOS/blob/main/docs/WORK_REPORTS.md), and new reports are written there.
Each report is a header `[Device]-[git local name]-[email]-[user]-[date]-[task]-[commit message]:` followed by a detailed description, tests, results, dependencies, following steps (if any) and additional notes.
