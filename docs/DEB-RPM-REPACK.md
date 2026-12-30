# Running .deb and .rpm files on SunshineOS (repack)

Owner idea: a translation layer from `.deb`/`.rpm` to a proper PKGBUILD, so a downloaded file is installed as a normal, removable pacman package. `uni` is **not** involved and is not changed; this is a separate mechanism in the package `sunshine-repack` (`pkgs/sunshine-repack/`).

## What the user sees

- **Terminal, file path**: `chmod +x foo.deb && ./foo.deb` (or `/path/foo.rpm`) runs `sunshine-repack-open` through `binfmt_misc` (match by file content, not name; the kernel only dispatches files with the executable bit).
- **Terminal, habit**: `dpkg -i foo.deb`, `apt install ./foo.deb`, `dnf install foo.rpm` print the notice below and then hand the named file to the same tool. `apt install htop` only prints the notice.
- **Double-click**: `sunshine-repack.desktop` (`Terminal=true`, MIME `application/vnd.debian.binary-package`, `application/x-rpm`, both already defined by shared-mime-info) opens a terminal running the same prompt. Default association is in `overlay/system/etc/xdg/mimeapps.list`.

```
SunshineOS is Arch based: apt is not a package manager of this system.

Ways to install software here:
  - Sunshine Store, the graphical app store: open it from the menu or run `sunshine-store`
  - pacman and paru: Arch repositories and the AUR, for example `paru -S name`
  - uni: one command for many sources, for example `uni install name`
  - Flatpak: `flatpak install flathub name`
  - A .deb or .rpm file you downloaded: run it (`chmod +x file.deb && ./file.deb`) or double-click it

To look for it: `pacman -Ss htop`

Guide for newcomers: https://tak0dan.github.io/sunshine-store/install-software.html
```

```
UNVERIFIED THIRD-PARTY PACKAGE
  - This file was made for Debian, Ubuntu or Fedora, not for SunshineOS.
  - It is repacked as it is into a pacman package. Nothing from it runs during the repack, ...
  - Once installed it runs with your rights. Install only files from a source you trust.

Ready to install: cowsay-rpm 3.8.4
  Needs: bash perl
  The recipe you can read first: ~/.cache/sunshine-repack.XXXXXX/PKGBUILD
Build and install it? [y/N]
```
A refusal prints the reasons, then "Safer ways: the Sunshine Store, a Flatpak or an AppImage from the maker, or `distrobox`..." and the guide link. Strings are `loc` keys in the repo's i18n tsv (uk, es, fr, de).

## Pipeline (`debrepack.py`, ~365 lines, stdlib only)

1. **Inspect, no execution.** `bsdtar` (libarchive reads ar, rpm/cpio, gz/xz/zst) normalises the data payload to one plain tar; metadata comes from `control` (deb) or `rpm -qp` (rpm). Maintainer scripts are only *read*.
2. **Refuse or plan.** Rules below. Every refusal is listed at once, nothing is half-done.
3. **Payload tarball.** Allowed files, remapped to Arch's layout (`/bin,/sbin,/lib,/usr/sbin,/usr/games,/usr/lib/x86_64-linux-gnu,/usr/lib64,/usr/libexec` -> `/usr/bin` or `/usr/lib`), owner 0:0, as `NAME-VER-payload.tar.gz`; Debian `copyright` is copied to `usr/share/licenses/`.
4. **PKGBUILD**: `source=(payload)` + `sha256sums`, `pkgname=NAME-deb|NAME-rpm`, `conflicts=(NAME)`, `provides=(NAME=VER)` (so it never silently *replaces* the Arch package of the same name), pkgver/pkgrel/epoch from metadata (`-`,`:` folded to `_`), `depends` mapped, `backup=` from conffiles, original file name and sha256 in the header, warnings as comments. All values are shell-quoted.
5. **`makepkg -fd`** in a fresh cache dir (`setfacl -k`, so a default ACL cannot leak into file modes: the 0.9-106 lesson), inside `unshare -Un` (no network) when the kernel allows it. `-d`: runtime dependencies are pacman's job at install time.
6. **`sudo pacman -U`** after the user said yes. Result is a normal package: `pacman -Qi`, `-R`, file ownership, and `paru`/`pacman` upgrades work. (`paru -Bi DIR` on the generated directory is the same step; not exercised.)

### Dependency mapping
Debian `Depends`/`Pre-Depends` and rpm `Requires`, versions dropped (Arch is rolling: minimum-or-higher). Order: ignore-list (`dpkg`, `base-files`...) -> small table `DEP_MAP` (`libc6`->`glibc`, `python3`->`python`, `perl-interpreter`->`perl`...) -> same name exists in the sync DB (`pacman -Si`) -> naming convention (`libfoo-bar-perl`->`perl-foo-bar`, `python3-x`->`python-x`, Fedora `perl-Foo`->`perl-foo`) if that exists -> files and sonames via `pacman -F` (`/usr/bin/perl`, `libz.so.1`). Anything left is **unresolved and refuses** (the message adds "try AUR: ..."), unless `--allow-unresolved`. Proven useful: Debian's cowsay needs `libtext-charwidth-perl`; with the dependency silently dropped the program dies at start (`Can't locate Text/CharWidth.pm`), with the convention rule it installs `perl-text-charwidth` and works.

### Refusals (exit 2, reasons printed)
setuid/setgid bits, file capabilities, device/fifo nodes; kernel modules (`*.ko*`, `/usr/lib/modules`, `dkms.conf`); `/etc/pam.d`, `/etc/security`, `/etc/sudoers*`, `/etc/ld.so.conf.d`, `cron`, polkit rules, account databases, PAM modules; `/usr/local`, `/boot`, anything outside `usr etc opt var`, `..`, two files colliding after the usr-merge; unsupported architectures; **maintainer scripts** that do more than pacman hooks already do (a script whose every line is boilerplate, `ldconfig`, `update-desktop-database`, `gtk-update-icon-cache`... is dropped; any other line, including `useradd`, `systemctl`, `update-alternatives`, `setcap`, `dpkg-maintscript-helper`, makes it **refused**, never translated); debconf `config/templates` and triggers. Warned, not refused: systemd units (installed, never enabled), udev rules, `profile.d`/autostart entries, native ELF binaries.
Real example: `sudo_1.9.17p2-14_amd64.deb` is refused with 13 reasons (4 scripts, triggers, pam/sudoers, setuid `/usr/bin/sudo`, 5 unresolved libs).

### Trust model
An unverified binary stays an unverified binary: the tool never claims otherwise (banner every time, header comment in the PKGBUILD). Conversion executes nothing from the package (only `bsdtar`/`rpm -qp` parse it), keeps `-I` isolated Python, and is meant to run without network; the file's own signature is not checked (Debian/Fedora signatures are on repo metadata, not on a loose file). Installation is the same as any AUR build the user accepts: explicit confirmation, readable recipe kept on disk, sha256 of source and payload in it.

## Proof (container `archlinux:latest` + base-devel, python, rpm-tools, namcap; run with `--network none`, host untouched)

| file | result |
|---|---|
| `cowsay_3.03+dfsg2-8_all.deb` (Debian pool, pure Perl + data) | `cowsay-deb 3.03+dfsg2-8`: `depends=(perl perl-text-charwidth)`; `pacman -U`, `cowsay -f tux "deb ok"` works, `pacman -Qo /usr/bin/cowsay` -> `cowsay-deb`, `pacman -R` removes it. namcap: missing Maintainer tag, "perl may not be needed" warnings, and one `E`: python is used by an example script in `/usr/share/doc` and is not a dependency (accepted: an optional example). It first flagged `license=(custom)`; now `LicenseRef-unknown`. |
| `cowsay-3.8.4-5.fc44.noarch.rpm` (Fedora releases) | `cowsay-rpm 3.8.4-5`, `license=(GPL-2.0-or-later)`, `depends=(bash perl)`; install, run, remove round trip OK; two empty-directory warnings from namcap. |
| `sudo_1.9.17p2-14_amd64.deb` | refused (above). |
| synthetic deb with `postinst`: `useradd -r svc; systemctl enable evil` | refused: `maintainer script postinst does more than pacman hooks do: useradd -r svc; systemctl enable evil`. |

Not proven: `unshare -Un` (Docker's seccomp denies it; the tool prints a warning and builds without it, the container itself had no network), live `binfmt_misc` registration and double-click (would change the host; the rule format is checked by a unit test), `paru -Bi`, `debtap` end to end (it installs from the AUR, but needs `debtap -u` with root, a few hundred MB of databases and interactive prompts; not completed).

## Research: how others do it, and where it is a bad idea

- **debtap** (AUR): converts deb to pkg.tar.zst, builds its own dependency database from Debian/Arch file lists, interactive (package name, license, editor), translates maintainer scripts into `.INSTALL`. Heavier and interactive; its script translation is what this design deliberately refuses to do. Known limits: many packages need manual dependency fixes.
- **alien** (Debian side): deb<->rpm<->tgz; runs on Debian-like systems and keeps scripts; no Arch dependency mapping.
- **`makepkg` with `source=(foo.deb)`** is how many `-bin` AUR packages work (`bsdtar -xf data.tar.*`): same idea as here, but written by hand per package, with a reviewed dependency list. This tool automates exactly that and records the checksum.
- **Nix**: `dpkg`-based fetchers plus `autoPatchelfHook` rewrite RPATHs against Nix store libraries: robust for ELF, impossible here (no store). **distrobox/toolbox**: run the file in its native distro in a container; the correct answer for anything that needs scripts, services, or ABI-sensitive libraries. **AppImage/Flatpak**: bundle libraries; preferred when the maker offers them.
- **Bad ideas, hence refusals or warnings**: Debian->Arch name mapping is guesswork (the root of most breakage); maintainer scripts assume `dpkg`/`debconf`/`update-alternatives`/users and run as root; library ABI (Debian's older or newer glibc/OpenSSL soname, `/usr/lib/x86_64-linux-gnu` paths that programs hardcode); kernel modules/DKMS (built against the wrong kernel, run in ring 0); setuid/capabilities and PAM/sudoers (privilege); systemd units and udev rules (run as root); `/usr/local`; and conversion of unsigned third-party code in general.
- Pitfall found: a mapped name can be correct but *fresh containers lack the sync database*; the tool needs `pacman -Fy`/`-Sy` done first (the system updater already does it).

## Terminal education without touching `uni` or shells
`/usr/bin/apt apt-get aptitude dnf yum dpkg` are symlinks to one script (`sunshine-foreign-pm`), so the answer works in every shell and in scripts that call them, with no `command_not_found_handle` per bash/zsh/fish. Costs: `conflicts=(apt aptitude dpkg dnf yum)` (a real one is a file conflict anyway), and install scripts that probe `command -v apt` get a failing `apt` (the same failure they would have had). `rpm` is **not** stubbed: `rpm-tools` is a dependency (metadata parsing) and owns the command; note that a raw `rpm -i x.rpm` there would bypass pacman, so it is worth a later guard.

## Packaging
New package `sunshine-repack` 0.1.0-1 (its own `PKGBUILD` in `pkgs/sunshine-repack/`: `debrepack.py`, `sunshine-repack-open`, `sunshine-foreign-pm`, binfmt conf, desktop file). `sunshine-base` bumps to 0.9-114 for the new i18n rows and the MIME defaults. A converted system needs only `pacman -S sunshine-repack`. Open decision for the owner: make it a dependency of `sunshine-base`, or leave it opt-in (current).

## Tests
`test/test_debrepack.py`: control parsing, version/epoch/pkgrel, dependency table/convention/file lookup, rpm requires classification, remap, every refusal rule, script classification (including `ldconfig; rm -rf /`), PKGBUILD quoting, the apt answer, and the binfmt rules. `test/test_i18n.py` and `test_i18n_coverage.py` cover the new strings.
