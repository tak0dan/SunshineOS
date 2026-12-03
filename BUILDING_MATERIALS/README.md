# BUILDING_MATERIALS

Curated snapshot of the SunshineOS build workspace (`/home/tak/sunshineos-build`), taken on **2026-12-03**.

This directory preserves the material needed to understand and reproduce the 1.9 build without committing multi-gigabyte ISO images, package caches, or private signing keys to Git.

## What is here

| Path | Contents |
| --- | --- |
| `src/` | Build source tree: scripts, overlay, profile, package recipes, tests, docs, branding, and the `dev/anesthesia-1130` working state. Generated payloads and package binaries are excluded. |
| `newpkgs/` | Source and recipes for the newer Sunshine packages (evolution, handoff, mirrors, pacman-guard, plasma-theme, preflight, snapshot, starmap, toolbox, unison, upgrade, sunshine4). Nested `.git` directories and compiled Python files are excluded. |
| `program/` | Build programme notes (`RESUME.md`, `REVIEW-2026-12-03.md`, `BACKLOG.md`, `STEAMOS-ARCHITECTURE.md`). Per-run ISO work directories are excluded. |
| `research/` | Research notes and comparisons. Extracted/third-party ISO trees are excluded. |
| `agents/`, `ai-answers/`, `shrimps/` | Team/agent instructions, prompts, answers, and task handoffs. |
| `scratch/` | Small build helpers, site work, PR drafts, and package assets. Binary package repos and kboot images are excluded. |
| `release-2026/tools-*` | Release helper scripts used for the December 2026 publication. |
| `signing/`, `signing-2026/public/` | Public signing key material only. Private keys, revocation certificates, and GnuPG private state are excluded. |
| `wallpapers-2026-12-02/` | Wallpaper source images and rendered variants. |
| `logs-*`, `*.log` | Top-level build/release logs from the workspace. |
| `RELEASE-ISO.sha256` | SHA-256 checksum for the 1.9 release ISO represented by the split release assets. |

## What is deliberately excluded

The source workspace is about **24 GB / 59,000 files**. The following were not copied:

- ISO images and ISO split parts (published separately as GitHub release assets).
- `src/out/`, `src/cache/`, `src/aur/`, `src/repo/`, `src/build/`, and compiled/generated payloads.
- `tools-local/` (VM images, Windows ISO, and local toolchains), `backups/`, `merge-src/`, and `release-2026/repo-*` binary repositories.
- Extracted third-party ISO trees under `research/isos/` and `research/eos-iso/`.
- Nested `.git` directories, `__pycache__`, `*.pyc`, `*.pkg.tar.*`, `*.src.tar.*`, `*.zst`, and other build artifacts.
- All private signing keys and GnuPG private state. Only public keys are included.
- Any single file larger than 99 MB (none were expected in the curated set).

## Release ISO

- Version: **SunshineOS 13.4.7.1.9**, release date **2026-12-03**
- Whole-image SHA-256: `973a5f072de2eb68ee0c212460c92f87b2b57e3231a713cd6daf7e3fd8a83c71`
- Split assets: `.iso.part1`, `.iso.part2`, `.iso.part3`
- GitHub release: `v13.4.7.1.9-release-2026-12-03`

The local split parts were checked against the published assets:

| Part | SHA-256 |
| --- | --- |
| `SunshineOS_13.4.7.1.9_Release_2026-12-03.iso.part1` | `2a9ad46f7bb639e8bc99bcdf7e2debb40873bb006a6ac9c6d6193d10c38431fd` |
| `SunshineOS_13.4.7.1.9_Release_2026-12-03.iso.part2` | `b5fa1a2ad994f9e3ea2b87e51043f39b7464e692a9c80fa75b86011962aac185` |
| `SunshineOS_13.4.7.1.9_Release_2026-12-03.iso.part3` | `f9c785b4074f2fd9c55ba6c079e53ee98f6dbe689fc0dd98becf902c21a4f082` |

Concatenating the three parts reproduces the whole-image SHA-256 above.

## How to use

Reassemble the ISO:

```sh
cat SunshineOS_13.4.7.1.9_Release_2026-12-03.iso.part1 \
    SunshineOS_13.4.7.1.9_Release_2026-12-03.iso.part2 \
    SunshineOS_13.4.7.1.9_Release_2026-12-03.iso.part3 \
  > SunshineOS_13.4.7.1.9_Release_2026-12-03.iso
sha256sum SunshineOS_13.4.7.1.9_Release_2026-12-03.iso
```

From `src/`, the usual build entry points are `build.sh`, `build-aur.sh`, and `make-iso.sh`; see `src/README.md` and `src/docs/RELEASING.md`.
