# Asmodeus: design and staged plan

Status: design, 2026-12-30. Priority 6 of the owner's list (after Arch-Sun stability, merge tool, Blood, password hardening, CursedC-core). Nothing here changes a flag: Asmodeus stays `beta`, and what runs today is Temple's system under another name (`pkgs/sunshine-starmap/flavors/asmodeus.json`, `TODO/tasks/18-asmodeus.md`, `docs/ASMODEUS-EVIDENCE.md`).

## What the Sun is
A TempleOS-style Sun: TempleOS V5.03, converted in place, hosted full-screen in QEMU (TempleOS is BIOS-only and ring 0). Asmodeus is the same Sun as Temple with one difference that matters: **its own components are built with CursedC** instead of being hand-written HolyC. It is not an Arch Sun (`base: templeos`), so `sunshine-base` migration between Arch Suns does not apply to it.

## What exists (nothing to write twice)
| Part | Where | Asmodeus uses it |
|---|---|---|
| Conversion CD, undo, QEMU harness | `temple/build_cd.py`, `cd/`, `vm.py`, `redsea.py`, `e2e.py` | as is |
| Installer path | `profile/airootfs/usr/local/bin/sunshine-temple-install`, `temple/image.py` | as is; image name comes from the flavor file |
| Launcher | `sunshine-asmodeus` (link to `sunshine-temple`, own disk and own copy) | as is |
| Payload (5083 lines of HolyC): Net 3.8k, Pkg 0.4k, Tile 0.4k | `temple/payload/Sun/*` | **the sources to be recompiled** |
| Tools (`undocheck`, `updiff`, `cmd`) | `pkgs/sunshine-temple-*-cursedc` | already C: they translate with `c2holyc` |
| Toolchain | repo `tak0dan/cursedc`: `holyc2c`, `c2holyc`, `cursedc --check-core`, `cursedc --to`, package `cursedc` (opt-in) | the build system |
| Art | `pkgs/sunshine-art-asmodeus` (placeholders) | as is |

## Boot and install (unchanged from Temple)
Calamares/text installer -> `sunshine-temple-install` fetches the pinned TempleOS ISO (hash in `temple/sources.json`) -> QEMU installs it (about 11 min with KVM) -> conversion CD runs `Convert.HC` -> raw image at `/var/lib/sunshine/temple/asmodeus.img` -> per-user copy under `~/.local/share/sunshine/temple` -> autostart `sunshine-asmodeus`. The host is a minimal Sol-style Arch with QEMU; the Sun's identity is the guest. Asmodeus adds no installer code.

## What "built on CursedC" means, stage by stage
The compiler stays TempleOS's own (it compiles HolyC in the guest). CursedC is a **source-level** layer: C/C++/HolyC source in the repo -> HolyC text -> same conversion CD. So the only thing CursedC has to guarantee is: *the HolyC it emits compiles in the guest compiler and behaves like the C program*. That is verified in a clean guest (`tests/temple_run.py`, vm2.lock), not assumed: the guest rejected `p.m` on pointers and `sizeof(expr.member)` where the host compilers accept them.

| Stage | Claim | Needs | Evidence |
|---|---|---|---|
| A0 | the Temple tools (`undocheck`, `updiff`, `cmd`) and small libraries are C, translated by `c2holyc`, run in the guest identically | done for 3 tools + `lists`/`urlparse` core samples | guest run: 22 serial lines equal |
| A1 | `Sun/Pkg` (Sha256, hash check, source parsing) written as CursedC-core C, regenerated into `Sun/Pkg/*.HC` at build time | core subset covers fixed-width ints, arrays, structs (`->`), string/memory libc, `printf`-style output, `static` funcs. Sha256 is already in `tests/core/sha256.c`; Pkg.HC needs file I/O (`FileRead`/`FileWrite` declarations in `include/temple_api.h`) | host C11 + C++17 build, guest run, `Spkg` suite from `temple/e2e.py` |
| A2 | `Sun/Net/UrlParse`, `Url`, `Dns` packet code, `Ipv4`/`Udp` header code (pure data munging) from core C | same core; byte-order helpers (`htons`) as core functions | unit tests on host, guest run of the same cases |
| A3 | drivers and kernel-facing code (`PCNet`, `Pci`, `Tcp` task glue, `Tile` WM) | **outside core**: port I/O, `Spawn`, windows, `Fs->`, HolyC-only constructs. Stay HolyC (declared through `temple_api.h`) or use a HolyC passthrough block in CursedC | existing Temple suites unchanged |
| A4 (tier A language) | components may use references, classes with methods, namespaces, default args, overloading, `new/delete` | unified front end (cursedc stage 3, tier A) | same guest runs |
| A5 | OS built from source by CursedC (own back end and loader) | machine-code back end; **not claimable** and not on the site before it exists | n/a |

Order is bottom-up: A0 -> A1 (Sha256 is already in the core tests) -> A2 -> tier A front end -> A3 where possible. Each stage must pass Temple's own suites before it changes the flavor text.

## What the CursedC subset must cover for the tools
From `docs/CURSEDC-CORE.md` in the cursedc repo (machine-checked by `cursedc --check-core`): the common subset of C, C++ and HolyC. For Asmodeus's tools this is enough for A0-A2. What the payload needs beyond it, found by reading `temple/payload`:
1. HolyC-only calls (`MAlloc`, `StrLen`, `FileRead`, `Sleep`): solved by the `include/temple_api.h` declarations plus the libc map in `c2holyc` (`malloc`, `strlen`, ...). Add per need, each with a guest test.
2. Port I/O (`InU8`/`OutU8`) in drivers: declare in `temple_api.h`; the C side is a stub for host tests.
3. Tasks and windows (`Spawn`, `Fs`, `DocPut`): A3, stays HolyC.
4. Output: the DolDoc `$` escape; `c2holyc` already refuses a stray `%`, and the HolyC string pitfalls are in `test/test_temple.py`.

## Reuse of Sol-derivation (`parent`)
`docs/STABLE-CRITERIA.md` "Derived stability" gives every Arch Sun `parent: "sol"` and only a delta test set. The same shape fits here with one change of root: Asmodeus is Temple plus a delta. Proposal (not implemented: `sunshine-flavor` `inherit()` is defined for the Arch chain and Temple has no package lists to inherit):
* `asmodeus.json` gets `"parent": "temple"` once `inherit()` accepts a non-Arch root (it would inherit only the effective stability, no package lists);
* effective stability = min(Asmodeus's, Temple's); Asmodeus `stable` needs Temple's evidence plus delta tests: one install of the Asmodeus image, the `Spkg` suite and the networking suite run on CursedC-built components, and a byte comparison "CursedC-generated payload == committed payload" at A1/A2;
* the current flavor is already conservative (`beta`, says nothing is recompiled yet); no flag moves.
`connected_to: ["sol", "temple"]` stays: it is the Starmap link, not inheritance.

## Missing today
1. A build step that regenerates payload HolyC from C sources (a make target plus a check that the committed `.HC` equals it, as `test_translated_holyc_is_current` already does for the three tools).
2. Asmodeus-specific tests: none yet; the first-evidence plan is in `ASMODEUS-EVIDENCE.md` (needs a free VM slot).
3. Tier A front end in cursedc (stage 3).
4. Real art (placeholders only).
5. A decision on Temple's hand-written HolyC once the generated one is identical. Recommendation: keep the HolyC committed (the installer must not need a C compiler) and test that it equals the generated text.

## Not decided here
No machine-code back end design, no kernel work, no change to the installer or to Temple.
