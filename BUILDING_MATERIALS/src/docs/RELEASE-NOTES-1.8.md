# Sunshine OS Sol 1.8: what is new

Changes since the previous published release, 13.4.7.1.7. Please read **Known limits** before upgrading or installing.

## Also in 1.8 (final build, 2026-12-03)
- **Sunrise**, a new login screen theme based on KDE Breeze (`sunshine-sddm-sunrise` 1.0.0). It replaces the login theme described below on new installs.
- **Wallpapers:** `sunshine-plasma-theme` 4.1.1 ships the Sunshine OS wallpapers (watermarked, ASCII, black-red, logo) and fixes the broken window frames.
- **Sunshine Store 0.10.0** and **UNI 0.6.0** as packages (the old built-in copy is gone).
- **Swap choice** in both installers: none, swap, or swap with hibernation; RAM size, twice RAM, or your own size. Not yet tested on a real install.
- **Faster installation:** packages are no longer built from source inside the installer (about half the time in our VM).
- The success animation is the website's logo animation with the tool's own text; loading graphs match the website.
- AirPods support and Windfall are not on the ISO; the AirPods tile offers to install it.
- Licensing: code GPL-3.0-or-later; images under the SunshineOS Image License. Material we may not redistribute was removed or redrawn; because of it, earlier ISO downloads were withdrawn.
- The live boot menu's theme condition was a GRUB syntax error; fixed.

## Not tested in this build
Swap and hibernation, encrypted installation, the live boot menu on real firmware, Ventoy, real Nvidia/AMD hardware, upgrading real old installations.

## Installer
- **Upgrade an installed Sunshine OS.** When the graphical installer finds an installed system, it adds an **Upgrade** page (package `sunshine-upgrade` 1.1.0): upgrade in place from the live system, keeping `/home`, chosen packages and users.
- **Choose your Sun.** A star map page (`sunshine-starmap`) for choosing the flavor.
- **App choice is remembered**, also for offline installs; the first update installs exactly the ticked apps. Apps offered at the first update start ticked and can be unticked.
- **MariaDB password.** When a database app is ticked, the installer asks for a password; only its hash is written, to a root-only file that is removed once the account exists.
- **Preinstalled packages move to their real sources** during installation (online) or at the first update.
- **Text installer, unattended use: breaking change.** Passwords are no longer read from environment values. Use `SUNSHINE_PASS_FILE` and, with encryption, `SUNSHINE_LUKS_PASS_FILE`, each naming a file whose first line is the secret. `SUNSHINE_PASS` and `SUNSHINE_LUKS_PASS` are ignored.

## Login and desktop
- **Login screen theme 2.0**: user selector, a session list that follows the installed desktops, Qt 6 greeter. The last user is remembered.
- The session list is kept in step with what is really installed (this fixes Hyprland disappearing after a failed first install).
- **Plasma theme as a package** (`sunshine-plasma-theme`). Retired start-up splash versions are removed from publishing and from installed systems (migration 0009; a copy you modified yourself is kept, replaced copies are backed up).
- **Sunshine Unison** (`sunshine-unison`): one set of settings for several desktops.
- The Sunshine4 shell was removed; it is being redone as an extension of end-4.
- The terminal success animation runs once and its text is bounded.

## Updates and system tools
- Parts of the system are now separate packages: `sunshine-snapshot`, `sunshine-pacman-guard`, `sunshine-preflight`, `sunshine-mirrors`, `sunshine-handoff`, `sunshine-toolbox`, `sunshine-evolution`, `sunshine-plasma-theme`, `sunshine-upgrade`, `sunshine-unison`, `sunshine-starmap`, `sunshine-keyring`, `repo-keys`.
- `sunshine-update` takes a lock (one update at a time), holds back sleep and shutdown, runs source checks and preflight checks before touching packages, and reports the time spent per stage. It finishes an interrupted `sunshine-state` update first.
- One restore-point backend, written down once; `sunshine-doctor --fix` reconciles it.
- Sunshine packages are never rolled back to an older online version.
- The image ships one AUR helper, `paru` (`yay` left the package list).

## Signing keys and channels
- New channels `repo-2026` (packages) and `tools-2026` (tools), signed with key `E748DE96A5233ECCEA291583D3967EB8630509CB`. Packages from `[sunshine]` must be signed.
- `sunshine-keyring` carries the key, its pin and the channel addresses; `repo-keys` checks and rotates keys before an update.
- Fixed: the image trusted the retired key, so pacman rejected the signed `[sunshine]` database.

## Building
- **Docker Compose builder** (`docker/`): fetches the sources, composes the ISO and boot-tests it, without using the host's Docker socket.
- **WSL 2 root filesystem builder** (`sunshineos-wsl-build.sh`), new and not yet usable end to end; see below.
- Source of a separate Stage A migration engine package is in `packages/sunshine-update/`. It is not part of the image's package list.

## Known limits
- **The Plasma splash is not verified** on a real login for this release. Its files and preview image are in the sources.
- **Installation on Windows (WSL) is untested.** Only the static checks and `--dry-run` of the builder pass; no full rootfs build and no WSLg session has been run. The builder also does not yet read the new channel configuration, so a full build is expected to fail at the `[sunshine]` repository.
- **Systems installed from earlier releases need a transition package.** They trust the previous signing key and use the old `repo` and `tools` releases, which are left unchanged. They do not receive the 2026 channels until a transition package is published for them; it is not part of this release.
- Static checks do not install the system. Read the release page for what was tested on the published ISO.
