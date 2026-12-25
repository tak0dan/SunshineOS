# SunshineOS project hub

This repository is the canonical hub for the SunshineOS project. It owns the operating-system build, installer, system configuration, and release integration. Related components keep their own repositories and release versions; this file is the index that connects them.

```text
                              SunshineOS
                                  |
              +-------------------+-------------------+
              |                   |                   |
              v                   v                   v
       OS and installer      System packages      Desktop and site
       ISO, WSL, Calamares    sunshineos-repo      themes and assets
              |                   |
              +---------+---------+
                        v
          Development, testing and audit records
          SunshineOS_Development-Testing
```

```text
UNI-pkg-manager (package engine)
              |
              v
sunshine-store (graphical and terminal front ends)
              |
              v
Linux and Windows package sources
```

## Related repositories

### Core and delivery

| Repository | Responsibility |
|---|---|
| [SunshineOS](https://github.com/tak0dan/SunshineOS) | OS source, archiso profile, ISO/WSL builders, installer configuration, system tools, package catalogue, desktop integration. |
| [sunshineos-repo](https://github.com/tak0dan/sunshineos-repo) | Package recipes, repository metadata, release staging, and package publication tooling. |
| [sunshineos-site](https://github.com/tak0dan/sunshineos-site) | Public website, installation information, and release pages. |
| [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) | Shared visual assets used by the site and desktop packages. |
| [SunshineOS_Development-Testing](https://github.com/tak0dan/SunshineOS_Development-Testing) | Cross-repository TODOs, testing plans, audit reports, logs, screenshots, and verification evidence. |
| [repo-keys](https://github.com/tak0dan/repo-keys) | Verifies signed repository metadata and manages trusted signing keys during repository transitions. |
| [sunshine-keyring](https://github.com/tak0dan/sunshine-keyring) | Ships channel addresses, trusted key pins, and the pre-update trust hook used by SunshineOS. |

### Package engine and Store

| Repository | Relationship |
|---|---|
| [UNI-pkg-manager](https://github.com/tak0dan/UNI-pkg-manager) | Package engine used by Sunshine Store. |
| [sunshine-store](https://github.com/tak0dan/sunshine-store) | Graphical front end and terminal entry point for UNI. |
| [sunshine-store AUR package](https://aur.archlinux.org/packages/sunshine-store) | Arch package recipe and release source for the Store. |

### OS components

| Repository | Responsibility |
|---|---|
| [sunshine-snapshot](https://github.com/tak0dan/sunshine-snapshot) | Restore-point backend selection and reconciliation. |
| [sunshine-pacman-guard](https://github.com/tak0dan/sunshine-pacman-guard) | Package-manager safety checks. |
| [sunshine-preflight](https://github.com/tak0dan/sunshine-preflight) | Update preflight checks. |
| [sunshine-mirrors](https://github.com/tak0dan/sunshine-mirrors) | Mirror selection and health. |
| [sunshine-handoff](https://github.com/tak0dan/sunshine-handoff) | Installed-package handoff and variant resolution. |
| [sunshine-toolbox-qt](https://github.com/tak0dan/sunshine-toolbox-qt) | Desktop utility interface. |
| [sunshine-evolution](https://github.com/tak0dan/sunshine-evolution) | Update and migration engine. |
| [sunshine-migration](https://github.com/tak0dan/sunshine-migration) | Moves a system between Suns, builds a custom Sun from add-ons, changes the look (journal, undo). Packaged as `pkgs/sunshine-migration`. |
| [sunshine-care](https://github.com/tak0dan/sunshine-care) | Engine of the care framework (update, health, repair, self-repair): a skeleton, not packaged yet. Specification: `docs/FRAMEWORK-SPEC.md`. |
| [sunshine-plasma-theme](https://github.com/tak0dan/sunshine-plasma-theme) | Standalone Plasma theme. |
| [sunshine-upgrade](https://github.com/tak0dan/sunshine-upgrade) | Installed-system upgrade workflow. |
| [sunshine-unison](https://github.com/tak0dan/sunshine-unison) | Shared desktop integration. |
| [sunshine-starmap](https://github.com/tak0dan/sunshine-starmap) | Installer destination and release-identity UI. |
| [sunshine4](https://github.com/tak0dan/sunshine4) | Desktop extension work, being reshaped around end4. |

## Working across repositories

1. Keep implementation and tests in the repository that owns the component. Do not copy component source here as a second source of truth.
2. Track cross-repository work in [SunshineOS_Development-Testing](https://github.com/tak0dan/SunshineOS_Development-Testing); link each item to its source PR, release tag, and test evidence.
3. Keep dependencies and release order explicit. For example, release the UNI engine before a Store version that requires it, build packages before the ISO, and publish the signed repository channel before an image that consumes it.
4. Keep test builds separate from the stable ISO and signed repository channels. A merged code change is not a release until its required checks and build evidence are recorded.
5. Use one GitHub Projects board for shared work across these repositories, with fields for component, source repository, release gate, and verification state.
6. Keep unrelated and private projects outside this public project map and its board.
7. Pull request policy, template and contributing guide for every repository live in [tak0dan/.github](https://github.com/tak0dan/.github); a repository may add stricter rules.

## Reference layouts

This layout keeps source repositories separate while giving the project one clear entry point. EndeavourOS links its ISO, Calamares, package lists, and package recipes from its development organization. CachyOS also maintains separate component repositories and a shared Projects area.

- [EndeavourOS development organization](https://github.com/endeavouros-team)
- [CachyOS organization and Projects](https://github.com/CachyOS)
