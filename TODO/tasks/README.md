# SunshineOS task hub

Every open task, with its owner decision, where the work lives in this repository and what "done" means. Updated 2026-12-16. Partial work that is not in the repository is noted as such.

| # | Task | State |
|---|------|-------|
| 01 | [Priorus: new sun (Arch base, Portage packages)](01-priorus.md) | Design started and partial code exists on the owner's machine; nothing is merged. |
| 02 | [Midra: Gentoo stage3 sun, KDE Plasma, online-only](02-midra.md) | Preview only: the sun is on the Starmap greyed out; roadmap in [`TODO/suns-roadmap.md`](../suns-roadmap.md). |
| 03 | [Priorus art in yellow and purple](03-priorus-art.md) | Not started beyond the brief. |
| 04 | [Midra art: wire what exists](04-midra-art.md) | Not done. |
| 05 | [Betelgeuse: Fedora-level immutability](05-betelgeuse-immutability.md) | Research and design started; nothing merged. |
| 06 | [Test all suns](06-suns-test.md) | 418 tests pass, 1 skipped; fresh Sirius install verified; remaining Arch Suns and Nix/Gentoo installers remain open. |
| 07 | [After the new ISO: site, READMEs, screenshots](07-after-iso-site.md) | Suns page and editions already list all suns (Priorus and Midra marked as not yet tested); screenshots missing. |
| 08 | [Finish testing the features shipped untested in 1.9](08-release-tests.md) | Default install, boot menu, repair mode, safe graphics and hibernation with resume were tried in a VM. |
| 09 | [WSL root filesystem and Docker builder](09-wsl-docker.md) | Static checks pass; builds not rerun since the earlier fixes. |
| 10 | [Sunshine Store and UNI](10-store-uni.md) | Store 0. |
| 11 | [Windows 10/11 installation tests](11-windows.md) | Not done; no clean Windows VM snapshot. |
| 12 | [Transition for systems that trust the old signing key](12-old-key.md) | Script ready; needs the old key (owner's desktop). |
| 13 | [Real runs of the newer packages](13-own-packages.md) | Unit tests pass; no real runs. |
| 14 | [AUR packages for the SunshineOS tools](14-aur.md) | Only sunshine-store is on the AUR. |
| 15 | [Loose ends](15-housekeeping.md) | Open. |

See also: [Suns roadmap](../suns-roadmap.md), [Starmap suns](../../pkgs/sunshine-starmap/flavors/), [Starmap README](../../pkgs/sunshine-starmap/README.md), [release notes](../../docs/).

## Work made so far (published as work in progress, not merged to main)

| Task | Where | State |
|------|-------|-------|
| 01 Priorus | branch [`wip/priorus`](https://github.com/tak0dan/SunshineOS/tree/wip/priorus) (sun definition, preflight, art package skeleton, starmap wiring) and the new repository [sunshine-portage](https://github.com/tak0dan/sunshine-portage) (interpreter, design, Arch container test) | unfinished, untested end to end |
| 02 Midra | branch [`wip/midra`](https://github.com/tak0dan/SunshineOS/tree/wip/midra) (stage3 installer with signature-verified download, chroot steps, binhost, update/rollback, unit tests, end-to-end scripts) | unfinished; the sun stays unavailable |
| 06 Sun tests | branch [`wip/suntest`](https://github.com/tak0dan/SunshineOS/tree/wip/suntest) (test logs and QEMU boot/install helpers) | no results yet |
| 05 Betelgeuse | research only (no code yet) | not started in code |
| 03, 04 Art | nothing yet | not started |
