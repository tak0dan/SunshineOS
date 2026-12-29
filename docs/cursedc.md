# CursedC and the Temple bridge (design, 2026-12-23)

Owner idea: a language that accepts HolyC, C and C++ so software moves between them by recompiling; a unified package manager that can take TempleOS repositories and Arch repositories as sources. Language definition: `cursedc/docs/cursedc-language.md` (repo `tak0dan/cursedc`). This page is the feasibility verdict, the architecture decisions and the integration with Temple and the package manager.

## 1. What is possible, honestly

| Direction | Honest coverage |
|---|---|
| HolyC to C | Good for the data-and-control-flow core: integers, pointers, arrays, classes without inheritance, default arguments, string statements, top-level code. Needs per-file rules because precedence and integer widening differ. A prototype exists and passes tests. Hard parts: the Temple kernel API (every real HolyC program calls it; a C host needs a shim per call), `lastclass`, `try/catch` (Temple task exceptions), `asm`, DolDoc strings, `#include "::/..."`, no linking model (Temple compiles source into one address space). |
| C to HolyC | Source-level output for stock TempleOS works for integer code, structs, pointers, loops. Refused or needing a rewrite: bitfields, C varargs, struct passing and returning by value (HolyC passes by pointer in practice), unions with packing assumptions, `const`/`volatile` semantics, anything touching libc beyond a small shim, undefined-behaviour reliance, 32-bit `int` overflow, `long double`, function-pointer tables, `setjmp`, threads, files, sockets, `fork`. |
| C++ to HolyC/C | Only through a real C++ front end (clang). Classes and inheritance are realistic in milestone 2; exceptions, RTTI, templates and the STL are a separate multi-year effort (milestone 3). Never claimed before it exists. |
| Running Arch binaries on Temple | **Impossible.** pacman, paru, ELF packages need Linux syscalls, libc and a different binary format. Integration means reading metadata and converting **source**. |

## 2. Architecture decision

Option A (clang/LLVM based) versus option B (small self-contained compiler for a C/C++ subset): **A for C and C++, with our own HolyC front end**, staged.
- Writing a C++ compiler alone (option B) is not buildable in a realistic time; clang already parses C and C++. A HolyC front end is small (the prototype is about 450 lines) and lowers to C first, so gcc and clang are the code generators on Linux hosts, and mixed programs work with no new ABI (System V x86-64).
- For TempleOS the first back end is **HolyC source**, not machine code: TempleOS's own JIT is the code generator, so no binary format and no calling-convention work (its convention is its own and I did not verify it; that is why binary output is deferred). Machine-code output (LLVM freestanding ring-0 objects plus a loader in HolyC) is milestone 3 and design only.
- Stages: M1 HolyC+C subset (host: done as prototype; C-to-HolyC text for Temple: next), M2 C++ core without exceptions/RTTI via clang AST, M3 exceptions, templates, libc++ subset.

## 3. Runtime layers

- `libcursed` for C hosts (`include/cursed.h`, LGPL-3.0-or-later): HolyC types, `Print`, `MAlloc`, string and memory calls over libc. LGPL so translated programs keep their own licence.
- `C:/Sun/Cursed/Libc.HC` for stock Temple (to write): the small libc subset (`memcpy memset strlen strcmp strcpy snprintf` over `MemCpy StrPrint` etc., `malloc` over `MAlloc`), public domain like the rest of Temple's own code. Fixed-size stack, no files, no sockets: not libc.

## 4. Temple integration: CursedC as the unification layer for modern tools

Temple stays stock TempleOS with HolyC at the core; its own HolyC keeps running untouched. CursedC is how modern C/C++ software gets into it.

How a modern tool becomes a Temple package:
1. A host-side build recipe (`recipe.toml`: upstream source URL + hash, files to take, dialect, entry point) is run by the helper on the Linux host (the installed system hosts Temple in QEMU, so the host is always there; it can also be a CI machine that publishes finished repositories).
2. `cursedc` converts the C sources to HolyC text (`.HC` files under `Apps/<Name>/`), links the Libc.HC shim, and `temple/pkgrepo.py` packs the tree into the normal Temple repository format (`index.TXT`, `.PKG`, hash-pinned files).
3. On Temple, `Spkg("install", name)` installs it exactly like any HolyC package: hashes verified, files backed up, `remove` undoes it. **No compiler runs on Temple** and no new trust mechanism is needed. A tool that is compiled on the host is audited by its hash pin plus the signed repository index (signing is still a TODO in task 16).
4. Alternatively, the Temple client asks a host-side helper service over the virtual network (QEMU user network, off until `SunNet;`) to build on demand; the helper returns the same repository files. Same trust model, and the build output is cached.

What the tool needs on stock TempleOS: only the Libc.HC shim and the HolyC compiler that Temple already has; everything runs ring 0 in one address space, so a bug in a converted tool can crash the machine (same as any HolyC).

Realistic first candidates (small, pure computation, no OS services): SHA-2/CRC/base64/hex libraries, miniz-style inflate, stb-style image decoders, cJSON, a tiny expression evaluator, small Forth/Lisp interpreters, text-formatting utilities. **Not realistic**: Lua (needs `setjmp`, `strtod`, stdio; possible after M2 with a larger shim), anything with threads, POSIX files, sockets, `fork`, dynamic loading (curl, git, python, bash, vim, sqlite), anything C++-with-STL before M3, GPU or audio stacks.

## 5. Unified package manager (design only)

One front end, source plug-ins, a resolver, one trust model.

| Piece | Decision |
|---|---|
| Front end | one command set (`install remove search update list sources`), modelled on pacman/paru syntax (`-S -R -Ss -Syu -Q`), the same words Temple's `Spkg` already uses |
| Plug-ins | (1) Temple repositories (the existing format, hash pinned); (2) pacman sync databases; (3) AUR metadata (RPC/`.SRCINFO`); (4) Sunshine repo (a pacman repo); each plug-in returns `name, version, deps, source or binary, signature info` |
| Repository order | `core, extra, multilib, chaotic-aur, sunshine`, then every other repository in `pacman.conf` order. A repository missing from the config is skipped and the rest keep their relative order. The updater **verifies** the order before it resolves (reads `pacman.conf`, compares to this list, and reports or repairs a wrong position) because the first repository that has a package wins |
| Resolver | host side only: pacman's dependency semantics for pacman sources, Temple's (no dependencies yet) for Temple repos; a converted package records the upstream package, version and CursedC version it came from |
| Trust | pacman: keyring signatures as pacman already does. Temple: hash pins today, repository signature planned. Converted packages: signed by the Sunshine key as the publisher, with the upstream source hash recorded; nobody installs unsigned conversions |
| Where it runs | the full manager, resolver and converter run on the Linux host. The HolyC client on Temple stays small: fetch index, check hashes, install. Reverse direction (publishing Temple packages as Arch packages built from translated C) is possible only for packages inside the C-translatable subset and is a later step |
| Licence rules | keep upstream notices and `SPDX` lines in every converted file (the prototype copies notice lines); record upstream licence in package metadata; GPL sources translate to GPL output; refuse packages with no licence (TOOM stays out); generated output carries "translated by cursedc" |

Status: nothing of section 5 is implemented.

## 6. Reuse (survey of 2026-12-23)

| Component | Existing work (licence) | Decision |
|---|---|---|
| HolyC rules | TinkerOS/TempleOS compiler sources (Unlicense / public domain) | reuse as specification: precedence table from `CompilerA.HH`/`CInit.HC`, confirmed on real TempleOS |
| HolyC compiler on hosts | holyc-lang / hcc (BSD-2-Clause) | wrap, not base: its transpiler output was wrong in our test and it uses C operator precedence; usable as an optional native compiler for the common subset |
| TempleOS API on hosts | Aiwnios (BSD-3-Clause) | wrap (planned): run translated Temple code on a host |
| Other HolyC-to-C tools | Lilith (GPL-2.0-only), HolyC2C and TOSTranslatedCode (no licence) | not used (licence) |
| C parser | hand-written in C (`src/c2hc_parse.c`); pycparser only as a test oracle in `tools/legacy-python/` | own code |
| C/C++ ingestion | clang/LLVM JSON AST (Apache-2.0 with LLVM exception) | reuse in milestone 2 (verified it dumps a C++ AST here) |
| C/C++ unifiers | cppfront, Carbon (Apache-2.0 with LLVM exception) | not used: neither ingests existing C/C++ into another target |
| libc | musl (MIT), picolibc (BSD-3-Clause), newlib, LLVM libc | thin `Libc.HC` now; upstream pure-C functions later through clang-preprocessed input |
| libc++ | LLVM libc++ freestanding | milestone 3 |
| Temple modules | Sunshine payload, TinkerOS/Shrine/ZealOS donors | translate unchanged (28-file conformance) |

Full table with reasons: `cursedc/docs/cursedc-language.md` section 5.

## 7. What was built and tested

Repo `tak0dan/cursedc` (main): HolyC-to-C and C-to-HolyC translators, `cursed.h`, `runtime/Libc.HC`, Temple API declaration header.
- 7 test methods pass: golden files, compile-and-run, mixed C+HolyC binary, round trips C to HolyC to C (SHA-256, CRC-32, lists, basics) with equal output, 12 + 14 refusal cases.
- All 28 HolyC files of the Temple payload and test repo translate and pass a gcc check against the API header (syntax only).
- **On stock TempleOS V5.03 in QEMU** (`tests/temple_run.py`, under `vm.lock`): a SHA-256 written in C, translated by `c2hc` (then the Python version, now `c2holyc`), printed the three correct digests; the Libc.HC functions and the operator-precedence table gave the expected values; output compared automatically through COM1 (12 lines), screenshot read.
- The precedence table is now confirmed (`1+2<<3` is 17 on TempleOS); `%x` prints lowercase, `%X` uppercase.

Not done: C++, native machine-code back end, package conversion through `Spkg`, host helper, unified manager, Aiwnios integration.
