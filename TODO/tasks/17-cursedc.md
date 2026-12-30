# CursedC: unified HolyC, C and C++ language, and its Temple bridge

Design: `docs/cursedc.md`. Language: repo [cursedc](https://github.com/tak0dan/cursedc) `docs/cursedc-language.md`. Owner decisions: CursedC accepts HolyC, C and C++ and is meant to be recompiled with; **Temple stays stock TempleOS with HolyC at its core and uses CursedC as the integration layer for modern C/C++ tools and for converted Arch/Temple source packages**; **Asmodeus** (task 18) is the sun built entirely on CursedC. Repository order for the unified manager: core, extra, multilib, chaotic-aur, sunshine, others.

## Done (milestone 1 prototype)
- HolyC to C translator; all 28 Temple payload and test-repo HolyC files translate and pass a gcc check against `include/temple_api.h`.
- C to HolyC translator for a C subset, with refusal hints; round trips C, HolyC, C give equal output (SHA-256, CRC-32 equal to known values).
- `runtime/Libc.HC` and a program translated from C run correctly on stock TempleOS V5.03 in QEMU (SHA-256 digests, libc subset, precedence table).
- Reuse survey done; table in `docs/cursedc.md` section 6 and in the cursedc repo.

- Both translators rewritten in C (`holyc2c`, `c2holyc`, repo branch `shrimp/c-translators`; `pkgs/cursedc`, opt-in): output byte-identical to the Python versions on the whole corpus, ASan/UBSan clean, libFuzzer runs without crashes; Python kept only as a test oracle in `tools/legacy-python/`.

## Next, in order
1. Package a converted tool as a normal Temple package and install it with `Spkg` in QEMU (hash pins), using `pkgrepo.py`.
2. Run translated Temple code on a host through Aiwnios instead of the declaration-only header.
3. `.HC` dialect pragma, cross-file header check, clang-preprocessed C input (then pure-C functions from picolibc/musl).
4. Host helper (recipe, convert, pack, serve) and the unified package manager (Temple, pacman sync dbs, AUR metadata; order core, extra, multilib, chaotic-aur, sunshine, others; updater verifies the order; signatures).
5. Milestone 2 (C++ core through the clang JSON AST, no exceptions/RTTI), then milestone 3 (exceptions, templates, libc++). Until then C++ is unsupported and docs must say so.
6. Reverse publishing (Temple package to Arch package), only for the translatable subset.

## Open questions for the owner
Name of the host helper and of the unified manager; whether Asmodeus tracks CursedC milestones or waits for M2.
