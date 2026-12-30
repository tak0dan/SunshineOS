# ALTAIR: the Sun that holds your hand (design draft)

Status: **design only**, 2026-12-30. Id `altair`. No code, no flavor JSON, no flag. Owner decisions of 2026-12-30 are folded in: name Altair; **A/B root** (ABRoot style); apps **store-first** through `sunshine-store`; the "Windows experience" (you almost cannot break the system); root may be unlocked but is locked again at reboot, and a failed boot rolls back to the previous A/B state with root locked; colours cyan-gray, dark orange, blue. **Sequence: implement Altair when Sirius is beta, then take Altair and Sirius to stable together.**

Child Sun of Eliz and Sirius. Rules: smallest maintainable base (Sol plus a delta, `parent` chain of PR #62), reuse before writing, research first, colours only from design math.

## 0. What other systems do (and what we take)

| System | Idea | Take | Leave |
|---|---|---|---|
| VanillaOS | ABRoot: two root slots, update written to the inactive one, swap at reboot, rollback; `apx` hides distrobox | the **transaction model** and the one-command container | custom init, fixed partition scheme |
| Fedora Silverblue/Bazzite | image root, Flatpak apps, toolbox for dev | Flatpak first, layering is the exception | ostree |
| openSUSE MicroOS | read-only btrfs root, snapshot per update, health-checker rollback | boot health check | |
| SteamOS 3 | A/B images, read-only root, devmode unlock | unlock switch | image building |
| ChromeOS | verified root, user data apart, powerwash, autoupdate | locked at every boot, reset button | |
| NixOS + home-manager | whole system from a file | declare then apply, generations | NixOS itself (that is Eirwen) |
| Windows | guided first run, one Settings app, store, restore points, plain errors | UX bar (section 5) | telemetry, forced reboots |

## 1. "Manage the base with Nix" on Arch: what it honestly means

pacman owns the **core** (kernel, firmware, systemd, drivers, desktop session, Sunshine tools): Arch builds them as one set and the repos, hardening and migration tools assume it. Nix cannot replace that without becoming Eirwen. So: **pacman = the floor, Nix = the declared layer above it, Flatpak/containers = apps.**

* The truth is one file, `/etc/sunshine/declarative.toml`, read by Sirius' `sunshine-declare` (pacman packages installed if missing, Nix profile `/nix/var/nix/profiles/sunshine`, services, generations, rollback). Altair adds a **drift report** (pacman packages outside the declared base set) and a `strict` option. It never removes silently.
* Limits: Nix GUI apps are fragile off NixOS (so GUI apps go to Flatpak); no flakes (Sirius' decision, kept); `/nix` is large (own subvolume).

## 2. The A/B root on Arch, concretely

**Choice: btrfs subvolumes, not two partitions.** Two slots share one pool of space, need no repartitioning, work with the existing installer layout, and the Sun already refuses ext4/BIOS for the boot guard (same limit: **UEFI + btrfs only**; other layouts install as Eliz/Sirius would, with no A/B and a clear notice). Two partitions waste disk and fix the sizes forever.

**Reuse: `sunshine-bootguard`.** It already has two slots (`@` and `@sunshine-rollback`), a boot-attempt state machine in a GRUB environment block on the EFI partition (`armed, try1..try3, rollback, rolledback`), `confirm` from a service when the desktop is reached, `deadline` for tries that hang, and a kept `@sunshine-failed`. Today the second slot is a copy of the last good system and the update happens in place. Altair's change is one inversion: **the update happens in the inactive slot, and the swap is the thing the guard watches.**

Slots: `@a`, `@b` (names to settle at implementation; the first install renames `@` to `@a`). Shared subvolumes: `@home`, `@var-log`, `@var-cache`, `@nix`, `@flatpak`, `@containers`, `@swap` (as in the Eliz layout).

The update transaction (`sunshine-atomic update`), all while the system keeps running:

1. `btrfs subvolume snapshot` of the active slot to the inactive one (old inactive content kept as the failed/previous copy until confirmed).
2. `arch-chroot` into it: `pacman -Syu` (with the snapshot pre-step of snap-pac not needed: the slot **is** the snapshot), then `sunshine-declare apply` against the slot's own file and the shared `@nix`.
3. Mark the slot **pending**: GRUB boots it **once** (`grub-reboot`-style `next_entry`, in the existing bootstate block), default stays on the current slot.
4. Reboot (user prompt, or the user's chosen night time). GRUB counts tries: the existing `try1..try3`.
5. `confirm` after `graphical.target` and empty `systemctl --failed` (the existing health gate plus the failed-units check) promotes the slot to default. No confirm within the tries (including a hang: `deadline`): GRUB boots the old slot, which was never touched; the failed one is kept for a report. **Root is locked in both outcomes** because lock is the boot default (section 3).

Alternative considered: systemd-boot with boot counting (`bootctl`, `+3` entries, `systemd-bless-boot`) is the same idea built in. Not chosen: Sol installs GRUB, grub-btrfs and the bootguard are in place and tested; switching the bootloader is a new risk. Revisit if GRUB's environment-block limits bite.

**How the layers interact with the slots**

| Layer | Where its state lives | Behaviour on swap or rollback |
|---|---|---|
| pacman | its database must be **inside the slot** (set `DBPath` under `/usr/lib/sysimage/pacman`; a test proves `pacman -Q` matches the slot) | rolls back with the slot, consistent with the files |
| `/etc` | per slot, copied at snapshot time; edits made in the running slot after step 1 are **re-synced at the swap** (three-way merge like ostree is the open design point) | `.pacnew` rules unchanged |
| Nix | `@nix` shared; the slot records its profile **generation number** when `sunshine-declare apply` runs | on confirm or rollback `sunshine-declare` switches the profile to the slot's generation, so Nix and root never disagree |
| Flatpak, containers | `@flatpak`, `@containers`, shared, updated on their own | **not** rolled back with root (apps and their data stay); runtimes are independent of the core |
| `/home` | `@home` | never touched; user-data restore stays with snapper |
| Restore points | snapper stays for `@home` and for manual points; snap-pac is **not** used on Altair for the core (the slot replaces it); grub-btrfs keeps listing slots as boot entries | the "Go back" entry is the previous slot |

## 3. Locked root, unlock, reboot

* Root (`/usr`, the slot) is mounted **read-only at every boot**; `sunshine-readonly` today is a bind remount, which stays only as the lock mechanism and gets a boot service that always restores the lock.
* **Unlock = a temporary writable overlay**: `sunshine-readonly unlock` mounts overlayfs on `/usr` with the upper layer in tmpfs (`/run`), so the user (or a Nix/AUR build tool) can write; **the upper layer is discarded at reboot** and the slot underneath never changes. Chosen over remounting rw because "locked again on reboot" holds by construction, not by trusting a service. Limit: the overlay is bounded by RAM; the tool says so.
* To keep a change: `sunshine-atomic install PKG` / editing `declarative.toml` runs the transaction of section 2 (the supported path). "Keep this unlock" is not offered.
* Honest wording: "protected, rolled back if it does not boot", not "cryptographically verified" (no dm-verity in stage 1).

## 4. Containers and the store

Rule for any app, shown to the user as one sentence: **Flatpak, else Nix, else the box, and only last the system layer.**

1. **Flatpak** (GUI apps), 2. **Nix profile** (small CLI tools, declared), 3. **Distrobox over Podman** through `sunshine-box` (AUR, foreign formats, dev toolchains; apps exported to the menu), 4. **system layer** (drivers, system services): a pacman change goes through the A/B transaction with a reboot.

**Sunshine Store integration** (`tak0dan/sunshine-store`, backend UNI; package `sunshine-store-git`; sources pacman, AUR, Flatpak, Nix already exist). Altair adds only a **policy file** read by Store/UNI: `mode = "immutable"` sets the source order above, hides raw pacman/AUR install for end-user apps, and routes any system-layer choice to `sunshine-atomic` with the plain message "applied at next restart". The Store stays the one place to install, update and remove apps; the Calamares Apps page (catalogue resolver) gains the Flatpak source. The Store project owns its code; Altair ships only the policy (the "external projects" rule).

## 5. Hand-holding UX

Reuse: Sunshine Toolbox, guided health and repair, `sunshine-care` (CARE-UX.md), `sunshine-doctor`, `sunshine-health`, Starmap, `sunshine-update`, snapshots in GRUB.

* **First run wizard** after the first login: language, update time, apps (Store), backup place. Re-openable.
* **One settings place**: the Toolbox, writing into `declarative.toml`; advanced users edit the file.
* **Updates automatic**, a prompt (or the chosen night) for the reboot; failure is invisible except a calm notice with a "send report" button.
* **Plain-language errors** from every Altair tool: what happened, whether the system is safe, what to press. No traceback to the user (stable criterion 4).
* **Compose/migration**: `sunshine-migration` plan, confirm, then convert Sol/Eliz/Sirius to Altair (creates the slot layout from the current `@`); the declared file is generated from what is installed.
* **Reset**: factory reset from Betelgeuse; "Go back" in the GRUB menu and the desktop.

## 6. Two parents: the smallest extension of the derive framework

Today (`pkgs/sunshine-starmap/bin/sunshine-flavor`) `parent` is a string; `chain()` walks one line; `inherit()` merges the chain parent-first; `effective_stability()` caps at the parent; `model.py`/`repo_order.py` of `sunshine-migration` also follow `parent`.

Proposal: **`parent` may be a string or a list**: `"parent": ["eliz", "sirius"]`. No new key.

* `chain()` returns a depth-first, left-to-right linearisation, **each Sun once, a shared ancestor after all its descendants**: `[altair, eliz, sirius, sol]`. A single string parent gives today's result (tests unchanged). About 10 lines.
* `inherit()` is unchanged (it reverses the chain): merge order Sol, Sirius, Eliz, Altair; lists dedupe by first occurrence; `desktop_selection`/`package_backend` come from the first Sun in the chain that names one (Eliz, Plasma). Identity packages are never inherited (the `OWN` rule), so no clash of `sunshine-art-eliz` and `-sirius`.
* **Conflicts**: the same package from both parents merges once. A real conflict (conflicting packages, one file owned by both) is caught by a test that builds the effective set and runs the migration conflict check; the child resolves it with `remove` / `overrides`. Not resolved by magic.
* `effective_stability()`: `cap = min(effective(p) for p in parents)`; the child still needs its own `delta` evidence for stable; parents' matrices are reused. So **Altair cannot be beta until Sirius is beta, nor stable until Sirius and Eliz are stable**, which matches the owner's sequence with no special case.
* First task: confirm whether `model.py` and `repo_order.py` import `chain()` or carry a copy; unify to one.
* Tests: a fixture Sun with two parents and a shared grandparent: order, dedupe, cap = min, a cycle ends the chain, string parent unchanged.

## 7. Delta: exactly what Altair adds over Eliz + Sirius

Inherited, not retested: all of Sol (matrix), Eliz (recovery tools, Flatpak, Toolbox), Sirius (Nix layer, `sunshine-declare`).

1. `sunshine-art-altair`, `sunshine-edition-altair`. Colours **cyan-gray, dark orange, blue**: exact values come from `tools/design-tokens.py` (and `~/Projects/design-math`) as a new Sun row; not set by hand here. The flavor `color` is the primary (cyan-gray).
2. **A/B layout and `sunshine-atomic`**: the slot transaction, bootguard inversion, `/etc` and Nix-generation sync, `DBPath` move, per-slot state.
3. **Lock at every boot, temporary overlay unlock** (`sunshine-readonly` extension).
4. **Drift report / `strict`** in `sunshine-declare` (patch, not a fork).
5. btrfs layout hook (shared subvolumes list above; UEFI+btrfs only, otherwise installs without A/B with a notice).
6. **Store policy** (immutable mode), Flatpak resolver in the catalogue, `sunshine-box`.
7. First-run wizard; Toolbox writes the declared file; auto-update defaults.

**Delta-only test list** (one UEFI btrfs install with the Sun's defaults unless said): slot layout present, `pacman -Q` consistent in both slots; `/usr` read-only after boot; unlock writes work, **after reboot the write is gone and root is locked**; update transaction succeeds, swap, confirm; update with a failing post-install step leaves the old slot booting; kernel that panics/hangs in slot B (VM) rolls back by `try3`/`deadline`, root locked; Nix generation follows the slot; Flatpak app and `/home` data survive a rollback; drift report; store installs one Flatpak, one Nix tool, one box app, and routes one system-layer package to the transaction; wizard writes the file; migration Sol/Eliz/Sirius to Altair and back in a container; two-parent resolver tests; strings uk/es/fr.

## 8. Path to Sirius beta (then stable)

Facts on file (2026-12-30): `sirius.json` is `stability: alpha`, `evidence.json` holds only Sol (matrix). `docs/STABLE-CRITERIA.md` (Dec 24) lists Sirius as `suntest-03` UEFI **ERROR** twice ("bootstrap not received"). The tester since reported (matrix `s2-08c`, 1.19 ISO): **Sirius UEFI btrfs online install PASSED, update path PASSED**, verifier requires empty `systemctl --failed`; "bootstrap not received" was a host-load artefact (key drops under load; `QVM_KEY_DELAY=0.6` fixes it, PR #53 fixed a second-login time limit). `s2-22` Sirius BIOS ext4 is queued last. Not yet in the verifier: doctor/health clean, `sunshine-declare` apply/rollback.

Beta is treated like Eliz and Betelgeuse today (install passes UEFI, boots, failed units empty, doctor/health clean), plus the Sun's delta. Smallest first:

1. **File the evidence that exists**: s2-08c and its update-path line into `pkgs/sunshine-starmap/evidence.json` (a `sirius` entry with `delta`) and `STABLE-CRITERIA.md` evidence table. No code. (S)
2. **Doctor and health clean** on that installed Sirius: add `sunshine-doctor` and `sunshine-health` (exit 0 = clean) to the verifier's installed-boot probe, as the tester offered. (S)
3. **Declare in the VM**: `sunshine-declare plan`, `apply`, `status`, `rollback`, with the first-boot nix-channel step and network (the existing `test/smoke.sh` section already drives it; reuse its commands, exit 0 and `status` showing no drift). Expected fix area: the first apply is slow (channel download); it must not hang or fail the boot when offline. (S to M)
4. **Tool-output scan** of `sunshine-declare --help/status/plan` and the Nix tools (no traceback, no raw error). (S)
5. Fix what 2 to 4 find. Candidates: slow or silent first apply, an untranslated string in declare output.
6. Then flip `alpha` to `beta` in one commit that links the lines (no flip before). Sirius **beta** = items 1 to 4 green.

To **stable** (criteria 1 to 9, delta-only for a child): BIOS ext4 online install (`s2-22`, `ready-06`); firewall and AppArmor state at first boot; identity (wallpapers, logo, GRUB/SDDM theme, os-release); Nix/declare moon and options (`allow-unfree`, `experimental-features`) apply; migration Sol <-> Sirius in a container (fixtures already exist in `pkgs/sunshine-base/migration/tests/fixtures/flavors/sirius`); uk/es/fr strings for Starmap text, options and tools; and **Sol itself stable** (Sol needs a BIOS install on file; Sirius derives its cap from Sol).

## 9. Risks and open questions

Risks: `/etc` merge at the swap; Nix generation drift if the sync step fails (the tool must refuse to confirm then); overlay bounded by RAM; disk use (two slots, Nix, Flatpak, containers: installer warning, cleanup tool); GRUB environment block cannot be written from btrfs (already handled by bootguard's EFI-partition block); hidden bugs behind silent rollbacks (every rollback writes a report); the wizard and Store must not manage external visual projects.

Open for the owner (smaller now): (1) default update time and whether the reboot may ever be automatic; (2) `/etc` policy: per slot with merge (proposed) or shared `@etc`; (3) whether non-UEFI/non-btrfs machines get Altair without A/B (proposed) or are refused; (4) `parent` as list (proposed) vs a separate key.

## 10. Staged plan (bottom-up; start only when Sirius is beta)

| # | Stage | What | Size |
|---|---|---|---|
| 0 | Prerequisite | Sirius beta (section 8), Eliz stable path, Sol stable evidence | n/a |
| 1 | Needed | `DBPath` move + per-slot state test; btrfs layout hook with `@a/@b` and shared subvolumes | M |
| 2 | Needed | `sunshine-atomic` transaction (snapshot, chroot update, declare, pending, confirm) on top of bootguard; `deadline` reuse | L |
| 3 | Needed | `/etc` sync and Nix generation-per-slot; drift report in `sunshine-declare` | M |
| 4 | Needed | lock at boot, tmpfs overlay unlock in `sunshine-readonly` | S-M |
| 5 | Dependent | Store policy file, catalogue Flatpak source, `sunshine-box` | M |
| 6 | Dependent | wizard, Toolbox writes the declared file, plain-error pass | L |
| 7 | Framework | two-parent `chain()` + stability min + tests; one shared `chain()` | S-M |
| 8 | The Sun | `altair.json` (delta only), edition and art packages (design-tokens), strings, evidence plan | M |
| 9 | Evidence | the delta-only test list of section 7 in VMs; flag stays `alpha` until the lines are on file | L |

Stages 1 to 5 also improve Eliz, Sirius and Betelgeuse, so they are not wasted if Altair is dropped.
