🌐 **[tak0dan.github.io/sunshineos-site](https://tak0dan.github.io/sunshineos-site/)** &nbsp;·&nbsp; English &nbsp;·&nbsp; [Українська](README.uk.md) &nbsp;·&nbsp; [Español](README.es.md) &nbsp;·&nbsp; [Français](README.fr.md)

<div align="center">

<img src="docs/img/logo.png" width="128" alt="Sunshine OS logo">

# Sunshine OS

**A beautiful desktop. A system built to work.**

*Beautiful on the surface. Thoughtfully engineered underneath.*

<a href="https://tak0dan.github.io/sunshineos-site/?download=1#install"><img src="docs/img/btn-download.svg" alt="Download Sunshine OS" height="56"></a>&nbsp;&nbsp;<a href="https://tak0dan.github.io/sunshineos-site/"><img src="docs/img/btn-site.svg" alt="Open the website" height="56"></a>

<sub>The download button asks the website to start the download: the file is saved by your browser and you stay on the page.</sub>

<br>

![Arch Linux](https://img.shields.io/badge/base-Arch%20Linux-ffb12e?style=flat-square&labelColor=151024)
![x86_64](https://img.shields.io/badge/arch-x86__64-ff8a3a?style=flat-square&labelColor=151024)
![UEFI + BIOS](https://img.shields.io/badge/boot-UEFI%20%2B%20BIOS-d9531e?style=flat-square&labelColor=151024)
![Hyprland](https://img.shields.io/badge/desktop-Hyprland%20%2B%20Plasma-ffd25c?style=flat-square&labelColor=151024)
![btrfs](https://img.shields.io/badge/snapshots-btrfs%20%2B%20snapper-ffb12e?style=flat-square&labelColor=151024)
[![Release](https://img.shields.io/github/v/release/tak0dan/SunshineOS?filter=v13*&style=flat-square&labelColor=151024&color=ff8a3a)](https://github.com/tak0dan/SunshineOS/releases)

<img src="docs/img/palette.svg" width="720" alt="">

</div>

![Sunshine OS home page](docs/screenshots/hero.png)

<p align="center">
<a href="#what-it-is">What it is</a> ·
<a href="#install">Install</a> ·
<a href="#sunshine-os-in-wsl">WSL</a> ·
<a href="#whats-inside">What's inside</a> ·
<a href="#how-the-installer-works">Installer</a> ·
<a href="#the-sunshine-tools">Tools</a> ·
<a href="#build-it-yourself">Build</a> ·
<a href="#publishing">Publishing</a> ·
<a href="#project-map">Project map</a> ·
<a href="#repository-layout">Layout</a> ·
<a href="#stay-with-ukraine">Ukraine</a>
</p>

---

## What it is

Sunshine OS combines the freedom and freshness of Arch Linux with the convenience of a carefully configured desktop experience. You get the latest packages, a unified software store, an intuitive Hyprland desktop and a complete set of tools for system maintenance and recovery. From graphical application management to Btrfs snapshots and repair utilities, everything is designed to make everyday computing both enjoyable and dependable. Its installer also offers purpose-built **suns**: Sol for everyday use, Sirius with declarative Nix setup, Betelgeuse with a SteamOS-style system, Capella for development, Polaris for privacy-focused XFCE, Canopus for SunshineOS developers, Eirwen as a NixOS primary system with a graphical configuration manifesto, and Eliz(Y3l4Z-4V3T4), a Sun for everyday use with guided repair. Betelgeuse can be tailored with optional **moons** for work (Luna), gaming (Io), development (Titan), content creation (Europa), study (Ganymede), media (Triton), or homelab and cloud (Antares).

It is a **standalone Arch-based distribution**, not a respin of someone else's ISO: the live image is an [archiso](https://wiki.archlinux.org/title/Archiso) profile kept in this repository, assembled inside a container so that building never touches the build host, and installed with [Calamares](https://calamares.io/). Underneath it is plain Arch, so `pacman`, the AUR and the Arch Wiki all apply.

> **Beautiful on the surface. Thoughtfully engineered underneath.**

## Project map

This repository is the hub for SunshineOS. The Store, UNI engine, system packages, website, and shared assets keep their own source repositories and release cycles. Their roles and dependencies are listed in the [SunshineOS project map](PROJECT_MAP.md); cross-repository tests and reports live in [SunshineOS_Development-Testing](https://github.com/tak0dan/SunshineOS_Development-Testing).

![Introduction](docs/screenshots/intro.png)

## Install

Write the ISO to a USB stick and boot it. Nothing on your computer changes until you press **Install**.

1. **Download the ISO** with the button above, or from the [releases page](https://github.com/tak0dan/SunshineOS/releases) (the newest `Sunshine OS` entry; theme releases are listed there too). The current standard release is 13.4.8.1.19 (Zstd 15). Performance (Zstd 11) is an alternative; Alpha (Zstd 1, Testing channel, for testing) is published; Compact (Zstd 22) is published too. The split release assets can be reassembled and SHA-256 checked by the website's in-page downloader.
2. **Verify it** (optional, recommended): compare the SHA-256 shown on the website, or from the release's `.sha256` file.
3. **Write it to a USB stick.** Any tool works. On Linux, with `dd`:
   ```sh
   cd ~/Downloads
   sudo dd if=SunshineOS_<version>_Release_<date>.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```
4. **Boot it** (UEFI or legacy BIOS). The live session starts in KDE Plasma and the **Welcome** window opens by itself.
5. **Choose "Install Sunshine OS"** (40 GB is a practical starting point; selected Suns and Moons may need more), pick **btrfs** to get restore points, and optionally tick full-system encryption. Hyprland is installed as a separate step from the packages on the image, so it works offline too; with the network connected the step also fetches current versions and anything the image lacks.

After installation, choose **Restore visuals** in Sunshine Welcome to apply the current theme and desktop settings, or run `sunshine-restore-visuals`. It also works offline with the visuals already installed.

![Install section of the website](docs/screenshots/install.png)

| | |
| --- | --- |
| Boot modes | UEFI (GRUB) and legacy BIOS (syslinux) |
| Filesystems | ext4, btrfs (with snapshots) and xfs are offered; **btrfs** is preselected (restore points need it); ext4 and xfs stay selectable |
| Encryption | LUKS, one passphrase prompt, asked by GRUB |
| Installers | Calamares (graphical) and a text installer |
| Upgrade | When an installed Sunshine OS is found, the graphical installer adds an **Upgrade** page (`sunshine-upgrade`) |

### What to expect from this release

**Download size.** The published 13.4.8.1.19 images (2026-12-25) are 8.32 GB (Standard, Zstd 15) 8.36 GB (Performance, Zstd 11) and 7.86 GB (Compact, Zstd 22); the Alpha (Testing, Zstd 1) is 9.41 GB. They carry the packages every Arch Sun needs to install offline, which is why they are about twice the size of 13.4.8.1.18 (3.88 GB Standard, 3.68 GB Compact, 3.89 GB Performance, 4.36 GB Alpha, published 2026-12-23). **An 8 GB USB stick is not enough: use 16 GB or more.**

**Offline and online installation.** The next ISO profile includes SunshineOS and Sun tools, full XFCE, full KDE and Hyprland, Firefox, Kate, Dolphin, Okular and Tor Browser. Packages every system wants but the image does not carry are in `profile/airootfs/usr/share/sunshine/deferred-packages.txt`: online they are installed right after the base system, offline (or on failure) at the first update through `/var/lib/sunshine/wanted-packages`. Optional apps and desktops are listed in `profile/airootfs/usr/share/sunshine/offline-payload.txt`; Calamares installs selected packages online, while offline selections are applied by `sunshine-apps first-update`. This keeps the optional package pool out of `profile/packages.x86_64` and reduces image growth.

**The four ISO compression profiles** (sizes of 13.4.8.1.19 as published; Compact is published too. The build times are "about" values from a dry run of `tools/mkiso-profiles.sh` on the smaller 13.4.8.1.18 content, kept in `tools/release-budget.json`; the real ones are longer and were not measured):

| Profile | Compression | Size of the ISO | Build time (dry run) | Use |
| --- | --- | --- | --- | --- |
| Standard | Zstd 15 | 8.32 GB (7.75 GiB) | about 4 min | the default download |
| Compact | Zstd 22 | 7.86 GB | about 11 min | smallest file, slowest to build |
| Performance | Zstd 11 | 8.36 GB (7.78 GiB) | about 2 min | cheaper to unpack; not smaller than Standard |
| Alpha | Zstd 1 | 9.41 GB (8.77 GiB), Testing channel | about 4 min | for testing; the largest |

**Secure Boot is not supported yet.** The boot files are not signed. Turn Secure Boot off in the firmware settings before installing, or the installed system will not start. The installer offers **GRUB only** (no systemd-boot, Limine or rEFInd). After installing, `sunshine-secureboot setup` can sign GRUB and the kernels with your own keys (sbctl); that is a preview and was tested in VMs only.

**Release readiness of the Suns.** The label is the one on the Starmap. Evidence is what was actually run, in virtual machines only (no real hardware):

| Sun | Label | What was run |
| --- | --- | --- |
| Sol | stable | text installer: 27 installs and 17 expected refusals passed on the 2026-12-16 image; Calamares break rounds still found medium defects each time; one case of the newer matrix, which also boots the installed system, passed (UEFI, btrfs, encryption); on the published 13.4.8.1.19 build (main d3747da2), 3 cases with a boot of the installed system passed (UEFI, btrfs, without and with encryption; BIOS, btrfs) |
| Betelgeuse, Capella, Polaris, Canopus, Eliz | beta | text installer: 15-22 installs each passed on the 2026-12-16 image (installed systems were not booted in that matrix); Betelgeuse with all seven moons also booted once in BIOS mode; on the published 13.4.8.1.19 build (main d3747da2), Betelgeuse and Eliz passed (UEFI, btrfs, installed system booted); Polaris (BIOS, ext4) did not pass: it failed twice and errored on a retry, the guest never answered over SSH and the cause is not found |
| Sirius | alpha | one case of the newer matrix passed, install and update (s2-08c, UEFI, btrfs, online); the earlier suntest-03 runs failed or errored |
| Eirwen | beta | not in the matrix; VM install, BIOS+UEFI on one disk, rebuild and rollback passed (research/510); the Calamares GUI flow is untested |
| Priorus | stable in the flavor file, no install evidence on file yet for 13.4.8.1.19; online-only | Calamares install on the Arch base passed in a VM (UEFI, ext4; 2026-12-23 image), then `-S` of Python/Meson and autotools programs (irssi, lynx), `-R`, `-Syu` and `sunshine-portage check` all fine with `pacman -Qkk` unchanged; btrfs and encryption were not run, and Gentoo's tree is newer than Arch's toolchain, so some packages may still fail to build (they fail without changing the system) |
| Midra | beta, online-only, selectable | the installed system boots to the Plasma login in a VM (QEMU); installing from the ISO through Calamares and GRUB is still being verified (the text installer now also installs Midra, unencrypted; its two ready-matrix cases ready-11/12 are queued and have not run); measured: about 3 GB of downloads, 30 to 60 minutes, 9 GB on disk |
| Asmodeus | beta, online-only | the Temple installer path (same scripts, own disk image and launcher) under a crimson-and-purple identity; installer-script tests with stubs pass; no VM install has been run. CursedC (GPL-3.0) is a prototype without a release, so it is **not** shipped and no component is recompiled yet: today it runs the Temple system |
| Ferruginea | alpha, online-only | the Sol base with a package order that puts the `sunshine-ferum` Rust tools first (`repo_order`); the Rust package source `sunshine-ferum` is published (release `repo-ferum-2026d`, signed), with its own rust-and-iron artwork (red, rusted orange, orange, gray, rust). Flavor, art, tests and installer-matrix cases only: no install has been run, no real hardware |
| Sangvinius | alpha, online-only | child Sun of Ferruginea: everything it has, then the Sunshine tools in Blood (clock check, conflicts, update space, prompt style) in front of the Rust ones; package order `sunshine-sangvine`, `sunshine-ferum`, `sunshine`; tool order Blood, Rust, original, root/boot/hook paths always the originals. Blood is pre-alpha (0.0.26) and its package source `sunshine-sangvine` is published (release `repo-sangvine-2026d`, signed), with its own red, velvet and black artwork. Flavor, art, tests and installer-matrix cases only: no install has been run, no real hardware |

The newer matrix (text installer, then a boot of the installed system) is described under **Known limits** below; no real Calamares click-through matrix exists yet. Treat everything except Sol and Priorus as testing software.

**Install and update evidence on the 13.4.8.1.19 Compact image.** Virtual machines only (QEMU, 3 GB, 2 vCPU), text installer, then a boot of the installed system and an update; nothing here was run on real hardware. This is what is on file in the VM test log, nothing more:

| Sun | Case | Install | Update |
| --- | --- | --- | --- |
| Sol | BIOS, ext4 (earlier: UEFI, btrfs, with and without encryption) | pass | pass |
| Canopus | UEFI, btrfs | pass | pass |
| Sirius | UEFI, btrfs | pass | pass |
| Priorus | UEFI, btrfs | pass | pass |
| Eliz | BIOS, ext4 | pass | the update tool exited 0 with the right versions, but the test harness reported a failure (a harness false positive, fixed); a plain `pacman` update passed |
| Capella | UEFI, btrfs | pass | same as Eliz |
| Polaris | BIOS, ext4 (twice); UEFI, btrfs | pass (3 installs) | one real file conflict was found and fixed; one BIOS update run failed inside the harness's login time budget; a plain `pacman` update passed |
| Betelgeuse | one case | failed: a first-boot service blocked the boot (fixed); the rerun is pending | not run |
| Ferruginea, Sangvinius | not run in a guest yet | - | - |

Midra, Temple, Eirwen and Asmodeus were not part of this round. Treat every Sun except Sol and Priorus as testing software. The next version, 13.4.8.1.20, is upcoming: it is not built or published yet.

<p align="center"><img src="docs/screenshots/grub-menu-uefi.png" width="420" alt="GRUB menu of the live medium (UEFI)"> <img src="docs/screenshots/compose-4-review.png" width="420" alt="Compose a Sun: review"></p>
<p align="center"><img src="docs/screenshots/compose-1-sources.png" width="280" alt=""> <img src="docs/screenshots/compose-2-identity.png" width="280" alt=""> <img src="docs/screenshots/compose-3-visuals.png" width="280" alt=""></p>

*The live medium's GRUB menu (UEFI) and the Compose window of `sunshine-migration` (Sol to a custom Sun: sources, identity, visuals, review).*

Sunshine OS is systemd-only; see [why](docs/SYSTEMD-ONLY.md).

**Known limits.**

- Only **Sol** and **Priorus** are `stable` in the Starmap flavor files; for Priorus there is no install evidence on file yet for the 13.4.8.1.19 ISO (`docs/STABLE-CRITERIA.md`); every other Sun is `beta` or `alpha` as in the table above. **Eirwen** is beta and is not in the install matrix, **Midra** is beta and online-only (its installation from the ISO is still being verified), **Asmodeus** is beta and, like Temple, installs only through the graphical installer (the text installer refuses it without touching the disk), and **Temple** (a TempleOS conversion, selectable on the Starmap) is beta: its tiling window manager does not yet move or hide windows, it was not tried on real hardware, and the bundled TOOM stays off.
- The install matrix is incomplete. It plans 300 cases for the eight Arch Suns (`test/install-matrix.jsonl`); on the 2026-12-23 candidate only 3 installs (Sol, Sirius, Betelgeuse) and 2 expected refusals had finished, the rest ran only on the previous, superseded image, and the failures seen there were traced to the test harness. The published 13.4.8.1.19 build (main d3747da2, 2026-12-25) has these results: Sol (UEFI, btrfs), Sol with encryption, Sol (BIOS, btrfs), Betelgeuse and Eliz (UEFI, btrfs) passed, each with the installed system booted (offline installs, QEMU); Polaris (BIOS, ext4) did not pass (failed twice, errored on a retry; the guest never answered over SSH, cause not found). Not run or not passed: Capella, Canopus, Sirius, Priorus, Polaris; online installs; ext4 (apart from the failed Polaris case). No real-hardware or Calamares click-through matrix exists.
- **Hyprland on low-memory machines has not been measured.** The installed Hyprland session on 2, 3 and 4 GiB of RAM was not booted under test; the low-spec mode in the repository has unit tests but was not measured in a VM (`research/670-hypr-lowram.md`), and the live ISO has no Hyprland (it starts Plasma).
- Secure Boot is not supported, WSL is untested, and the benchmark above is a single QEMU run per distribution.

### Measured against other distributions

One benchmark run per ISO in a QEMU VM (4 vCPU, 4 GB RAM, KVM, plain 2D graphics, no GPU acceleration), 2026-12-23, Sunshine OS release candidate (Sol, Plasma) against the newest official ISOs of four other distributions. **One run each: there is no variance data**, and cold and warm boots differed by more than 50 s for EndeavourOS, so read the numbers as orders of magnitude, not as exact figures. Install time was not measured, and nothing was run on real hardware. Full data: `research/695-benchmark.md`.

| | Sunshine OS (RC) | EndeavourOS | CachyOS | Garuda | Artix (Plasma, OpenRC) |
| --- | --- | --- | --- | --- | --- |
| Reaches the desktop (from QEMU start) | **about 24 s** | about 96 s (warm) | about 90 s | about 90 s | about 30 s (20 s after choosing the menu entry) |
| Idle RAM | 1271 MB | 1155 MB | 1045 MB | 1330 MB | 1265 MB |
| ISO size | 3.88 GB | 3.90 GB | 3.23 GB | 3.56 GB | 2.47 GB |
| Boot loader choice in the installer | GRUB only | systemd-boot, GRUB, none | Limine, GRUB, rEFInd, systemd-boot | GRUB only | GRUB only |
| Filesystems in the installer | ext4, btrfs, xfs | ext4, btrfs | btrfs, xfs, ext4, f2fs, zfs | btrfs only | ext4 default (list not opened) |
| Default shown on screen | ext4 in the measured image; btrfs preselected since (config, not yet re-measured) | ext4 | btrfs | btrfs | ext4 |
| Rescue, snapshot and accessibility tools in the live image | yes (`sunshine-rescue`, snapper, Timeshift, orca) | no rescue or snapshot tool | rescue, no live snapshot tool | rescue, snapshots | chroot helper only |
| Init | systemd only | systemd | systemd | systemd | OpenRC |

What this supports, and what it does not:

- **Wins:** the live image reached the Plasma desktop in about 24 s against 90-96 s for EndeavourOS, CachyOS and Garuda (one run each); the live image ships more recovery tooling (rescue, snapshots, accessibility, health checks) than EndeavourOS, CachyOS and Artix, and about the same as Garuda for snapshots.
- **Ties:** boot time against Artix (within measurement error); ISO size against EndeavourOS; idle RAM against Garuda and Artix.
- **Losses:** the ISO is larger than CachyOS (+20 %), Garuda (+9 %) and Artix (+57 %); idle RAM is higher than CachyOS (+226 MB) and EndeavourOS (+116 MB); the installer offers one boot loader (GRUB) where EndeavourOS and CachyOS offer several, no f2fs or zfs, and fewer desktop choices than CachyOS (11 against 19); the measured image showed ext4 first, newer builds preselect btrfs (not yet re-measured).
- **Not measured:** install time, CachyOS's own performance claims, behaviour on real hardware, GPU-accelerated boot. No claim is made that Sunshine OS is faster in use, lighter or better overall than any of them.

**Unattended text installation.** `sunshine-install` takes `SUNSHINE_AUTO=1`, `SUNSHINE_DISK`, `SUNSHINE_USER` and `SUNSHINE_PASS_FILE` (a file whose first line is the password); with `SUNSHINE_ENCRYPT=yes` also `SUNSHINE_LUKS_PASS_FILE`. Passwords are not read from environment values or arguments. Disk swap: `SUNSHINE_SWAP=swap` (default) `|hibernate|none` and `SUNSHINE_SWAP_SIZE=ram` (default) `|2xram`; if the swap does not fit, the installer stops before erasing.

The text installer also accepts `SUNSHINE_FLAVOR` and comma-separated `SUNSHINE_MOONS`; its menu offers every installable Sun. The current release is 13.4.8.1.19. Earlier Calamares fixes include removing unselected desktops, retrying after a failed attempt, and restoring a missing final step. Installer pages scroll to keep **Install** reachable on small screens. The Summary page shows the EFI, system and swap partitions, and explains when BIOS mode has no EFI partition.

The current release's profiles, download assets, and checksums are listed on the [SunshineOS download page](https://tak0dan.github.io/sunshineos-site/).

## Sunshine OS in WSL

Sunshine OS can also run as a **WSL 2 distribution** with KDE Plasma in one WSLg window on the Windows desktop. The builder produces a root filesystem tarball (not an ISO), which WSL imports directly.

> **Status: untested on Windows.** `test/wsl-static.sh` (syntax and dry run) passes. A full build and `wsl --import` have not been rerun since the earlier fixes ([task 09](TODO/tasks/09-wsl-docker.md)); the builder takes the signed `[sunshine]` repository from the profile's `pacman.conf` and its keys from `sunshine-keyring`.

### Build the root filesystem

Needs Docker (the default builder), or an Arch host run as root with `arch-install-scripts`, plus network access and a few GB of free space. Nothing is installed on the host by the Docker path.

```sh
./sunshineos-wsl-build.sh --dry-run      # plan and full package list, no root, nothing built
./sunshineos-wsl-build.sh                # -> out/sunshineos.rootfs.tar.zst (+ .sha256 and .packages.txt)
./sunshineos-wsl-build.sh --output /path # write the tarball somewhere else
```

The package list is read from `profile/packages.x86_64`, never copied into the script. The builder removes what needs a real kernel, firmware, boot loader, disk tools, radios or the live installer, adds `sudo`, `dbus`, `plasma-workspace`, `kwin`, `vulkan-dzn` and `weston`, and lays the files out exactly as `make-iso.sh` does: `profile/airootfs`, then `overlay/system`, `overlay/skel` for the default user, and `overlay/sirius` for Sirius. A local `repo/` from `build-aur.sh` is used automatically when it exists. The online `[sunshine]` repository is always verified; its keys come from the `sunshine-keyring` package in `repo/`, or without one from a `sunshine-keyring` checkout named in `SUNSHINE_KEYRING_SRC`.

`--packages-from DIR` reads the package lists from another directory instead (a package list file, `packages.x86_64`, or `package-list/*.txt`). `SUNSHINE_EDITION=Sirius` builds the Sirius edition. The Docker image and zstd level can be changed with `SUNSHINE_WSL_IMAGE` and `SUNSHINE_WSL_ZSTD_LEVEL`.

### Import into WSL

In PowerShell on Windows, with the tarball in the current directory:

```powershell
$dest = "$env:LOCALAPPDATA\SunshineOS"
New-Item -ItemType Directory -Force $dest | Out-Null
wsl --import SunshineOS $dest .\sunshineos.rootfs.tar.zst --version 2
```

If the installed WSL version does not read zstd tarballs, decompress it first:

```powershell
zstd -d .\sunshineos.rootfs.tar.zst -o .\sunshineos.rootfs.tar
wsl --import SunshineOS $dest .\sunshineos.rootfs.tar --version 2
```

`wsl --import` has no out-of-box experience. Run the first-start script once as root; it asks for a user name and a password, creates uid 1000, and writes the default user to `/etc/wsl.conf`. The image contains no user and no password anywhere.

```powershell
wsl -d SunshineOS -u root -- /usr/local/bin/sunshine-wsl-first-run
wsl --terminate SunshineOS        # so WSL reads the new default user
wsl -d SunshineOS
```

The first interactive root shell also runs the setup automatically when no user exists. `sudo` asks for the password created here. `wsl -d SunshineOS -u root` still works afterwards if you need root.

### Start Plasma

Inside the distribution:

```sh
sunshine-wsl-plasma                       # 1600x900, automatic backend
sunshine-wsl-plasma --size 1920x1080
sunshine-wsl-plasma --backend weston      # software fallback when there is no /dev/dri
sunshine-wsl-plasma --backend plasmashell # last resort: no compositor/window manager
sunshine-wsl-plasma --check               # display, runtime dir, backend, GPU
```

The default `kwin` backend is exactly this command, wrapped in a private D-Bus session:

```sh
dbus-run-session -- kwin_wayland \
  --wayland-display /mnt/wslg/runtime-dir/wayland-0 \
  --socket sunshine-plasma-0 \
  --width 1600 --height 900 \
  --xwayland --no-lockscreen \
  --exit-with-session /usr/local/lib/sunshine/wsl-session
```

The `plasmashell` fallback is:

```sh
dbus-run-session -- plasmashell --no-respawn
```

**Caveats**

- WSLg is required: Windows 11, or Windows 10 21H2+ with WSL 2. Run `wsl --update` and check `wsl -l -v` says version 2. WSL 1 has no WSLg.
- GUI applications must be enabled: do not set `guiApplications=false` in `%UserProfile%\.wslconfig`; after changing it run `wsl --shutdown`.
- KWin nested mode needs a WSLg render device (`/dev/dri/renderD*`). Without one the helper chooses Weston/pixman automatically; if that fails try `--backend plasmashell`. The latter has no window manager, so application windows behave poorly.
- This is one Plasma window on the Windows desktop, not a Windows shell replacement. Locking the Windows session does not lock Plasma; the helper disables Plasma's lock screen on purpose. Clipboard and audio are provided by WSLg.
- Plasma is started with `dbus-run-session`, not as a systemd user unit, so it lives and dies with the window. Log out from the Plasma menu or press Ctrl+C. The log is `~/.cache/sunshine-wsl-plasma.log`.
- Only one session per user is allowed (a lock file enforces it). `systemd=true` is set in `/etc/wsl.conf` for the system services; NetworkManager, systemd-resolved and systemd-networkd are masked because WSL supplies networking and `/etc/resolv.conf`.
- The tarball contains no kernel or initramfs: WSL uses the Windows kernel. Re-run the builder to update it; the package cache is kept in `cache/pacman`.

## What's inside

![What is included](docs/screenshots/features.png)

### At a glance

| Layer | What Sunshine OS ships |
| --- | --- |
| Base | Arch Linux, rolling release; official repositories, AUR and Flathub on top |
| Kernel | Arch `linux`, `linux-firmware`, `sof-firmware`, AMD and Intel microcode |
| Init | systemd |
| Boot | GRUB on UEFI and BIOS; live medium through GRUB (UEFI) or syslinux (BIOS) |
| Filesystems | btrfs with `snapper`, `snap-pac`, `grub-btrfs`, `btrfs-assistant`; or ext4 |
| Encryption | `cryptsetup` / LUKS; the key file is put into the initramfs so GRUB asks only once |
| Desktop | KDE Plasma in the live session; Hyprland + Quickshell (`uwsm`, `hypridle`, `hyprlock`) on the installed system; SDDM |
| Graphics | Wayland, Xwayland, Mesa |
| Audio | PipeWire (ALSA, PulseAudio and JACK compatible), WirePlumber |
| Network | NetworkManager, iwd, BlueZ, `ufw` |
| Power and memory | `power-profiles-daemon`, `zram-generator` |
| Shell | fish with the starship prompt, `foot` terminal, zsh available; `btop`, `eza`, `ripgrep` |
| Packages | `pacman`, `paru`, Flatpak, and the Sunshine Store as one front end |
| Theming | `matugen` derives a colour scheme from the wallpaper and applies it to shell, terminal and applications |
| Extras | KDE Connect, Sunshine pet and toolbox. Not on the ISO: AirPods support (the AirPods tile in Welcome offers to install `librepods`) |

### Numbers

| | |
| --- | --- |
| Packages in the live image | 615 listed in `profile/packages.x86_64` on main, including the offline payload (the 13.4.8.1.18 image had a shorter list; the 13.4.8.1.19 images carry this one); Nix is removed from non-Nix installed Suns |
| Packages in the Hyprland payload | 113 (`hyprland/packages.txt`), shipped as an offline repository |
| Sunshine commands and helpers | 118 `sunshine-*` scripts in `overlay/system`, `profile/airootfs` and the Hyprland payload, plus separately packaged tools |
| Local package recipes | 74 `PKGBUILD`s in `pkgs/` |
| Image | SquashFS; `xz` by default, `zstd` with `ZSTD_LEVEL` (releases use 15) |

### The look

A warm, dark palette by default: gold on deep indigo, five themes (Sunrise, Noon, Ember, Dusk, Midnight) shared by the desktop and the website.

![Sunshine OS installed desktop with the Gate Dawn wallpaper](docs/screenshots/desktop-gate-dawn.png)

![Themes](docs/screenshots/themes.png)

The Plasma Global Theme includes the current nine-ray Sunshine splash animation.

![Sunshine OS Plasma splash preview](docs/previews/sunshine-theme/splash.png)

## How the installer works

The installer is Calamares with Sunshine's own modules. `sunshine-install` copies the live system to disk offline; the extra work is done by `shellprocess` steps defined in `profile/airootfs/etc/calamares/`.

```mermaid
flowchart LR
  A[welcome · locale · keyboard] --> B[partition]
  B --> C[users · star map · main desktop · optional DEs/WMs · Apps · database password · summary]
  C --> D[mount · unpackfs · machineid · fstab · luksbootkeyfile]
  D --> E[locale · keyboard · localecfg · location · cleanup]
  E --> F[sunshineapps · hyprland]
  F --> G[netup · packages · netdown · ownbase · flavor]
  G --> H[users · usershell · crypt · snapshots · sources]
  H --> I[networkcfg · hwclock · services-systemd]
  I --> J[initcpio · grubcfg · bootloader]
  J --> K[umount · finished]
```

The Starmap follows Users. Arch-based Suns then show one primary desktop choice, optional extra DE/WM bundles, and Apps. Sun and Moon defaults start selected; optional bundles can be removed, while required app dependencies stay locked. Selected desktops and apps share one package plan, and only the primary desktop seeds the default session and Sunshine profile. Polaris starts with XFCE, the pentest toolkit, and BlackArch setup selected. The release-stability slider and the online/offline filter read `pkgs/sunshine-starmap/install-methods.json`. The app catalogue resolves packages for Arch, NixOS, or Gentoo. Eirwen's native Nix selections are validated before partitioning and written into its plain `configuration.nix`; Midra's installer downloads the signature-verified Gentoo stage 3 during the installation. The installer then records the selected apps (`sunshineapps`), installs chosen Arch packages while borrowing the live system's network (`netup`, `packages`, `netdown`), registers the shipped `sunshine-base` package (`ownbase`), applies the selected Sun, Moons, and ticked app bundles (`flavor`) and moves preinstalled packages to their real sources (`sources`; offline this waits for the first update). If a database app is ticked, a page asks for its password and keeps only the hash.

| Step | What it does |
| --- | --- |
| `shellprocess@cleanup` | `sunshine-post-install` strips the live-session settings from the target system (runs in the chroot, before the user is created) |
| `shellprocess@hyprland` | `sunshine-hyprland-install` runs from the live system (not in the chroot): installs the Hyprland payload — dotfiles, offline package repository and Python venv — into the target |
| `shellprocess@usershell` | `sunshine-set-shell` gives the new user fish as the login shell |
| `shellprocess@crypt` | `sunshine-crypt-setup` puts Calamares' `/crypto_keyfile.bin` into the initramfs so the passphrase is asked once, by GRUB |
| `shellprocess@snapshots` | `sunshine-snapshots-setup` creates the snapper config for `/`, the timeline and cleanup timers, and a first snapshot |

## Editions, repositories and the Plasma desktop

- **Suns and moons.** The installer's star map ("Choose your Sun") offers the editions: **Sol** (main), **Sirius** (declarative: Nix, `sunshine-declare`), **Betelgeuse** (a SteamOS-style base in the Sunshine look: read-only `/usr`, snapshot rollback, factory reset, Steam Console session), **Capella** (a developer setup: `sunshine-dev`), **Polaris** (privacy-hardened XFCE with a default-deny firewall, Tor routing, bridges and a lab mode; XFCE and the pentest/BlackArch bundles start selected and can be removed) and **Canopus** (for the people who build Sunshine OS: `sunshine-hack`), **Eirwen** (NixOS as the primary system, installed from a plain `configuration.nix` with Nix channels) and **Eliz(Y3l4Z-4V3T4)** (an everyday desktop with guided repair, update recovery and rollback support). **Priorus** (stable, online-only: Arch underneath, Portage on top) and **Midra** (beta, online-only: Gentoo from its official stage 3 with KDE Plasma and a pacman-style interface for Portage) are selectable on the Starmap, and so is **Temple**, a beta TempleOS conversion. A sun can have **moons**, tick boxes next to its description: Betelgeuse has Luna (work), Io (gaming), Titan (development), Europa (content creation), Ganymede (study), Triton (media centre) and Antares (homelab and cloud); any combination works. All released Suns are selected from the Starmap in one shared ISO; Eirwen requires graphical Calamares so the installer can provision NixOS. Sirius and Eirwen download Nix only when selected, and Eirwen fetches its pinned artwork from the published wallpapers repository. Betelgeuse with all seven moons has been installed in BIOS mode in a VM and booted. The flavors are JSON files in `pkgs/sunshine-starmap/flavors/`, applied by `sunshine-flavor apply SUN --moons a,b`; their translated texts are in `pkgs/sunshine-starmap/flavors/i18n/<lang>.json` (English is the fallback); each Arch-based sun and moon has a small Sunshine-only package (`sunshine-edition-*`, `sunshine-moon-*`); Eirwen uses the traditional NixOS configuration and channel workflow. Each released Sun has a transparent PNG logo (available as `fastfetch --logo <sun>`; `--logo SunshineOS` shows the installer ASCII logo) and five wallpapers. Arch Suns use `sunshine-art-<sun>`; Eirwen fetches its pinned artwork from [sunshineos-wallpapers](https://github.com/tak0dan/sunshineos-wallpapers) when selected. The artwork source lives in that repository. The article about the suns is on the website. Canopus has a build workspace: `components.toml` lists the swappable parts (overlay trees, app catalogue, `sunshine-base`, `sunshine-update`, `sunshine-store`, Calamares ...), `sunshine-hack component swap` replaces one locally, and `sunshine-hack vm` boots the unpacked filesystem in QEMU instead of an ISO (see `docs/CANOPUS.md`). See `docs/EDITIONS.md`. The official release is the shared Starmap ISO, not a separate ISO for each Sun. `SUNSHINE_EDITION` is for isolated development tests only.
- **New systems.** Eirwen installs NixOS as the primary system from the plain `nixos/eirwen/configuration.nix` manifesto using a pinned NixOS channel; it uses a graphical editor for the manifesto and its own blue-cyan logo and five wallpapers. Eliz(Y3l4Z-4V3T4) is an Arch-based, pink-and-gold Plasma Sun built to make SunshineOS easy to use, with guided repair, recovery points, rollback support, helpful desktop tools and broad everyday software. Both have distinct transparent PNG logos and five wallpapers. Calamares and full ISO integration testing for these Suns is in progress.
- **Repositories.** Upstream-first: a package that exists upstream keeps its upstream name; `sunshine-*` names are only for Sunshine-specific tools. `core`, `extra`, `multilib`, `chaotic-aur` and `[sunshine]` are always on, in this order, and every other repository (Garuda, Athena OS, your own) comes **after** `[sunshine]`, keeping its relative order, so nothing there shadows an official package; a missing repository is skipped, not added (CachyOS's optimized repositories, which replace Arch's on purpose, stay on top). `sunshine-repo` keeps the order (one implementation, `repo_order.py`: `sunshine-repo order check|fix`); the updater, `sunshine-doctor`, the health scan, the installer and the converter fix a wrong order first and say so. `sunshine-repos` adds optional repositories on request (CachyOS, Athena OS, Garuda Linux, SteamOS) with pinned signing keys and a rollback if the database sync fails. `sunshine-update` ranks the mirrors with `rate-mirrors`. **The repository family** (`sunshine-repo` for Arch, `sunshine-repo-gentoo`, `sunshine-repo-nix`, the opt-in alpha channel `sunshine-repo-testing` for all bases, and the two opt-in Arch members `sunshine-ferum` with the Rust tools and `sunshine-sangvine` with the Blood tools; `sunshine-ferum` and `sunshine-sangvine` hold signed packages (`repo-ferum-2026d`, `repo-sangvine-2026d`), the Gentoo, Nix and testing members are repositories without a package release yet; the package sources are searched in the order `[sunshine]`, `[sunshine-ferum]`, `[sunshine-sangvine]` for most Suns, the last two being off until `sunshine-repos ferum|sangvine enable`, `ferum`, `sangvine`, `sunshine` for Ferruginea and `sangvine`, `ferum`, `sunshine` for Sangvinius) is described in [docs/REPOSITORIES.md](docs/REPOSITORIES.md); `sudo sunshine-repo testing enable|disable|status [--dry-run]` switches the alpha pacman repository `[sunshine-testing]` on and off, it is never on by default.
- **Build inputs.** `sunshine-base` and `sunshine-update` are packages of this repository (`pkgs/sunshine-base`, `pkgs/sunshine-update`): `tools/stage-base.sh` stages their sources from the checkout and the normal package build makes them with everything else, into `repo/` (the `[sunshine]` repository). The converter scripts they carry (`sunshine-converge` and others) come from the `sunshineos-repo` repository: `SUNSHINE_REPO_SRC` (default `../sunshineos-repo`, otherwise cloned into `cache/`). `overlay/system` is the only source of the shared tools: `tools/sync-overlay.sh` copies it into `profile/airootfs/` (the build does it; run it before tests that read the profile).
- **Desktop.** The start menu is KDE's standard application launcher. The Plasma session uses Sunshine Plasma theme 4.1.8, a taskbar update widget, window frame and Kvantum style; installed systems switch at the next login. On login, the selected Sun's Starmap color is applied to GTK apps, Waybar, Plasma and GNOME accents, COSMIC accents, and supported tiling-WM focus borders. Sunshine updates only its marked user configuration block and preserves other settings. The Sol/SunshineOS Fastfetch text logos are 24 columns wide (about 30% smaller); image logos use a 20-column width while keeping their native aspect. Assets are published to [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) by `tools/publish-assets.sh`.
- **Signing channels (2026).** New installations use `repo-2026d` and `tools-2026d`, signed by 2026-D (`D529E172B85954614BE625CDA74372511A583EBA`). Its keyring revokes 2026-C (`3C3DAF1291CF343D16E2C11C606C659613D69B87`). The previous `repo-2026c` channel remains unchanged; existing installations there need a separately trusted migration because the 2026-C signing passphrase is unavailable: see [An installed system that cannot update](#an-installed-system-that-cannot-update).
- **Design.** Colours, type, spacing, radii, shadows and motion of the new apps are derived from formulas (OKLCH hue rotation, a modular scale, nested radius = outer radius − padding − border), not picked by hand. The care tools follow design system v2 ([docs/tools-style.md](docs/tools-style.md)): tokens generated by `tools/design-tokens.py` and checked for contrast.
- **Tools UI.** Every shell tool shares `usr/local/lib/sunshine/ui.sh` (friendly messages, ASCII graph while a step runs, the braille sun when it succeeded, the word lists of each language `uk.tsv`, `es.tsv`, `fr.tsv`, `de.tsv` in `usr/share/sunshine/i18n/`); settings in `/etc/sunshine/tools.conf` (`language=auto|uk|es|fr|de|en`).

## The Sunshine tools

Something wrong? Start with the [first-aid guide](docs/FIRST-AID.md) ([українською](docs/FIRST-AID.uk.md), [en español](docs/es/FIRST-AID.md), [en français](docs/fr/FIRST-AID.md)).

![System tools](docs/screenshots/tools.png)

| Command | Purpose |
| --- | --- |
| `sunshine-upgrade` | Upgrades an installed Sunshine OS in place from the live system, keeping `/home`, chosen packages and users |
| `sunshine-preflight`, `sunshine-mirrors`, `sunshine-pacman-guard` | Checks before an update, mirror ranking with backups, safety checks around pacman transactions |
| `sunshine-handoff`, `sunshine-evolution` | Move preinstalled components to their real sources; migrate an Arch-based system to the current Sunshine OS |
| `sunshine-toolbox`, `sunshine-unison` | Queueable maintenance tools; one set of settings for several desktops |
| `sunshine-doctor` | Health check of identity, package manager, desktop, boot files, services and restore points. `--fix` repairs what is safe to repair and never removes your packages or files; `--quiet` prints only problems |
| `sunshine-health` | A report that lists every check (70, in packages, repositories, boot, storage, filesystem, memory, system, graphics, network and sun categories) with what it examines, why it matters, the evidence found and the reasoning; checks that do not apply say exactly why (`no NVIDIA GPU detected`). `list`, `run ID`, `explain ID`, `--issues`, `--json`. `--fix` makes a restore point, tries the repairs of each issue as an ordered ladder (`--dry-run` shows the commands), re-checks after every rung, ends with exact manual commands when nothing worked, and prints what is still open and why. Filesystem category: Btrfs device counters, scrub, allocation, quotas, snapshots; ext4/XFS/FAT state; fragmentation with a defragmentation risk estimate; SMART/NVMe; kernel-log I/O errors; offline checks from the rescue system (`--deep`). Rewritten from scratch for Sunshine OS (version 2.1.0, no code taken from another tool); GPL-3.0-or-later |
| `suspcheck` | Checks AUR packages before building; hooks into paru (`PreBuildCommand`) and yay. Uses URLhaus, HaGeZi, Phishing.Database, Arch's hijacked-package list and sanctions lists; asks before risky builds and blocks the worst. Version 2.0.0; repo `tak0dan/suspcheck` |
| `sunshine-rescue` | From the live session: finds the installed system (LUKS, btrfs `@`, ext4, XFS), mounts it like fstab does and repairs package database, kernel, initramfs, GRUB, fstab; password reset, fsck, chroot |
| `sunshine-toolsync` | Pulls the newest tools from [sunshine-tools](https://github.com/tak0dan/sunshine-tools) (signed manifest, SHA-256 per file, rollback); `sunshine-update` runs it first |
| `sunshine-kernel` | Several kernels side by side (linux, lts, zen, hardened, CachyOS ...): install, remove, default boot entry |
| `sunshine-performance` | One switch for zram, sysctl, I/O schedulers, earlyoom, ananicy, TRIM, journal limits; `bench` prints the numbers |
| `sunshine-gaming` | Graphics stack for the detected GPU, Steam, Proton, Lutris, Gamemode, MangoHud, Gamescope and tuning |
| `sunshine-drivers` | Detects hardware and installs drivers: NVIDIA (open modules, DKMS for every kernel, Wayland settings, PRIME), Broadcom Wi-Fi, laptop helpers, guest tools |
| `sunshine-desktops` | Installs GNOME, Xfce, Cinnamon, MATE, Budgie, LXQt, COSMIC, i3, Sway, Hyprland, niri, Openbox, Qtile, bspwm or Awesome next to Plasma |
| `sunshine-snapshot` | Restore points with one backend per system (snapper on btrfs, timeshift on ext4 and others): list, create, delete, restore |
| `sunshine-boot-repair` | Rebuilds the initramfs, checks the kernel image, regenerates GRUB and its menu on an installed system |
| `sunshine-fix-pacman` | Clears stale locks, repairs a broken keyring, ranks mirrors, rebuilds damaged databases, repairs the AUR helper; every step reports what really happened |
| `sunshine-cleanup` | Frees disk space: old package files, unused packages (asks first), old logs, old restore points |
| `sunshine-update` | GUI entry point for the full update: system, AUR, Flatpak, migrations and health check. Shows the Sun logo in stock fastfetch and merges changed config files in nano (or meld/kdiff3) |
| `sunshine-update-notifier`, `sunshine-update-check` | User timer that checks for updates; the state drives the taskbar update widget (red dot: package updates; download arrow: a new release, Sunshine repository updates or more than 50 packages) |
| `sunshine-diagnose` | Full system diagnosis written to `~/Sunshine-Diagnostics` (the newest 20 are kept), 10 minutes after each graphical login and after every update |
| `sunshine-restore-visuals` | Pulls the themes and visual configs from [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) and applies them; offline it applies the installed ones and says what is missing |
| `sunshine-declare` | Sirius only: makes the system match `/etc/sunshine/declarative.toml` (pacman packages, Nix packages, services) |
| `sunshine-identity` | Keeps `os-release`, `lsb-release`, `issue` and `motd` as Sunshine OS; a pacman hook runs it after every update of `filesystem` |
| `sunshine-migration` | Moves a system between Suns (Arch base), builds a custom Sun from add-ons or changes only the look; a plan to read first, a restore point, a journal that survives an interruption, and undo. Repository [sunshine-migration](https://github.com/tak0dan/sunshine-migration), notes in [docs/SUNSHINE-MIGRATION.md](docs/SUNSHINE-MIGRATION.md). Part of `sunshine-base` since 0.9-108 (before: package in `repo-2026d`/`tools-2026d`, replaced by base); also builds custom Suns from add-ons of several Suns, with own name, colours and logo; `sunshine-migration compose` (window or terminal) composes it step by step since 0.9-109 |
| `sunshine-care-show` | Shows an event stream or a result as the first-aid timeline and a summary (`--report` leaves out personal data); `sunshine-health --json \| sunshine-care-show --health` works without the engine and says so. Part of `sunshine-base` since 0.9-108 (before: package in `repo-2026d`/`tools-2026d`, replaced by base); also builds custom Suns from add-ons of several Suns, with own name, colours and logo |
| `sunshine-info` | System information to paste into a support request |
| `sunshine-prompt` | Switch the terminal prompt style (`tokyo` or `pastel`) |
| `sunshine-term`, `sunshine-session` | Terminal with the Sunshine start-up animation, then fastfetch, then your shell |
| `sunshine-session-notice` | If Hyprland cannot start (for example inside VirtualBox), Plasma starts instead and tells you why |

### The care framework

The update, health and repair tools work as one framework behind one front door, `sunshine-care`. Design: [FRAMEWORK-SPEC](docs/FRAMEWORK-SPEC.md); selfheal, bootstrap and hooks: [FRAMEWORK-AUTOMATION](docs/FRAMEWORK-AUTOMATION.md); comparison with other systems: [FRAMEWORK-PARITY](docs/FRAMEWORK-PARITY.md); the words and the first-aid timeline: [CARE-UX](docs/CARE-UX.md); the look: [tools-style](docs/tools-style.md); tests: [FRAMEWORK-TESTS](docs/FRAMEWORK-TESTS.md).

- **Published to installed systems on 2026-12-25 (`repo-2026d` with 92 packages and `tools-2026d` 2026.12.25.1176, as `sunshine-update` delivers them; not in the 13.4.8.1.18 ISO):** `sunshine-health` 2.1.0 with an ordered ladder of repair strategies for every issue (the last rung is always manual, with the exact commands) and the `restart-needed` and `reboot-pending` checks; the `sunshine-update` ladders (lock wait, mirror failover, keyring repair, held packages, resume after an interruption, partial-upgrade guard, offline bundle, unattended policy, `--repair`); `sunshine-selfheal` (checks the tools against integrity manifests and restores what is missing or changed from the pacman cache, the repositories or a bundled copy), the bootstrap every tool starts with, `hook-run` (every pacman hook and unit runs through it with a timeout and a journal and always exits 0) and generated hooks and timers; the first-aid timeline (`care_ui.py`, `sunshine-care-show`) with Ukrainian, Spanish and French words; design system v2 with the new terminal and Qt looks; a fault-injection harness (`test/fault/run-all.sh`, 13 scenarios; [FRAMEWORK-TESTS](docs/FRAMEWORK-TESTS.md) lists 64 passing assertions and 5 known gaps, as written there and not rerun for this README).
- **The engine** lives in its own repository, [sunshine-care](https://github.com/tak0dan/sunshine-care) (version 0.1.0): the front door routes `check`, `update`, `restore` and `selfheal` to the tools above, with a small fix-ladder engine behind it. It is packaged (`pkgs/sunshine-care`, required by `sunshine-base`) and published in `repo-2026d` (sunshine-care 0.1.0), so an installed system gets the `sunshine-care` command with `sunshine-update`; the 13.4.8.1.18 ISO does not carry it.
- **Not yet:** `kernel-keep`, `post-initramfs-verify`, `post-boot-entry`, the user notification units and the Sunshine-channel restore source (listed in FRAMEWORK-AUTOMATION); the fault tests that need a VM (a real failed boot after an update, a real `mkinitcpio`, ESP repair, `grub-install`) were not run; a signed fix feed is a proposal only.
- **Also on main since 2026-12-24:** GRUB gets **Power off**, **Reboot** and **UEFI Firmware Settings** entries, in the live menu and on installed systems (`90_sunshine_power`, shipped by `sunshine-base`; the firmware entry exists only where GRUB can open the firmware, so a BIOS machine has none); checked by `test/test_boot_menus.py`, not on real hardware. `sunshine-base` acts only on a Sunshine system: one marker (`/var/lib/sunshine/flavor`) gates its hooks, `grub.d` scripts and login-screen and watchdog changes, so a converted or foreign system is left alone (in `sunshine-base` 0.9-99, published). The text installer clears each dialog box when it closes (a pty screen test covers it) and keeps the terminal for the progress graphs. These parts of the image are in the next ISO; the ISO is not published yet. The converter that turns another Arch-based system into SunshineOS, [sunshineos-repo](https://github.com/tak0dan/sunshineos-repo), now uses the real signed channel, records what it changes and has `--undo`; its own README lists what was and was not verified.

### Restore points

`snapper` takes timeline snapshots, `snap-pac` wraps every package update in a *pre* and *post* snapshot, and `grub-btrfs` lists them as bootable entries in the GRUB menu. Something broke? Reboot, choose "Sunshine OS snapshots" in the boot menu, then restore from Btrfs Assistant.

### Identity guard

A plain Arch update of the `filesystem` package would turn the system back into "Arch Linux". The `sunshine-identity` pacman hook puts the Sunshine OS identity back, so `fastfetch`, `os-release` and the login screen stay correct.

### Sunshine Store

One application for pacman, the AUR and Flatpak. Installed packages are marked and sources are colour coded. Source: [tak0dan/sunshine-store](https://github.com/tak0dan/sunshine-store).

## An installed system that cannot update

Systems installed from a 2026 ISO (`sunshine-base` 0.9 or later) can get stuck on one of three things, because the signing key, the
package channel and the files the tools sync wrote moved on after they were installed:

| What `sunshine-update` says | What is wrong |
|---|---|
| `not a good signature by a trusted key`, `the manifest signature is not valid: refusing this release` | the system trusts only older signing keys (2026 key before 2026-D) and the current release is signed by 2026-D |
| `cannot resolve "sunshine-starmap>=..." a dependency of "sunshine-base"` | a package that is updated from its own source is older than the base package asked for (`sunshine-base` 0.9-50 and later ask for no minimum versions) |
| `sunshine-base: /usr/share/... exists in filesystem` | files the tools sync installed as plain copies are now owned by the `sunshine-base` package, and the old updater cannot take them over |

**The fix is one script.** It needs only what such a system already has (bash, curl, gnupg, pacman, repo-keys):

```sh
curl -fsSLO https://raw.githubusercontent.com/tak0dan/SunshineOS/main/tools/sunshine-recover.sh
bash sunshine-recover.sh --check      # read only: shows the three facts above for this system
sudo bash sunshine-recover.sh         # fixes it (asks once), then runs sunshine-update
```

What it does, in this order, and stops at the first step that fails:

1. **Trust.** Downloads the public key of the current channel over HTTPS and accepts it only when its full fingerprint is exactly
   `D529E172B85954614BE625CDA74372511A583EBA` (2026-D). Pins it in `/etc/repo-keys/sunshine.pins`, then lets `repo-keys` verify the signed key history and the
   repository database. If that fails, the pin is removed again. Compare the fingerprint above with the one in the project's releases before running it.
2. **Channel.** Points `[sunshine]` in `/etc/pacman.conf` at `repo-2026d` (the old file is kept as `pacman.conf.pre-recover`) and refreshes the databases.
3. **Upgrade.** Installs `sunshine-keyring` (it brings the new `channels.conf` and pins, so this never has to be done again), then runs the full upgrade. The only files
   it ever overwrites are plain copies of `sunshine-base` or `sunshine-keyring` files that no package owns; any other conflict stops it with the list.
4. **Update.** Runs `sunshine-update`.

Do the same by hand if you prefer: get `sunshine.gpg` from the `repo-2026d` release, check its fingerprint with `gpg --show-keys`, add the fingerprint to
`/etc/repo-keys/sunshine.pins`, run `sudo repo-keys sync --name sunshine --url https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d --populate-trusted /usr/share/pacman/keyrings/sunshine-2026-trusted`,
change the `Server =` line of `[sunshine]` to the same address, and `sudo pacman -Syu`.

If the script stops anyway, nothing was removed: its last lines say which step and why. Systems on the older `repo-2026c` channel go through the same script.
Plug in the charger first; a package upgrade cut off halfway is the one thing nothing here can repair.

Newer `sunshine-update` versions also deal with these cases themselves: they refresh the signing keys before the tools, trust the current key through
`sunshine-trust-repair` (a pinned, checked recovery), leave out packages with broken dependencies and list them at the end, ask before stopping a running package
manager, and take over plain copies of `sunshine-base` files. The script above is for systems whose updater predates that.

## Build it yourself

Needs: Docker (your user in the `docker` group), `git`, `rsync`, about 30 GB of free disk (the build warns below 25 GB; a build leaves 15 GB of working data in a Docker volume) and a network connection. Nothing is installed on or changed in the host.

```sh
git clone https://github.com/tak0dan/SunshineOS
cd SunshineOS
./make-iso.sh          # clean checkout -> ISO in out/ (resumes where it stopped if re-run)
./make-iso.sh --clean  # rebuild image, AUR packages and the Hyprland payload from scratch
```

`make-iso.sh` runs these steps, each of which can also be run on its own:

| step | script | result |
|------|--------|--------|
| 1. builder image | `docker build -t sunshineos-builder .` | Arch container with archiso |
| 2. AUR packages | `build-aur.sh` (list from `tools/aur-list.sh`) | local pacman repo in `repo/` |
| 3. Hyprland payload | `tools/import-end4.sh`, `tools/build-venv.sh` | dotfiles, offline package repo and Python venv under `profile/airootfs/usr/share/sunshine/hyprland/` |
| 4. the ISO | `build.sh` | `out/*.iso` |

Some packages in `profile/packages.x86_64` and `hyprland/packages.txt` are not in the official repos. `tools/aur-list.sh` works out which, and `build-aur.sh` builds them from the AUR (or from `pkgs/<name>/PKGBUILD` when there is a local one). Packages and downloads are cached in `cache/` (override with `SUNSHINE_CACHE`); logs go to `logs/`. The scripts hand all output back to your own user, so no `sudo` is needed.

If an AUR dependency disappears upstream, add a replacement to `DEAD_DEP` at the top of `make-iso.sh` (or fix the `PKGBUILD` in `pkgs/`).

### Building with Docker Compose

`docker/` composes the ISO from freshly fetched sources and boot-tests it; see [docker/README.md](docker/README.md).

### Testing before the slow build

A release ISO takes much longer than a test build because of its compression. Most problems show up without it:

```sh
FAST=1 ./build.sh     # test image, light compression, written to out/fast/
test/smoke.sh         # boots it headless in QEMU with no network (about 3 minutes)
```

`test/smoke.sh` checks that the system boots and settles offline, has no failed units, that package files kept their permissions, that D-Bus, NetworkManager and the display manager run, and that the desktop session starts (screenshot in `test/tmp/smoke/`). Run it before every release build. The other scripts in `test/` boot the ISO in QEMU with UEFI or BIOS, attach throwaway disks, and drive the installer.

## Publishing

The primary download is the Cloudflare delivery through GitHub Releases. A browser-only JavaScript engine on the website is the secondary route: it fetches and joins the published parts in the page, though browser CORS rules can block it on some networks. Platform download scripts are the tertiary route.

```sh
tools/release-github.sh     # split out/*.iso into parts and create the GitHub Release (DRY=1 to preview)
SITE_DIR=<clone of the site repo> DOWNLOAD_URL=<Worker URL> JSON_ONLY=1 tools/release-github.sh   # write the release into the site's release.json
```

- `worker/iso-download.js` is the Worker's code (deploy it in the Cloudflare dashboard; it reads the site's `release.json`).
- The published name is `SunshineOS_<D>.<M>.<months>.<big>.<small>_<Release|Beta|Testing>_<date>.iso`: `<D>.<M>` and `<months>` come from a numbering anchor date kept in a local, git-ignored `ANCHOR` file (`<D>.<M>` is its day and month, `<months>` the whole months from it to the release date); `<big>.<small>` are the generation counters in the `VERSION` file; the channel is `Release` unless `SUNSHINE_CHANNEL=Beta|Testing`. Only `Release` files are served by the download button.
- **Suns.** The released distribution is one shared ISO with all Suns selected through the Starmap. A separate Sun ISO may be built for isolated installer diagnosis, but it is a private test artifact and is not published. Release maturity is expressed by the shared ISO channel (`Release`, `Beta` or `Testing`).
- The website lists the shared Starmap ISO and its compression profiles. The browser-only engine and platform scripts are alternate ways to retrieve those same published parts.
- To join the parts by hand: `cat SunshineOS_*.iso.part* > SunshineOS.iso`, then `sha256sum -c` against the `.sha256` file.
- The website reads `release.json`, so the version, file name, architecture and size on its button always match the newest release.

## Repository layout

| Path | Purpose |
| --- | --- |
| `profile/` | The archiso profile: `packages.x86_64`, `profiledef.sh`, `pacman.conf`, boot configs (`grub/`, `syslinux/`, `efiboot/`) and `airootfs/` (the files of the live system) |
| `profile/airootfs/usr/local/bin/` | The Sunshine commands and installer steps |
| `profile/airootfs/etc/calamares/` | Installer configuration, modules and branding |
| `hyprland/` | Package list of the Hyprland payload |
| `overlay/` | The source of truth for files laid over the system: `system/` (copied into `profile/airootfs/` by `tools/sync-overlay.sh` on every build; the copies are not tracked), `skel/` (the default user settings), `sirius/` (only for the Sirius edition) |
| `pkgs/` | `PKGBUILD`s of the local packages, including the editions (`sunshine-edition-*`), moons (`sunshine-moon-*`), the star map (`sunshine-starmap`) and the Calamares build with the Sunshine modules (built from the upstream release) |
| `catalogue/` | The app catalogue (`apps.toml`) and its translated texts (`i18n/<lang>.toml`) |
| `branding/` | Logos, icons, wallpapers, GRUB theme sources |
| `build.sh`, `make-iso.sh`, `build-aur.sh`, `Dockerfile` | The container build |
| `sunshineos-wsl-build.sh` | WSL 2 root filesystem builder: packages from `profile/`, overlays from `overlay/`, output `sunshineos.rootfs.tar.zst` |
| `tools/` | Import, art generation, venv and release scripts |
| `test/` | `vbox.sh` (a VirtualBox test VM you and the scripts use together: window plus guest control, SSH and shared clipboard), `static.sh` (run before every build; needs checkouts of `sunshine-keyring` and `sunshineos-repo`, set `SUNSHINE_KEYRING_SRC` and `SUNSHINE_REPO_SRC`: signing channel agreement, shell syntax, Python apps start, no `tr` shadowing, no `$variables` in Calamares commands, no drift between `overlay/system` and `profile/airootfs`), `wsl-static.sh` (syntax and unprivileged dry-run of the WSL builder), plus QEMU boot, install and smoke tests with throwaway disks |
| `worker/` | Cloudflare Worker that serves the ISO as one file |

The website lives in [tak0dan/sunshineos-site](https://github.com/tak0dan/sunshineos-site). The Hyprland configuration comes from [Sunshine_end4_Dots](https://github.com/tak0dan/Sunshine_end4_Dots), based on [end-4's dots-hyprland](https://github.com/end-4/dots-hyprland).

## Licences

- **Code:** GPL-3.0-or-later ([LICENSE](LICENSE)).
- **Network service** (`worker/`, the download Worker): AGPL-3.0-or-later ([worker/LICENSE](worker/LICENSE)).
- **Images** and other graphic elements: [SunshineOS Image License](https://github.com/tak0dan/sunshine-plasma-theme/blob/main/usr/share/licenses/sunshine-plasma-theme/WALLPAPERS-LICENSE), not the code licences.
- Third-party material keeps its owners' licences and notices.

---

## Stay with Ukraine

[![#StayWithUkraine](https://img.shields.io/badge/%F0%9F%87%BA%F0%9F%87%A6-%23StayWithUkraine-0057b7?style=for-the-badge&labelColor=ffd700)](https://unitedhelpukraine.org/how-you-can-help/)

<img src="docs/img/ukraine.svg" alt="The creator's country, Ukraine, was invaded by russia in 2014 and again, in full scale, in 2022. The war continues. #russiaIsATerroristState" width="100%">

[Bucha](https://en.wikipedia.org/wiki/Bucha_massacre) · [Irpin](https://en.wikipedia.org/wiki/Battle_of_Irpin) · [Crimea](https://en.wikipedia.org/wiki/Annexation_of_Crimea_by_the_Russian_Federation) · [Donetsk and Luhansk](https://en.wikipedia.org/wiki/War_in_Donbas) · [Crimean Tatars](https://en.wikipedia.org/wiki/Deportation_of_the_Crimean_Tatars) · [Abducted children](https://en.wikipedia.org/wiki/Deportation_of_Ukrainian_children_to_Russia) · [War crimes](https://en.wikipedia.org/wiki/Russian_war_crimes) · [The full-scale invasion](https://en.wikipedia.org/wiki/Russian_invasion_of_Ukraine)

**[How you can help →](https://unitedhelpukraine.org/how-you-can-help/)**

<p align="center"><b>#StayWithUkraine</b> &nbsp;·&nbsp; <b>#russiaIsATerroristState</b></p>
