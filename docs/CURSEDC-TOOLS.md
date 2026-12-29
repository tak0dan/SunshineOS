# Tools in CursedC (Temple and Asmodeus suns)

## What CursedC is
CursedC (CC, repo `tak0dan/cursedc`, GPL-3.0-or-later compiler, LGPL runtime header) is a **milestone-1 prototype**, not shipped and not released: two source-to-source translators written in C (since the C rewrite, branch `shrimp/c-translators`; no Python, no pycparser), HolyC to C (`holyc2c`) and a C subset to HolyC (`c2holyc`), a C runtime header, `runtime/Libc.HC` (small libc subset for TempleOS) and tests. There is no C++, no native TempleOS back end (TempleOS's own compiler is the code generator: CursedC emits HolyC text) and no linker. See `docs/cursedc.md` for the design.

## What "tools in CursedC" can honestly mean
The Temple sun's tools are `sunshine-tools-temple` (`Sunshine.HC`, 375 lines of HolyC: doctor, backup, update, undo, the `Sunshine("...")` dispatcher). They already run inside the TempleOS guest. Almost every line calls the TempleOS API (`FileRead`, `DirMk`, `CopyTree`, DolDoc output), and the compiler has no such API (only compile-check stubs). So a whole tool cannot be recompiled. What can be: the **pure-logic cores** (parsing, comparing, path arithmetic), written once in C and run both on the host (gcc) and in the guest (translated to HolyC). The host launcher and installer scripts (bash/python) are not CursedC candidates. Asmodeus has no tools of its own: it runs the Temple system and its Temple tools; this port does not change that, and **Asmodeus stays beta and still runs the Temple system**.

## What was built (`temple/cursedc/`)
| Tool (package) | Core taken from | Functions |
|---|---|---|
| `sunshine-temple-cmd-cursedc` | `Sunshine(cmd)` dispatcher | `sun_cmd`, `sun_cmd_arg` |
| `sunshine-temple-undocheck-cursedc` | `SunWord` + the Undo.HC loop of `SunDoctor` | `sun_word`, `sun_undo_next` |
| `sunshine-temple-updiff-cursedc` | `SunUpdate` list/compare, `SunParent`, `SunMkDirs` | `sun_line_next`, `sun_classify`, `sun_parent`, `sun_dir_next` |

Each directory has the C core (`X.c`), fixtures (`X_test.c`), the hand-checked golden output (`X.out`), a host CLI (`X_cli.c`) and the HolyC that `c2holyc` produced (`X.HC`). The packages ship the CLI, the `.HC` and the `.c`, are opt-in, installed next to the originals, and are in no ISO or base list.

## Translators in C (this PR)
The Python translators are gone from the build and test path: `holyc2c` and `c2holyc` are C11 programs (own lexer, parser and emitter, arena allocator, no libraries), built by `make` in the cursedc repo and packaged as the opt-in package `pkgs/cursedc` (makedepends `gcc make`, GPL-3.0-or-later and LGPL-3.0-or-later for `cursed.h`; in no base or ISO list). The three Temple tool packages do not need it at run time: they ship the generated `.HC` and the `.c`. The translated HolyC of the three cores is byte-identical to what the Python translator produced; `test/test_cursedc_tools.py::test_translated_holyc_is_current` checks it with the C binary. Parity numbers, subset and fuzz runs: `docs/translators.md` in the cursedc repo.

## CursedC-core
The three cores are written in CursedC-core, the common subset of C, C++ and HolyC (`docs/CURSEDC-CORE.md` in the cursedc repo): `cursedc --check-core` accepts them, they build as C++17 with `-Wall -Wextra -Werror` and print the same output (`test_core_conformance_and_cxx`). The cursedc repo also carries core versions of SHA-256 and `UrlParse`; the survey of which other Temple tools fit is in that document.

## Verification
- Host: the fixtures built with gcc equal the golden files (read by hand against the HolyC original); pytest `test/test_cursedc_tools.py`: 13 passed, 1 skipped (guest run, opt-in), `-Wall -Wextra -Werror` clean CLIs.
- Guest: `temple/cursedc/run_guest.py` translates the three tools with `c2holyc` (CURSEDC_BIN or PATH), builds a RedSea CD, boots a clean TempleOS V5.03 (QEMU/KVM, 1 GB, 2 vCPU, under the VM lock), runs them and compares COM1 output with the host output. See the result block at the end of this file. It also runs the ORIGINAL `SunWord` and `SunParent` from `Sunshine.HC` on the same inputs and compares.
- Packages: `makepkg` succeeds in a plain /tmp dir (checked before the reboot; hashes in the PR text).

## Not verified / missing
- `sun_cmd_arg` reads decimal only; HolyC `Str2I64` also reads hex. `sun_line_next` cuts at a buffer size (HolyC has none). The doctor, backup, update and undo commands as a whole are not rebuilt (they need the TempleOS API); the original `Sunshine()` dispatcher was compared by fixtures, not run against the original in the guest.
- Real hardware, Asmodeus image boot: not run.
- Compiler findings for the CursedC repo (all three fixed in the C translators: C comments are read natively, `strncmp`/`memcmp`/`strcat`/`strchr`/`atoi` pass through to `Libc.HC`, `for (;;)` is emitted as `while (1)`). The cores still contain their workarounds (`sun_prefix`, `while (1)`); they can be simplified later, the translated HolyC is the same today.

## Risks and recommendation
Cores duplicate logic that stays in `Sunshine.HC`, so two copies can drift; the oracle run in the guest is the guard. Ship as opt-in alpha only (matches the planned testing repo). Next steps: simplify the cores now that the translator findings are fixed, then replace the HolyC helpers in `Sunshine.HC` by the translated cores.

## Result block (run 2026-12-29, clean TempleOS V5.03, QEMU/KVM, 1 GB, 2 vCPU)
    guest session 69 s, serial 1039 bytes
    host build == guest translation: True        (cmd, undocheck, updiff: every output line equal)
    original HolyC SunWord == translated: True   (5 inputs)
    original HolyC SunParent == translated: True (5 inputs)
Serial log: `temple/cursedc/guest-serial.txt`. The first guest attempts found the `for (;;)` problem above (the run aborted with a compiler error in the guest; fixed in the cores).
