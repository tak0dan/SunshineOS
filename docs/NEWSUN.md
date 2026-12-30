# NEWSUN: a Sun that holds your hand (design draft)

Status: **design only**, 2026-12-30. Placeholder id `newsun`. No code, no flavor JSON, no flag. Priority order puts the other Arch Suns' stability first (docs/STABLE-CRITERIA.md); this document only fixes what to build later, and what to ask the owner now.

Owner request: another child Sun of Eliz and Sirius. It manages the base with Nix, is very easy to use, immutable, largely containerised. "The Windows experience": the hand is held everywhere and the core of the system barely changes.

Rules applied: smallest maintainable base (everything is Sol plus a delta, `parent` chain of PR #62); reuse before writing; research before inventing; design-math colours only.

## 0. What other systems do (and what we take)

| System | Idea | Take | Leave |
|---|---|---|---|
| Fedora Silverblue/Kinoite, Bazzite/uBlue | image-based root (ostree), apps in Flatpak, dev in toolbox/distrobox, layering rare | Flatpak first, distrobox for CLI/dev, "layering is the exception" | ostree (Arch has no equivalent we can adopt) |
| VanillaOS | ABRoot: two root partitions, atomic swap; `apx` wraps distrobox for foreign package managers | A/B idea as a later option; apx idea = one command that hides the container | a full custom init and partition scheme |
| openSUSE MicroOS/Aeon | read-only btrfs root, transactional-update = one snapshot per update, health-checker rolls back a bad boot | **closest fit**: btrfs snapshot per update, automatic rollback after a failed boot | |
| SteamOS 3 | read-only root, A/B images, Flatpak, devmode switch to unlock | the explicit "unlock" switch (we have `sunshine-readonly off`) | A/B images |
| ChromeOS | verified root, autoupdate, user data separate, powerwash | one reset button (Betelgeuse already has factory reset); updates invisible | |
| NixOS + home-manager | whole system derived from a file | the **declare-then-apply** model, generations | NixOS itself (that is Eirwen: pure Nix base) |
| Windows | guided first run, one Settings app, automatic updates with restore points, plain-language errors, apps from a store | the UX bar (section 4) | telemetry, forced reboots |

## 1. "Manage the base with Nix" on an Arch base: what it can honestly mean

Nix cannot replace pacman for the kernel, bootloader, glibc, systemd, drivers: those are built as one Arch set and the Sunshine repos, hardening and migration tools assume pacman owns them. Pretending otherwise would be Eirwen (NixOS base) with a worse story. So:

* **Nix is the source of truth** for what the system *should contain*: one declaration file (`/etc/sunshine/declarative.toml`, already written by Sirius' `sunshine-declare`). Both package sets are named in it.
* **pacman owns the immutable core** (the "base set": kernel, firmware, systemd, init, drivers, desktop session, Sunshine tools). It is installed from the Sun's JSON and only updated by the Sunshine update tool, as one transaction, behind a snapshot.
* **Nix owns everything above the core that is not an app container**: CLI tools, user-chosen packages, services and config fragments the user adds. The profile `/nix/var/nix/profiles/sunshine` is the existing mechanism; generations give rollback.
* **Honest limits**: (a) Sirius' declare never *removes* pacman packages ("installed if missing, never removed"); an immutable Sun must also notice drift (a package someone installed with pacman by hand), so it needs a report-by-diff mode against the base set. (b) Nix packages are not integrated with Arch libraries; GUI apps from Nix (GL, themes) are fragile on non-NixOS, which is why GUI apps go to Flatpak (section 3), not Nix. (c) No flakes (Sirius' existing decision; keep). (d) `/nix` is large; it needs its own btrfs subvolume excluded from root snapshots (otherwise every rollback also rolls back the user's Nix store).

In one line: **pacman = the floor, Nix = the declared layer on it, Flatpak/containers = apps.** Not "Nix replaces pacman".

## 2. Immutability model

What exists today and is reused:

* `sunshine-readonly on|off` remounts `/usr` read-only (bind mount); pacman hooks open and close it. **Honest note:** this is write protection against accidents, not verified immutability: root can still remount it, `/etc` stays writable, there is no integrity check.
* Eliz: btrfs + snapper + snap-pac (a restore point around every pacman transaction), grub-btrfs (boot a snapshot from the menu), the boot guard and restore-point tools (`sunshine-snapshot`, `sunshine-snapper-tools`, `sunshine-update`).
* Betelgeuse: read-only `/usr`, snapshot rollback, factory reset.

Proposed model (MicroOS-shaped, no new engine):

1. `/usr` read-only **on by default** (Betelgeuse's mechanism; the delta is "default on").
2. **One update = one transaction**, in order: snapper pre-snapshot, pacman core update, `sunshine-declare apply` (Nix layer), Flatpak update, post-snapshot. Any step failing: automatic rollback to the pre-snapshot and a plain-language message.
3. **Boot health check** (MicroOS health-checker idea): after an update, a boot that does not reach `graphical.target` with `systemctl --failed` empty within a window is rolled back by the boot guard, then reported at the next login.
4. Writable areas, deliberately small: `/home`, `/var`, `/etc` (config, snapshotted), `/nix` (own subvolume), `/var/lib/flatpak` and `/var/lib/containers` (own subvolumes, not rolled back with root), `/tmp`, `/run`.
5. Drift: `sunshine-declare status` reports packages present but not declared; the settings app shows it instead of silently accepting it.
6. Later, optional: ABRoot-style A/B swap. Not in the first stages: btrfs snapshots already give atomic rollback, A/B doubles disk use.

## 3. Containerisation model (what runs where)

Decision order for any app, shown to the user as one rule:

1. **Flatpak** (default for desktop GUI apps): sandboxed, updated independently of the core, no effect on the immutable root. Eliz already ships `flatpak`; the catalogue gains a "source: flatpak" resolver the way it already resolves Arch/NixOS/Gentoo names.
2. **Nix profile** (small CLI tools the user asks for by name): declared, rolled back with generations.
3. **Distrobox over Podman** (anything else: AUR, `.deb`/`.rpm` worlds, developer toolchains): one default container created on demand, apps exported to the menu. A `sunshine-box` wrapper (apx idea) so the user never types distrobox. Betelgeuse and Capella already list `distrobox`/`podman`.
4. **Layered pacman** (last resort, behind an "unlock" confirmation and a snapshot): drivers and system services only.

Services (homelab-style) as Podman quadlets: later, not stage 1.

## 4. Hand-holding UX

Reuse first: Eliz's Sunshine Toolbox, guided health and repair, `sunshine-care` (CARE-UX.md), `sunshine-doctor`, `sunshine-health`, the Starmap, `sunshine-update`, the Calamares Apps page.

* **Guided first run**: a short wizard after the first login (language, update policy, "install your apps" from the catalogue, backup location). Done once, re-openable.
* **One settings place**: the Toolbox becomes the front door; every setting writes into `declarative.toml` (the file stays the truth, the GUI is an editor, like the Eirwen GUI over `configuration.nix`). Advanced users keep the file.
* **Auto-update with safe rollback**: on by default, outside active hours, no reboot without a prompt unless the user opts in; a failed update rolls back by itself (section 2).
* **Plain-language errors**: every tool error says what happened, whether the system is safe, and the one button to fix it; raw tracebacks never reach the user (stable criterion 4 already checks this).
* **Compose/migration integration**: `sunshine-migration` already composes a Sun from features. A user on Sol/Eliz/Sirius converts with the usual plan (plan, confirm, snapshot first); the declared file is generated from what is installed, so the first `declare status` is clean.
* Recovery in reach: a "Go back" entry in the desktop and the GRUB menu (snapshots), a "Reset the system" button (factory reset from Betelgeuse).

How much of this is Windows-like is the owner's call (open question 3).

## 5. Two parents: the smallest extension of the derive framework

Today (`pkgs/sunshine-starmap/bin/sunshine-flavor`): `parent` is a string; `chain()` walks one line; `inherit()` merges the lists of the chain, parent first; `effective_stability()` caps at the parent. `pkgs/sunshine-base/migration/model.py` and `repo_order.py` also walk `parent`.

Proposal: **`parent` may be a string or a list** (no new key): `"parent": ["eliz", "sirius"]`.

* `chain(known, ident)` returns the linearisation: `[ident]`, then a depth-first, left-to-right walk of the parents, **each Sun once, a shared ancestor placed after all its descendants**. For `newsun`: `[newsun, eliz, sirius, sol]`. With a single string parent it equals today's result (existing tests unchanged). About 10 lines.
* `inherit()` is unchanged: it already iterates `reversed(chain)`, so the merge order is Sol, Sirius, Eliz, newsun. Lists keep first-occurrence order and dedupe; scalar keys (`desktop_selection`, `package_backend`) come from the first Sun in `chain` that names one (Eliz, Plasma), so Eliz is listed last-merged and its defaults win over Sirius.
* **Conflicts**: the same package from both parents is merged once (dedupe exists). A real conflict (one parent's package conflicts with the other's, or both own the same file) is not resolved by magic: a test builds the effective set and runs the migration conflict check on it; the child resolves with the existing `remove` / `overrides`. Suspects to check first: Nix vs Eliz's btrfs layout; unit-file overlaps (expected none).
* `effective_stability()`: `cap = min(effective(p) for p in parents)` over the level order; the child still needs its own `delta` evidence for `stable`, and its parents' matrices are reused. Sirius is alpha today, so newsun is capped at alpha until Sirius is stable. Wanted behaviour, no special case.
* `model.py` and `repo_order.py` consume the chain: first task of the plan is to confirm whether they import `chain()` or carry a copy, and unify to one.
* Tests: one fixture Sun with two parents and a shared grandparent: order, dedupe, cap = min, a cycle ends the chain, a string parent unchanged.
* Identity: art and edition packages are never inherited (existing `OWN` rule), so no collision of `sunshine-art-eliz` and `-sirius`.

## 6. Delta: exactly what newsun adds over Eliz + Sirius

Inherited and **not tested again**: all of Sol (matrix), Eliz (recovery tools, Flatpak, restore points, Toolbox), Sirius (Nix layer, `sunshine-declare`).

Delta (this is the delta-only test set):

1. `sunshine-art-newsun`, `sunshine-edition-newsun` (identity; colours from `tools/design-tokens.py`).
2. **Read-only core by default**, update as one transaction with automatic rollback, boot health check (section 2): a `sunshine-atomic` wrapper over the existing snapshot, update and declare tools. No new daemon.
3. **Drift detection / base-set pinning** in `sunshine-declare` (report pacman packages outside the base set; `strict = true` option). A small patch to Sirius' tool, not a fork.
4. **btrfs layout** (subvolumes for `/nix`, `/var/lib/flatpak`, `/var/lib/containers`) in the installer hook.
5. **App sources**: Flatpak resolver in the catalogue, `sunshine-box` (default distrobox container), the "where does this app run" rule.
6. **First-run wizard** and the Toolbox "settings write the declared file" layer.
7. Defaults: auto-update on, Flatpak remote preset, `distrobox`, `podman`, `flatpak`.

Delta-only tests: install on btrfs UEFI; `/usr` read-only after boot; an update with a deliberately failing step rolls back; failed-boot rollback (VM, a unit that fails after the update); `sunshine-declare` apply and rollback; drift report; one Flatpak and one box app run; the wizard writes the file; migration Sol <-> newsun in a container; the two-parent resolver tests; strings in uk/es/fr.

## 7. Risks and open questions

Risks:

* Sirius is alpha with no install evidence (suntest-03 errors, bug 006); newsun cannot exceed it. Eliz is beta. Work order: stabilise Sol, Eliz, Sirius first.
* Nix beside pacman: store size, GUI integration; mitigated by keeping GUI apps in Flatpak.
* `sunshine-readonly` is a bind mount, not enforced immutability: say "protected", not "verified immutable", until the update transaction and drift check exist (same honesty rule as Polaris "privacy-hardened").
* Automatic rollback can hide a real bug; every rollback writes a report the user can send.
* Disk use: snapshots, Nix store, containers, Flatpak runtimes; needs a size warning in the installer and a cleanup tool.
* Windows-like hand-holding vs the rule that Sunshine tools never manage external projects (end-4 and other visuals): the wizard must not touch them.

**Name candidates** (none used in the tree; star names like the other Suns): **Procyon** (a companion in Sirius' sky), **Regulus** ("little king": steady reference star), **Altair** (bright, fast), **Spica** (calm, harvest, sunshine), **Aldebaran** ("the follower": follows two parents).

Open questions for the owner:

1. **Name**, and with it colours (derived by design math from the star or a blend of Eliz pink-gold and Sirius blue; not chosen by eye).
2. **How strict is "immutable"**: protected `/usr` plus snapshots only (stages 1 to 4), or a real A/B root later (ABRoot style)? May a user unlock at all?
3. **How Windows-like**: only first-run wizard + one settings app, or also scheduled auto-reboot, store-first apps, hidden terminal?
4. Smaller: Flatpak default over Nix for GUI apps (recommended)? `parent` accepting a list (recommended) or a separate key?

## 8. Staged implementation plan (bottom-up: needed pieces, dependents, then framework)

Do after Sol, Eliz and Sirius are stable. Sizes: S under half a day, M about a day, L several days.

| # | Stage | What | Size |
|---|---|---|---|
| 0 | Prerequisite (other work) | Sol/Eliz/Sirius stable with evidence | n/a |
| 1 | Needed piece | `sunshine-declare` drift report + `strict` option, with tests | M |
| 2 | Needed piece | btrfs subvolume layout for `/nix`, flatpak, containers (installer hook, shared with Eliz) | M |
| 3 | Needed piece | `sunshine-atomic`: snapshot, core update, declare apply, Flatpak, snapshot, auto rollback; boot health check unit | L |
| 4 | Needed piece | Catalogue Flatpak resolver; `sunshine-box` default distrobox | M |
| 5 | Dependent | First-run wizard; Toolbox settings write the declared file; plain-language error pass over the delta tools | L |
| 6 | Framework | Two-parent `chain()` + stability min + tests; unify `model.py`/`repo_order.py` on one `chain()` | S-M |
| 7 | The Sun | `newsun.json` (delta only), `sunshine-edition-newsun`, `sunshine-art-newsun` (design-tokens), strings uk/es/fr, evidence plan | M |
| 8 | Evidence | delta-only tests of section 6 in VMs; the flag stays `alpha` until evidence is on file | L |

Stages 1 to 4 are useful on their own for Eliz, Sirius and Betelgeuse, so they are not wasted if newsun is dropped.
