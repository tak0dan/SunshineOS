# The Sunshine repository family

Status of this page: **design plus a first skeleton**. What exists is marked *implemented*, *skeleton* or *not implemented* in the last column of every table. Nothing described as new is published or enabled anywhere.

## 1. What exists today, and what is added

| Today | Address | Built by | Published by | Read by |
|---|---|---|---|---|
| pacman repository `[sunshine]` | release `repo-2026d` of `tak0dan/sunshineos-repo` | `scripts/release-channels.sh` | `scripts/publish.sh` | pacman, `sunshine-repo`, `sunshine-update` |
| tools channel (the files of `/usr/local/bin/sunshine-*`) | release `tools-2026d` of `tak0dan/sunshine-tools` | `tools/publish-tools.sh --build` | `tools/publish-tools.sh --publish` | `sunshine-toolsync` |
| Gentoo tools (Midra, Priorus) | repository `tak0dan/sunshine-tools-gentoo`, tag `v0.1.1`; Midra installs it with `make install` | upstream tag | the tag | `midra-chroot.sh`, package `sunshine-tools-gentoo` (Priorus) |
| NixOS tools (Eirwen, Sirius) | repository `tak0dan/sunshine-tools-nixos`, tag `v0.1.1`, pinned by `fetchTarball` and sha256 in `nixos/eirwen/configuration.nix` | upstream tag | the tag | the NixOS build |
| optional third-party repositories | `repos.toml` (CachyOS, Athena, Garuda, SteamOS) | - | - | `sunshine-repos` |

The family keeps these and names them. Nothing is renamed.

| Member | Base | What it is | Address | Status |
|---|---|---|---|---|
| `sunshine-repo` | Arch (Sol, Betelgeuse, Capella, Polaris, Canopus, Eliz, Priorus' Arch half) | the existing pacman `[sunshine]` repository plus the tools channel | unchanged: `repo-2026d`, `tools-2026d`, section `[sunshine]` | implemented (it is the repository in use) |
| `sunshine-repo-gentoo` | Gentoo (Midra, Priorus' Portage half) | portage overlay `sunshine-gentoo` | git `tak0dan/sunshine-repo-gentoo` (root = overlay), tag `repo-gentoo-2026d`, signed tarball | skeleton, generator tested; the git repository does not exist yet |
| `sunshine-repo-nix` | Nix (Eirwen, Sirius) | overlay + flake `sunshine-nix` | git `tak0dan/sunshine-repo-nix` (root = flake), tag `repo-nix-2026d`, signed tarball | skeleton, generator tested; the git repository does not exist yet |
| `sunshine-ferum` | Arch (Ferruginea; opt-in for every other Arch Sun) | the Rust tools `<tool>-rust` and `sunshine-ferum-*` | git `tak0dan/sunshine-ferum` (README + licence), release `repo-ferum-2026d` is the pacman repository `[sunshine-ferum]` | published and signed: release `repo-ferum-2026d` holds `sunshine-clock-rust`, `sunshine-conflicts-rust`, `sunshine-update-space-rust`, `sunshine-prompt-rust`, `sunshine-rust-switch` and `sunshine-ferum-tools`; address from `repos.toml` `release_repo` |
| `sunshine-sangvine` | Arch (Sangvinius; opt-in for every other Arch Sun) | the Blood tools `<tool>-blood` and `sunshine-sangvine-*` | git `tak0dan/sunshine-sangvine`, release `repo-sangvine-2026d` is the pacman repository `[sunshine-sangvine]` | published and signed: release `repo-sangvine-2026d` holds `sunshine-clock-blood`, `sunshine-conflicts-blood`, `sunshine-update-space-blood`, `sunshine-prompt-blood` and `sunshine-blood-lang`; address from `repos.toml` `release_repo` |
| `sunshine-repo-testing` | all | the ALPHA channel: pacman `[sunshine-testing]`, portage overlay `sunshine-testing`, nix flake `sunshine-testing` | one git repository `tak0dan/sunshine-repo-testing`: its root is the overlay and the flake, its release `repo-testing-2026d` is the pacman repository | opt-in command implemented; empty skeleton generator tested; repository does not exist yet |

### The order of the family sections, per Sun

pacman takes a package from the first repository that has it, so the order is who wins. **The order lives in data, not in code:** the flavor JSON key `repo_order` (a permutation of the family sections of `repos.toml` `[family].sections`), found on the Sun or on the nearest Sun of its `parent` chain; a Sun without one uses the order of `repos.toml`. A list that is not a permutation of the family is ignored (never half-applied). `repo_order.py` (`repo_order_for_sun`) is the only code that reads it; `sunshine-repo order|ensure`, the pacman hook `91-sunshine-repo`, `sunshine-repos`, `sunshine-health` (checks `repo-order` and `family-repos`) and the update tools all go through it. core, extra, multilib, chaotic-aur and blackarch always come before the family; every other repository (garuda, athena, a user's own) after it.

| Sun | Order, first wins | On by itself |
|---|---|---|
| Sol, Betelgeuse, Capella, Polaris, Canopus, Eliz, Priorus, Sirius, custom Suns, every other Arch Sun | `[sunshine]` -> `[sunshine-ferum]` -> `[sunshine-sangvine]` | only `[sunshine]`; the other two by `sudo sunshine-repo ferum\|sangvine enable` |
| Ferruginea | `[sunshine-ferum]` -> `[sunshine-sangvine]` -> `[sunshine]` | `[sunshine-ferum]` (flavor `repos: ["ferum"]`); sangvine on request |
| Sangvinius (child Sun of Ferruginea) | `[sunshine-sangvine]` -> `[sunshine-ferum]` -> `[sunshine]` | `[sunshine-sangvine]` and, through its parent, `[sunshine-ferum]` |

Flavor keys (schema, all optional, tested by `pkgs/sunshine-starmap/tests/test_repo_family.py`): `parent` (id of an existing Sun, no cycle: the Sun inherits the parent's `repos` and `repo_order`), `repos` (ids from `repos.toml`: `ferum`, `sangvine`) and `repo_order`. A new Sun that wants another order adds one line to its own JSON; no code changes. Only Ferruginea and Sangvinius carry these keys today; nothing is enabled for an existing Sun.

Rules that make the order safe: a package name exists in one family repository (`-rust` in ferum, `-blood` in sangvine; the release builder refuses other names and any file that `[sunshine]` owns), so the order only decides ties that the naming rule already forbids, and it cannot make a Rust or Blood tool replace an original by accident. `sunshine-repos sun [status|apply] [SUN]` prints what a Sun wants and switches on what it names (the pinned key is checked first, `pacman.conf` is restored if the database sync fails, `--dry-run` changes nothing); it never switches anything off. The installer (`sunshine-flavor apply`) calls `sunshine-repos sun apply <sun>` before the Sun's packages are installed, online only. A section that the installer or the user wrote by hand counts as on.

### Names: is `sunshine-repo` a rename?

**No. `sunshine-repo` is the name of the family and of the Arch member; nothing installed changes.** There are four layers and only the first is new:

| Layer | Arch | Gentoo | Nix | Testing |
|---|---|---|---|---|
| family / product name | `sunshine-repo` | `sunshine-repo-gentoo` | `sunshine-repo-nix` | `sunshine-repo-testing` |
| name inside the package manager | pacman `[sunshine]` | portage `sunshine-gentoo` | flake `sunshine-nix` | pacman `[sunshine-testing]`, portage `sunshine-testing`, flake `sunshine-testing` |
| release tag | `repo-2026d` (+ `tools-2026d`) | `repo-gentoo-2026d` | `repo-nix-2026d` | `repo-testing-2026d` |
| git repository | `tak0dan/sunshineos-repo` (the converter; it also holds the release) | `tak0dan/sunshine-repo-gentoo` | `tak0dan/sunshine-repo-nix` | `tak0dan/sunshine-repo-testing` |

The tag is always `repo-<member>-<suffix>` with the suffix of the signing generation (`2026d` = key 2026-D), and Arch keeps its short form `repo-<suffix>` because installed systems point at it (`/usr/share/sunshine/channels.conf`, package `sunshine-keyring`). The `sunshine-repo` **command** (`/usr/local/bin/sunshine-repo`: check, ensure, order) already exists and guards the `[sunshine]` section; it is extended, not replaced (section 5). If the Arch repository is ever renamed, the migration is: publish the new release, ship a `sunshine-keyring` that points `channels.conf` at it, keep the old release alive for one key generation. This round does not do that.

## 2. Which tool goes where

The rule: **a repository carries the implementation that works on its base, under the same command name.** `docs/tools-matrix.md` stays the matrix of what each sun can do; this table says which repository delivers it.

| Group | Arch (`sunshine-repo`) | Gentoo (`-gentoo`) | Nix (`-nix`) | Testing |
|---|---|---|---|---|
| pacman machinery: `sunshine-fix-pacman`, `-pacnew`, `-keyring-ensure`, `-hold-explicit`, `-trust-repair`, `-state-hook`, `sunshine-pacman-guard`, `sunshine-mirrors`, `sunshine-repo`, `sunshine-keyring`, `repo-keys`, `sunshine-cachyos-*`, `sunshine-blackarch-repo` | yes | no | no | never |
| snapshots of the Arch kind: `sunshine-snapper-tools`, grub-btrfs hooks, `sunshine-snapshot`, `sunshine-boot-rebuild`, `sunshine-dkms-rebuild` | yes | the Gentoo `sunshine-snapshot` comes from `sunshine-tools-gentoo` | generations replace snapshots | no |
| the care tools with a per-base implementation: doctor, update, update-check, health, fix, repos, services, drivers, kernel | yes (`sunshine-update`, `sunshine-health`, ...) | `sunshine-tools-gentoo` (ebuild `app-admin/sunshine-tools-gentoo`, **implemented as ebuild, first**) | `sunshine-tools-nixos` (**skeleton** `pkgs/sunshine-tools-nixos.nix`, the same pin as Eirwen) | no |
| read-only reporters and data without a package-manager dependency: art, icon theme, plasma theme, fastfetch logos, wallpapers, `sunshine-flavor` data | yes | planned (needs a source tag per package; not started) | planned | no |
| the signing key | package `sunshine-keyring` | ebuild `sec-keys/openpgp-keys-sunshine` (**implemented**, the key file is exported from the pinned keyring by the generator) | the flake tag is verified with `git verify-tag` against the same key (not automated) | same key |
| Rust ports `<tool>-rust` | `sunshine-ferum` (Ferruginea: on by default; others: opt-in) | no | no | no |
| Blood ports `<tool>-blood` (Arch Suns) | `sunshine-sangvine` (Sangvinius: on by default; others: opt-in) | alpha | alpha | the generic alpha copy of a port that has no Sun yet, and Gentoo/Nix bases where Blood runs |
| CursedC ports `<tool>-cursedc` (TempleOS suns) | yes: published in stable `[sunshine]` (`cursedc`, `sunshine-temple-cmd-cursedc`, `-undocheck-cursedc`, `-updiff-cursedc`), for the Arch build host | no | no | only a new, unpublished port; the Temple base has no package manager of the three kinds, so its tools are delivered by the Temple CD converter |
| experiments | no | no | no | yes |

Rules that keep the table true: a package name exists in **one** repository of a base. Testing never uses a stable name: a port is `foo-blood` or `foo-cursedc` (the published CursedC ports have been promoted to `[sunshine]`), so it cannot shadow `foo`. pacman takes a package from the first repository that has it and `[sunshine-testing]` is placed after `[sunshine]` by `repo_order.py`; `scripts/release-family.sh --repo testing --stable-packages DIR` also refuses a name or a file that the stable repository owns.

**Promotion:** publish the package in the stable repository, then drop it from testing in the next testing release. In between, the stable copy wins.

## 3. Trust, per base

All members are signed by the pinned key **D529E172B85954614BE625CDA74372511A583EBA** (`/usr/share/repo-keys/sunshine.pins` from `sunshine-keyring`), through the same `release/lib.sh` functions (`use_key`, `require_pinned`, `sign_file`, `check_sig`), so a key rotation (`repo-keys`) rotates every member together. A member is only built when its key is pinned.

| | pacman (Arch, testing) | portage overlay (Gentoo, testing) | nix (Nix, testing) |
|---|---|---|---|
| what is signed | every package, the database and the files database (detached `.sig`); `SigLevel = PackageRequired DatabaseOptional` | the overlay's git commits and tag `repo-gentoo-2026d`; the release tarball (`.tar.xz` + `.sig`) for offline and installer use | the flake's git tag and the release tarball; a binary cache, when one exists, signs its narinfo with its **own** ed25519 key |
| how a client verifies | pacman, with the key in the pacman keyring | `repos.conf`: `sync-git-verify-commit-signature = yes` and `sync-openpgp-key-path = /usr/share/openpgp-keys/sunshine.asc` | flake input pinned by `flake.lock` (narHash); `git verify-tag`; cache: `trusted-public-keys` in nix.conf / `nix.settings.trusted-public-keys` |
| where the key comes from | `sunshine-keyring` | ebuild `sec-keys/openpgp-keys-sunshine` (after the first sync; the Midra installer puts the same file there before the first sync) | the installer writes the cache key into the NixOS configuration |
| binary packages | the packages themselves | none needed: the overlay holds ebuilds (scripts), the compiled tools come from the Gentoo binhost. A signed own binhost would use `binrepos.conf` (`sync-uri`, `verify-signature = true`), `FEATURES="binpkg-request-signature"` and `getuto` for the keyring | cache not built yet: **not implemented** |

Sources read for this section: Gentoo wiki, *Binary package quickstart* (`verify-signature` in `binrepos.conf` since portage 3.0.74, `FEATURES="binpkg-request-signature"`, `getuto`, `sync-uri`) <https://wiki.gentoo.org/wiki/Binary_package_quickstart>, fetched 2026-12-29; Nix manual, `nix key generate-secret` / `nix store sign` (`--key-name` as the name clients look up, secret key file, public key for verification) <https://nix.dev/manual/nix/stable/command-ref/new-cli/nix3-key-generate-secret.html>, fetched 2026-12-29. The portage options `sync-git-verify-commit-signature` and `sync-openpgp-key-path` and the make.conf variables for signing own binary packages (`BINPKG_GPG_SIGNING_KEY`, `BINPKG_GPG_SIGNING_GPG_HOME`) are from the portage(5) and make.conf(5) manual pages; the second pair was not re-checked against a current page. Nix does not verify git signatures itself: the guarantee is the pinned hash plus a manual or scripted `git verify-tag`.

**Why one key, and why the nix cache key is separate:** a nix binary cache signs with Nix's own key format (ed25519 `name:base64`), so it cannot be D529. The cache's public key is published inside the D529-signed tarball of `sunshine-repo-nix`, which ties it to the pinned key.

Testing uses the same key on purpose: a second key would need its own rotation story. The protection against alpha packages is not trust but opt-in (section 5).

## 4. Versions and releases

| Member | Package versions | Release/tag | Built by |
|---|---|---|---|
| `sunshine-repo` | `pkgver-pkgrel` of the PKGBUILD, as today | `repo-2026d`, `tools-2026d` | `scripts/release-channels.sh` (default `--repo arch`) |
| `sunshine-repo-gentoo` | ebuild version = upstream version (`sunshine-tools-gentoo-0.1.1.ebuild`); the key ebuild is `openpgp-keys-sunshine-2026.4` (year, then the letter as a number: D = 4) | `repo-gentoo-2026d` | `scripts/release-channels.sh --repo gentoo` |
| `sunshine-repo-nix` | the pinned upstream tag inside `pkgs/*.nix` | `repo-nix-2026d` | `scripts/release-channels.sh --repo nix` |
| `sunshine-repo-testing` | alpha packages use `pkgver` `0.x`; the description starts with `[alpha]` | `repo-testing-2026d` | `scripts/release-channels.sh --repo testing [--packages DIR --stable-packages DIR]` |

All of them only **build** into an empty directory and verify every signature with the public key alone; publishing is a separate, manual step (`docs/RELEASING.md`). The suffix comes from `channels.conf` (`repo-2026d` gives `2026d`), so a key rotation to `2027a` changes every member's tag in one place.

## 5. Testing: alpha, opt-in, all bases

* **Never on by default.** It is not in `profile/airootfs/etc/pacman.conf`, in any ISO package list or in any mirrorlist. No installer step, flavor file or update enables it.
* **pacman:** `sudo sunshine-repo testing enable | disable | status [--dry-run]` (implemented; `sunshine-repos testing ...` is the same code, `sunshine-repos` being the existing tool for optional repositories, `repos.toml` entry `testing`). It refuses to run without `[sunshine]` and the pinned key in the keyring, derives the address from `channels.conf` (`SUNSHINE_TESTING_URL`, else `repo-2026d` becomes `repo-testing-2026d`), writes `[sunshine-testing]` after `[sunshine]` with `SigLevel = PackageRequired DatabaseOptional`, and restores `pacman.conf` if the database sync fails. `--dry-run` prints the section and changes nothing. The choice is remembered in `/etc/sunshine/repos.conf` (`optional=testing`) like the other optional repositories; `sunshine-repo check` and the order check accept the extra section.
* **portage:** add `/etc/portage/repos.conf/sunshine-testing.conf` (generated by the Gentoo equivalent of the command; **not implemented**, the overlay and the snippet are in `repos/testing` of sunshineos-repo).
* **nix:** add the flake input or the overlay (**not implemented**, the flake is in `repos/testing`).
* **Alpha labelling.** (1) `scripts/release-family.sh --repo testing` refuses a package whose `pkgdesc` does not start with `[alpha]`, so `pacman -Ss`, the Store and UNI show the marker without any change; (2) `pacman -Si` shows `Repository : sunshine-testing`; (3) enabling prints a warning (translated uk/es/fr). **Not implemented:** a badge driven by the repository name in the Store and UNI, and a `sunshine-health` line "testing repository enabled". Today the flavor `stability` field (`stable`, `beta`, `alpha`) is a property of a sun and has no counterpart on packages; the proposal is `alpha` for every package of `sunshine-testing`, derived from the repository name, never stored per package.

## 6. How `sunshine-update` and the Care framework see the members

* **Arch.** Unchanged: `sunshine-update` refreshes the pacman databases of every section of `pacman.conf`, so an enabled `[sunshine-testing]` is updated with the rest; nothing in the engine names it. `sunshine-repo check` only requires `[sunshine]` and its order (core, extra, multilib, chaotic-aur, blackarch, sunshine, then everything else in its existing order; `repo_order.py` is the one authority).
* **Gentoo (Midra).** Must be done by `sunshine-tools-gentoo`'s `sunshine-update`, **not implemented here**: `emaint sync -r sunshine-gentoo` (the commit signature is checked by portage during the sync and the sync fails on a bad one), then the existing `@world` update; if `sunshine-testing` is configured, sync it too and say so in the plan; report a failed signature as a repository fault, not a network fault.
* **Nix (Eirwen).** Must be done by `sunshine-tools-nixos`, **not implemented here**: channel mode updates the pinned overlay revision in `configuration.nix`, flake mode runs `nix flake update sunshine-nix`; both then `nixos-rebuild switch`, with rollback to the previous generation as the undo.
* **Care.** The framework sees a repository through `/etc/sunshine/repos.conf` (one of the files `discovery/sunshine.py` already reads). Each base's engine writes `optional=` there; the Care plan lists a testing repository as `alpha`, and a failed update that involved testing packages names them first.

## 7. Installer and flavor files

Flavor JSON files already carry `base` (`gentoo`, `nixos`, `templeos`, none for the Arch suns) and `tools_repo`. **No new required field.** The repository set of a sun is derived:

| Sun | `base` | `tools_repo` | Repositories |
|---|---|---|---|
| Sol, Betelgeuse, Capella, Polaris, Canopus, Eliz | (none) | (none) | `sunshine-repo` |
| Ferruginea | (none) | (none) | `sunshine-ferum` (Rust tools, first) + `sunshine-sangvine` + `sunshine-repo`; the order is the flavor field `repo_order` |
| Priorus | (none) | `sunshine-tools-gentoo` | `sunshine-repo` + `sunshine-repo-gentoo` |
| Midra | `gentoo` | `sunshine-tools-gentoo` | `sunshine-repo-gentoo` |
| Sirius, Eirwen | `nixos` (Sirius: Arch with Nix) | `sunshine-tools-nixos` for Eirwen | Eirwen `sunshine-repo-nix`; Sirius `sunshine-repo` (+ `-nix` when its Nix tools are split) |
| Ferruginea | (none) | (none; `parent` none) | `sunshine-repo` + `sunshine-ferum` (first) |
| Sangvinius | (none) | (none; `parent` `ferruginea`) | `sunshine-repo` + `sunshine-ferum` + `sunshine-sangvine` (sangvine first) |
| Temple, Asmodeus | `templeos` | (none) | none (the `<tool>-cursedc` Temple tools and the `cursedc` translators are published in `[sunshine]`; experimental ports go to `sunshine-repo-testing`) |

A flavor may later carry an optional `repos` list to override the derived set; **no code reads it today**, and `pkgs/sunshine-starmap/tests/test_repo_family.py` keeps every flavor's `base` inside the table above so a new base cannot appear without a repository decision. The testing repository is never part of a flavor.

## 7b. Moving between Suns (repository side)

`sunshine-migration` decides the repository set and order of the target Sun from the same data (`parent`, `repos`, `repo_order`): the plan lists the family repositories that will be switched on and off, the new order, and **every installed package that comes from a repository that would no longer be enabled** (`pacman -Sl <repo>` marks them `[installed]`). Such packages are never dropped silently: the dry-run diff names them, the run is refused until the user acknowledges them (`--keep-repo-packages`: they stay installed and are updated by nobody until the repository is switched on again) or removes them first. Repositories the user switched on by hand (`/etc/sunshine/repos.conf`, `optional=`) are kept. This step arrives with the migration/compose work of the same series (the inheritance model is shared with the compose screen); `sunshine-repos sun apply` is the part that exists now.

## 8. Not done, and why

* `tak0dan/sunshine-ferum` and `tak0dan/sunshine-sangvine` exist (public, README + GPL-3.0 licence, unsigned first commit) but hold no release: the signed `repo-ferum-2026d` / `repo-sangvine-2026d` are built by `scripts/release-family.sh --repo ferum|sangvine` and published by the owner. The Gentoo, Nix and testing repositories still do not exist.
* No Gentoo or Nix `sunshine-update` change; the engines are separate projects.
* No binary cache, no binhost.
* Store/UNI/health badges for testing packages.
* The Gentoo overlay was validated in a stage3 container and the nix files by parsing; neither was run on an installed Midra or Eirwen (results in `docs/RELEASING.md`).
