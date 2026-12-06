# SunshineOS ISO build — 2026-12-06 candidate d528e4

## Artifact

- ISO: `out/sunshineos-2026.12.06-x86_64.iso`
- SHA-256: `d528e4eaa12f251c949e0b50cfdc5a48e6160a36b4669ac2067d267d50b1e083`
- Size: 4,870,694,912 bytes.
- Format: ISO9660, BIOS and UEFI El Torito images, hybrid MBR/GPT.
- Root filesystem compression: Zstandard level 15, two workers, 1 GiB cap.
- Build workflow: `SUNSHINE_BUILD_JOBS=1 ZSTD_LEVEL=15 ./make-iso.sh` (AUR, overlay, Hyprland payload, then ISO orchestration).
- Previous candidate `3066cc8b` remains archived under `out/archive/`.

## Embedded payload verification

Read-only extraction of `arch/x86_64/airootfs.sfs` confirmed the installed Hyprland skeleton contains `dock.enable: true`, `dock.pinnedOnStartup: true`, and the `sunshine-menu` icon on the II overview control. The embedded package archives match staged inputs:

- `sunshine4-0.1.0-1-any.pkg.tar.zst`: `85eb6d5866f3a3af46143587bb42ed06510fa12a6e543c99a0d9b0ff306b5885`
- `sunshine-base-0.9-15-any.pkg.tar.zst`: `824a88181a4ab7a4eb0c32be5928959551f8649dcf70a03796e74367d5795eb3`

The full static suite and build-resource regression passed before this build. The generated patch has a mandatory blank unified-diff context line that `git diff --check` reports; other changed paths pass.

## Build observations and remaining gate

- During pacstrap in the build chroot, the PackageKit service refresh reported that D-Bus was unavailable; the transaction continued. The snap-pac post-snapshot hook printed `fatal library error, lookup self`; package installation still completed. These chroot-only hook messages need review against a live installed guest.
- This is a candidate, not yet published. It still needs a fresh UEFI VM regression for boot, Calamares partition/app selection and installation, GRUB scrolling, launcher appearance/action, and installed-system behavior. The previous installed guest remains untouched on workspace 5 until its authorized serial replacement.
- A second build invocation was accidentally expanded from an unquoted documentation heredoc. It was stopped during `/work` cleanup before pacstrap; the D528 ISO was already archived and has been restored to `out/` with the same verified hash. No second ISO was composed.

Runtime results and new source-only Plasma launcher change are in [REPORT.md](REPORT.md). D528 was installed and tested successfully, but it contains the Kickoff launcher. Current source advances `sunshine-plasma-theme` to 4.1.5-6 with native Kicker; rebuild and test that change before publishing.
