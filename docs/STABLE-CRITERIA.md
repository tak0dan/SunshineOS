# When a Sun is "ready" and when it is "stable"

A Sun's `stability` (and `available`) flag in `pkgs/sunshine-starmap/flavors/<sun>.json` is changed **only when the evidence is on file**.
The commit that flips it links the evidence (matrix result lines, log folder, screenshots). Nobody flips a flag to make a list look finished.
`install-methods.json` has `default_stability: stable`: the Starmap shows only stable Suns until the user raises the filter, so the flag is what a new user sees.

Levels: `stable` > `beta` > `alpha` > `preview`. `available: false` hides a Sun from selection (the map greys it).

## Derived stability: every Arch Sun is Sol plus a delta

Every Arch Sun names `parent: "sol"` (Sangvinius: `ferruginea`, whose parent is Sol). A Sun file declares only its delta; `sunshine-flavor` computes the effective Sun (`inherit()`: lists of the whole chain, parent first, each name once, minus the child's own `remove`; the parent's `desktop_selection` and `package_backend` when the child names none; identity packages `sunshine-art-*` and `sunshine-edition-*` are never inherited). Tests refuse a child that repeats what an ancestor already brings. The same idea as Ubuntu flavours (one archive, a seed list of added packages), Fedora spins (kickstart `%include` of a base, then only additions and removals) and Manjaro editions (a shared base profile plus an edition overlay).

Stability follows the same shape (`effective_stability()` in `sunshine-flavor`, evidence in `pkgs/sunshine-starmap/evidence.json`, tests in `tests/test_derive.py`):

* a Sun never claims more than its parent's **effective** level;
* `stable` needs evidence on file: the root (Sol) the full install **matrix** result lines; a child **delta-only** tests, and it re-uses the parent's matrix evidence instead of repeating it. Delta tests never replace the parent's matrix: if Sol loses its stable evidence, every child drops with it;
* no flag is flipped here: the commit that flips a flag also adds the evidence entry. `priorus` is flagged stable on main without any entry; the test lists it as the one known exception (remove it from `UNEVIDENCED` when evidence lands or the flag returns to beta).

What a delta-only set has to cover, per Sun (the rest is Sol's matrix and is **not** rerun per Sun):

| Sun | Delta | Delta-only tests (one UEFI install with the Sun's defaults unless said) |
|---|---|---|
| Betelgeuse | immutability, steam console, 7 moons | install + `sunshine-readonly on/off`; one moon (gaming) install; migration Sol<->Betelgeuse in a container |
| Capella | developer packages (55) | install; package set present, `sunshine-health` clean; migration |
| Canopus | builders (49 packages) | install; package set present; migration |
| Eliz | recovery tools (btrfs, snapper) | install on btrfs; one restore point + rollback; migration |
| Polaris | XFCE primary, Tor bridging, pentesting moons | install BIOS and UEFI (the failed case is a delta bug until proven otherwise); Tor `--timeout` switch; BlackArch moon install |
| Sirius | Nix layer, declarative mode | online install; `sunshine-declare` apply and rollback |
| Priorus | Portage layer | online install; portage map ownership check in the VM |
| Ferruginea | Rust tools, `sunshine-ferum` first | install; `sunshine-repo order check`; `sunshine-rust-switch status/off/on`; a ported tool vs its original (the differential tests) |
| Sangvinius | Blood tools overriding Rust ones | Ferruginea's delta tests plus: migration Ferruginea<->Sangvinius (one feature, one package), Blood tool vs original |

Sol itself keeps the full matrix: UEFI and BIOS, offline and online, encryption on and off.

## Stable (the Arch Suns: Sol, Sirius, Betelgeuse, Capella, Polaris, Canopus, Eliz, Priorus)

All of these, on the ISO that is being released, each with a result line in the matrix results (`results-*.jsonl`) or a log in `docs/team/reports/`:

1. **Installs**: the text installer matrix passes on UEFI **and** BIOS (`test/install-matrix-ready.jsonl`, run by `test/runmatrix-ready.sh`).
   Suns whose methods in `install-methods.json` include `offline` are installed offline (no network in the VM); online-only Suns (Sirius, Priorus) online.
2. **Boots to the desktop** with `systemctl --failed` empty and the session (SDDM, then Plasma or Hyprland) running; screenshot looked at.
3. **Doctor and health clean**: `sunshine-doctor` and `sunshine-health` report no failure; each remaining note is written down in the sun's report.
4. **Tool-output scan clean**: the sun's tools (`--help`, list, status) print no traceback, "command not found", raw JSON error or untranslated placeholder.
5. **Firewall and AppArmor active at first boot** (`ufw`/`firewalld` state and `aa-status`).
6. **Identity right**: wallpapers (5), logo, fastfetch logo, GRUB/SDDM theme and `/etc/os-release` match the Sun; colours come from the design-math formulas.
7. **Moons and features work**: every Moon offered for the Sun installs with it (`test_every_available_sun_moon_and_option_combination_applies` for the package side; one real Moon in the VM), and the features the JSON lists exist.
8. **Migration**: converting an existing Arch system to the Sun (`sunshine-converge`) works, and moving from the Sun back to Sol/another Sun works, in a container or VM.
9. **Strings**: user-visible text of the Sun (Starmap description, tools, catalogue entries) exists in uk, es and fr, not only English.

Betelgeuse, Polaris and Priorus download part of their payload (Steam/Proton, the tools, Portage): that is documented in their `needs_network` note and is not a failure when offline, but the offline install must still finish and the first online update must fetch the rest.

## Ready (the non-Arch Suns: Temple, Eirwen, Midra)

They are online by design and go through the graphical Calamares installer only (the text installer refuses them before any disk change).
"Ready" means `available: true` with the stability the evidence supports (beta at first; stable needs the whole stable list above, applied to what exists for that Sun):

1. **Calamares path runs**: preflight, partition, the Sun's hook, bootloader, `umount` complete in a QEMU VM from the ISO on UEFI and BIOS (Temple: BIOS-only guest, hosted in QEMU; the host base boots on both).
2. **The installed system boots** to what the Sun promises: Temple opens the converted TempleOS disk full-screen; Eirwen reaches the KDE session on NixOS with `nixos-rebuild` working; Midra reaches SDDM and Plasma on Gentoo and `emerge`/the interpreter works.
3. **Online-only behaviour**: offline the star is greyed with the reason; with a dead mirror or bad digest the install stops before the disk is changed (preflight) or fails with a clear message and no half-installed boot entry.
4. Items 3 to 9 of the stable list that apply (firewall, identity, strings, update and rollback path).
5. Midra only: pinned Gentoo trust (digest and signature of the stage3), kernel, bootloader, user and account setup, update/rollback, and a QEMU proof. None exists yet.

## Evidence on file today (2026-12-24)

Sources: `shrimp-work/release/results-rel*.jsonl`, `shrimp-work/suntest/results/`, `shrimp-work/release/bugs/`, the starmap flavor JSON.

| Sun | Flag now | Matrix evidence | Missing for stable / ready |
|---|---|---|---|
| Sol | stable | rel-01, rel-05 UEFI btrfs PASS | BIOS install; doctor/tool-scan/firewall evidence not in the matrix; uk/es/fr strings; migration test |
| Betelgeuse | beta | rel-02 UEFI PASS | BIOS; offline install of the payload note; the criteria above |
| Eliz | beta | rel-04 UEFI PASS | BIOS; the criteria above |
| Capella | beta | none | whole matrix (UEFI+BIOS); criteria 2 to 9 |
| Canopus | beta | none | whole matrix (UEFI+BIOS); criteria 2 to 9 |
| Polaris | beta | rel-03 BIOS ext4 **FAIL** twice (1218 s, 1606 s; the log holds only `ssh: Connection refused`, cause not found: the same signature as bug 006, the boot probe typed before the desktop was up) | find the cause, rerun BIOS and UEFI; BlackArch note |
| Sirius | alpha | suntest-03 UEFI: 4 FAIL (matrix, run1-loginclick, run2, matrix3) and 2 ERROR (matrix4, matrix5; `bootstrap not received`, bug 006); later **s2-08c UEFI btrfs online install PASS (3996 s) + update PASS (1816 s)** on the 2026-12-30 ISO (`vmtest/results.jsonl`, RESULTS.md) | BIOS online; the delta checks (doctor, health, `sunshine-declare` apply and rollback); criteria 2 to 9; alpha to stable needs the whole list. This is the gate for Altair (docs/ALTAIR.md section 8) |
| Priorus | beta | none | whole matrix online; Portage bootstrap and ownership check run in the VM; Portage only ever tested in containers (`shrimp-work/priorus/gentoo-test*.log`) |
| Eirwen | alpha | none | Calamares run (UEFI+BIOS) and reboot; README itself says "a QEMU install and reboot check is still required" |
| Temple | beta, `available: false` | none (`temple/README.md`: tested in QEMU only; hosted install "written, not run") | `image.py` end to end (about 15 min, KVM); Calamares path; tiling key binds only partly shown |
| Midra | preview, `available: false` | none | no installer (stage3 extractor prototype only, `TODO/tasks/02-midra.md`) |
| Asmodeus | no JSON in the tree | none | being built by the ASMODEUS shrimp; add it to `test/generate_install_matrix.py` OPTIONS and `install-methods.json` when its JSON lands |

Nothing has a BIOS install pass; the matrix so far is UEFI only, three Suns.

## Test plan for the matrix still to run

Needs the release shrimp's word that `~/shrimp-work/locks/vm.lock` is free, `free -g` showing at least 4 GB available, `/home` above 10 GB free (it was 28 GB on 2026-12-24).
Run: `test/runmatrix-ready.sh ISO RESULTS.jsonl` (it takes the lock itself). Ten cases, about 25 minutes each: Capella, Canopus, Sirius, Polaris, Priorus, each UEFI btrfs and BIOS ext4 (the pairs the matrix generator marks pairwise-useful), `SUNSHINE_AFTER_LOGIN_WAIT=100`.
Per installed case also collect: `systemctl --failed`, `sunshine-doctor`, `sunshine-health`, `aa-status`, firewall state, screenshot of the desktop (the release shrimp's `deep-rel.sh` does this part).

**Calamares-only Suns (Eirwen, Temple, Midra)** cannot use the text matrix. What is possible headless:

- Tier A, hook level (no GUI): boot the ISO in QEMU, partition and mount a virtio disk by hand, write the Sun name to `/run/sunshine-flavor`, run `sunshine-<sun>-preflight`, then the install hook against `/mnt` (the `PREPARED=1` idea of `sunshine-install`), install the bootloader, reboot, probe. This proves the hook, the image/NixOS closure and the boot. It does not prove the Starmap page or the module order.
- Tier B, real Calamares: start `calamares` in the live VM's session and drive it with the guest-side click helper (`test/click.py`) and screenshots; pick the Sun on the Starmap. This proves the page flow. It needs the VM session to be up (about 100 s) and is the only proof for "ready".
- Offscreen Qt tests (`test/starmap_filter_ui.cpp`) already cover the Starmap's filter states without a VM; run them after any JSON change.
- Temple adds `/dev/kvm` in the guest for the 15-minute image build; without nested KVM the build takes hours, so give it its own slot.
- Eirwen needs the network for the pinned channel and closure (several GB): run it with the user-mode network of QEMU and a free-space check.

Not run by this round: every item above. This document and the case files are the plan only.

## Evidence update 2026-12-25 (ISO built from main d3747da2, `sunshineos-2026.12.25`)

Files: `shrimp-work/release/results-final.jsonl`, `results-again.jsonl`, logs in `shrimp-work/release/os/test/matrix-logs/rel-0N*` (the elephant reports doctor clean except a pacnew note, no failed units, selfheal verify 0, graphical boot).

| Sun | Install result | Criteria met | Verdict today |
|---|---|---|---|
| Sol | UEFI btrfs offline PASS (rel-01, 39 min); encrypted UEFI btrfs PASS (rel-05, 64 min) | 1 (UEFI only), 2, 3 | keeps `stable` only if one BIOS install passes; firewall/AppArmor (5), strings (9), migration (8) have no run on file |
| Betelgeuse | UEFI btrfs PASS (rel-02, 48 min) | 1 (UEFI only), 2, 3 | stays `beta` |
| Eliz | UEFI btrfs PASS (rel-04, 41 min) | 1 (UEFI only), 2, 3 | stays `beta` |
| Polaris | BIOS ext4 **FAIL** (rel-03, 44 min, results-final.jsonl; log is only `ssh ... Connection refused`) | none | stays `beta`; this is a failed run, not "not run" |
| Capella, Canopus, Sirius | none | none | unchanged |
| Priorus | none | none | main shows `stable` without any install on file: set it back to `beta` or produce evidence |

No flag change is justified by this evidence: every stable item 1 requires UEFI **and** BIOS, and no Sun has a BIOS pass. No separate flag PR is opened.

## Cases that would let the Arch Suns reach stable (priority order, release shrimp runs them)

Line format: `test/install-matrix-ready.jsonl` (ids ready-01..10). Minutes are from the runs above (about 40 to 65, Sirius/Priorus online and Polaris longer).

1. Sol BIOS ext4 offline (new line, about 40 min): lets Sol keep stable. `{"disk_size":"80","encryption":"off","expected":"success","filesystem":"ext4","firmware":"bios","id":"ready-11","moons":"none","password":"long","sun":"sol","swap":"none"}`
2. Polaris BIOS ext4 (ready-08 is Polaris BIOS ext4; rel-03 is the same case): first read the guest console of the failure (about 45 min). The BIOS boot probe is the open question, not the installer.
3. Betelgeuse BIOS ext4 and Eliz BIOS ext4 (new lines like ready-11 with those suns, about 45 min each): with the UEFI passes these meet item 1.
4. ready-01 Capella UEFI, ready-03 Canopus UEFI (about 40 min each), then ready-02 and ready-04 BIOS (40 each).
5. ready-05 and ready-06 Sirius, ready-09 and ready-10 Priorus (online, about 60 min each).
6. Polaris UEFI (ready-07, about 45 min).

Items 5 to 9 of the stable list (firewall/AppArmor, identity, tools scan, strings, migration) are separate checks per Sun, not install cases; the `deep-rel.sh` run can collect 5 and 6 in the same VM.
