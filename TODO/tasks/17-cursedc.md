# CursedC: unified HolyC, C and C++ language, and its Temple bridge

Design: `docs/cursedc.md`. Language: repo [cursedc](https://github.com/tak0dan/cursedc) `docs/cursedc-language.md`. Owner decisions: CursedC accepts HolyC, C and C++ and is meant to be recompiled with; **Temple stays stock TempleOS with HolyC at its core and uses CursedC as the integration layer for modern C/C++ tools and for converted Arch/Temple source packages**; **Asmodeus** (task 18) is the sun built entirely on CursedC. Repository order for the unified manager: core, extra, multilib, chaotic-aur, sunshine, others.

## Done (prototype, milestone 1, one direction)
HolyC-to-C translator for a documented subset, `cursed.h`, golden and mixed C+HolyC tests (17 checks pass), 7 of 28 Temple payload files translate.

## Next, in order
1. Milestone 1 finish: Temple API shim header for hosts, `#if`/`#ifdef`, `class` members of Temple types, function pointers, `switch start/end`, argc/argv; get Pkg.HC and Tile.HC translating (conformance list in the cursedc README).
2. C-subset to HolyC source back end plus `C:/Sun/Cursed/Libc.HC`; first converted package (SHA-2 or cJSON) installed with `Spkg` in QEMU under `vm.lock`; verify the operator-precedence table on a real TempleOS.
3. Host-side helper (recipe, convert, pack with `pkgrepo.py`, serve) and recipe format.
4. Unified package manager: plug-ins (Temple, pacman sync dbs, AUR metadata), repository-order check in the updater, signing of converted packages.
5. Milestone 2 (C++ core through clang, no exceptions/RTTI), then milestone 3 (exceptions, templates, libc++ subset). Until M3 ships, templates, RTTI, STL and exceptions are unsupported; docs must say so.
6. Reverse publishing (Temple package to Arch package from translated C), only for the translatable subset.

## Open questions for the owner
Name of the host helper and of the unified manager; whether Asmodeus tracks CursedC milestones or waits for M2.
