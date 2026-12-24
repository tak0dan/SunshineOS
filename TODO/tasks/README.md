# SunshineOS task hub

Every open task, with its owner decision, where the work lives in this repository and what "done" means. Updated 2026-12-22. Partial work that is not in the repository is noted as such.

| # | Task | State |
|---|------|-------|
| 01 | [Priorus: new sun (Arch base, Portage packages)](01-priorus.md) | WIP branch only; hostile audit found unsafe failure handling and no real install evidence. Not in main or ready for the shared ISO. |
| 02 | [Midra: Gentoo stage3 sun, KDE Plasma, online-only](02-midra.md) | Prototype only; it cannot yet install a bootable system. Starmap entry stays disabled. |
| 03 | [Priorus art in yellow and purple](03-priorus-art.md) | Logo and five collection roles are published; theme/package/Starmap/site integration remains open. |
| 04 | [Midra art: wire what exists](04-midra-art.md) | Five wallpapers, logo, and collection are published; package/installer/site integration remains open. |
| 05 | [Betelgeuse: Fedora-level immutability](05-betelgeuse-immutability.md) | Research and design started; nothing merged. |
| 06 | [Test all suns](06-suns-test.md) | Calamares 3.4.2-29 source is published and its package is built locally; AUR adoption is pending. Starmap 1.1.14-8 source and signed Sunshine-repo package are published; source checks pass. The install matrix has 36 results (33 pass, 3 special-password installed-login failures still under diagnosis); the 65,535 desktop dependency combinations are running with zero failures so far. Eirwen's dual-firmware source fix still needs a fresh ISO install and same-disk BIOS/UEFI boots. Midra and Priorus still block the shared ISO. |
| 07 | [After the new ISO: site, READMEs, screenshots](07-after-iso-site.md) | Suns page and editions already list all suns (Priorus and Midra marked as not yet tested); screenshots missing. |
| 08 | [Finish testing the features shipped untested in 1.9](08-release-tests.md) | Default install, boot menu, repair mode, safe graphics and hibernation with resume were tried in a VM. |
| 09 | [WSL root filesystem and Docker builder](09-wsl-docker.md) | Static checks pass; builds not rerun since the earlier fixes. |
| 10 | [Sunshine Store and UNI](10-store-uni.md) | Store 0. |
| 11 | [Windows 10/11 installation tests](11-windows.md) | Not done; no clean Windows VM snapshot. |
| 12 | [Transition for systems that trust the old signing key](12-old-key.md) | Script ready; needs the old key (owner's desktop). |
| 13 | [Real runs of the newer packages](13-own-packages.md) | Unit tests pass; no real runs. |
| 14 | [AUR packages for the SunshineOS tools](14-aur.md) | Only sunshine-store is on the AUR. |
| 15 | [Loose ends](15-housekeeping.md) | Open. |
| 17 | [CursedC: HolyC/C/C++ language and Temple bridge](17-cursedc.md) | Prototype published: both translators, 28/28 Temple files translate, SHA-256 from C verified on real TempleOS in QEMU; no C++ yet. |
| 18 | [Asmodeus sun on CursedC](18-asmodeus.md) | Beta entry on the Temple installer path (own image, art package, uk/es/fr, tests); CursedC not shipped (prototype, no release); no VM install run yet. |
| 19 | [Competitive gaps before release](19-competitive-gaps.md) | Analysis done 2026-12-23 (docs/COMPETITION.md); fixes not started. |

See also: [Suns roadmap](../suns-roadmap.md), [Starmap suns](../../pkgs/sunshine-starmap/flavors/), [Starmap README](../../pkgs/sunshine-starmap/README.md), [release notes](../../docs/).

## Work made so far (published as work in progress, not merged to main)

| Task | Where | State |
|------|-------|-------|
| 01 Priorus | WIP branch [`wip/priorus`](https://github.com/tak0dan/SunshineOS/tree/wip/priorus) and [sunshine-portage](https://github.com/tak0dan/sunshine-portage) | hostile audit: preflight only checks URL reachability; setup/tree-sync/map failures can be ignored; no end-to-end install. |
| 02 Midra | [midra prototype](https://github.com/tak0dan/midra) | hostile audit: Stage 3 extraction prototype only; no installer path, trusted release pin, bootable target, recovery, or VM proof. |
| 06 Sun tests | branch [`wip/suntest`](https://github.com/tak0dan/SunshineOS/tree/wip/suntest) (test logs and QEMU boot/install helpers) | no results yet |
| 05 Betelgeuse | research only (no code yet) | not started in code |
| 03, 04 Art | [sunshineos-wallpapers](https://github.com/tak0dan/sunshineos-wallpapers) (`d7b1d79`) | Eliz/Eirwen/Midra collections recomposed and published; wallpaper package and Eirwen fetcher pins updated locally, signed repository publication and next ISO integration remain. |
