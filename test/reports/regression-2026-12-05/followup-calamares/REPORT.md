# Calamares follow-up: desktop package pruning failure

Date: 2026-12-05
ISO: `out/sunshineos-2026.12.05-x86_64.iso`
SHA-256: `7d2e83d2badb42cdf04bc9fb13daf64c11e35d1346d257dfd153947495360237`
Guest: UEFI, QEMU 4 vCPU / 4 GiB, 40 GiB disposable disk, 2D VGA; workspace 5.

## Result

The installer completed the main filesystem copy (the UI advanced to post-copy installation stages) but failed before completing final configuration/reboot. Calamares displayed **Selected desktops could not be configured** with detail: `could not remove unselected desktop packages: error: failed to prepare transaction (could not satisfy dependencies)`. The UI did not expose the package-specific dependency lines. Therefore the target OS files were copied, but this was not a successful installation.

Selected on the Apps page: XFCE and COSMIC. Unselected: GNOME and Sway. The installer module's exact pacman operation, reconstructed from source, is `pacman --root <target> --dbpath <target>/var/lib/pacman --config <target>/etc/pacman.conf -Rns --noconfirm <all unselected bundle package names>`.

The supported bundle package names come from `catalogue/apps.toml` and the installer allowlist:

- GNOME (unselected): `gnome-shell gnome-session gnome-control-center nautilus gnome-console gnome-text-editor gnome-system-monitor`
- XFCE (selected): `xfce4-session xfce4-panel xfdesktop xfwm4 xfce4-settings thunar xfce4-terminal xfce4-whiskermenu-plugin`
- Sway (unselected): `sway swaybg swayidle swaylock waybar foot wofi grim slurp`
- COSMIC (selected): `cosmic-app-library cosmic-applets cosmic-bg cosmic-comp cosmic-files cosmic-greeter cosmic-idle cosmic-initial-setup cosmic-launcher cosmic-monitor cosmic-notifications cosmic-osd cosmic-osk cosmic-panel cosmic-player cosmic-randr cosmic-screenshot cosmic-session cosmic-settings cosmic-settings-daemon cosmic-sound-theme cosmic-store cosmic-terminal cosmic-text-editor cosmic-theme-bundles cosmic-viewer cosmic-wallpapers cosmic-workspaces popsicle xdg-desktop-portal-cosmic`

## Logs and limitation

`calamares-error.png` preserves the full visible error. The detailed pacman transaction output was not recoverable: Calamares removed its temporary target root (`/tmp/calamares-root-*`) after the module failed; the live image had no `/var/log/pacman.log` and `journalctl -b -u calamares` returned `-- No entries --`. No target pacman log was available after cleanup. The screenshot only shows the top-level dependency failure, not the package names/dependency chain.

Source review reveals the module raises only `(done.stderr or done.stdout)`, which can discard stdout whenever stderr is nonempty. It also calls `pacman -Rns` on every unselected package as one transaction, so package dependencies or reverse-dependency constraints can make the complete removal set unsatisfiable. These are likely diagnostic gaps, not yet a proven exact dependency cause. Fix should preserve both streams, log argv/stdout/stderr/exit status to a durable Calamares log, and treat pruning as a dependency-aware operation that never blocks installation of an otherwise valid target. Reproduce with the live ISO's exact desktop catalogue and package DB before choosing a fallback removal policy.

## Other validated screens

UEFI plan showed GPT, a 2 GiB FAT32 EFI partition mounted at `/boot/efi`, a 38 GiB Btrfs system partition with `/home` as a Btrfs subvolume, and a 4 GiB swapfile (zram remains enabled). The Apps page exposed GNOME, XFCE, Sway, COSMIC; XFCE and COSMIC could be selected. BIOS partition flow and successful install remain untested.

## Cleanup

QEMU was shut down and exited. Removed only the disposable qcow2 disk, mutable OVMF vars, sockets and PID file; screenshots and QEMU/serial logs are preserved beside this report. Workspace 5 was restored to HDMI-A-1 workspace 2. ISO/source left intact. Host disk: about 145 GiB free; no QEMU/build process remains.

## Source remediation after this run

The Calamares hook now preserves command, exit status, stdout, and stderr in the target's `/var/log/sunshine-installer.log` when package pruning fails. It retries the removal set package by package, allowing independently removable packages to be pruned. If pacman still blocks a package because another installed package requires it, the hook logs and keeps that package, warns, configures the selected desktop, and lets installation continue. This means selected stacks remain; unselected stacks are removed where safe, while dependency-blocked package(s) may remain installed. The current ISO above does not contain this source change; a future ISO and installation run must validate it.

Regression test: `python3 -m unittest test.test_installer_apps` passed 14 tests. Before the fix, the focused dependency-conflict test reproduced the installer-stopping `RuntimeError`; after the fix it passed and asserts the run completes, both batch output streams are logged, and a dependency-blocked package is retained. `py_compile` and `git diff --check` also passed.
