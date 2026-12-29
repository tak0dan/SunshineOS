# Tools in CursedC (Temple and Asmodeus suns)

## What CursedC is
CursedC (CC, repo `tak0dan/cursedc`, GPL-3.0-or-later compiler, LGPL runtime header) is a **milestone-1 prototype**, not shipped and not released: two source-to-source translators written in Python, HolyC to C (`cursedc.hc2c`) and a C subset to HolyC (`cursedc.c2hc`, needs `pycparser`), a C runtime header, `runtime/Libc.HC` (small libc subset for TempleOS) and tests. There is no C++, no native TempleOS back end (TempleOS's own compiler is the code generator: CursedC emits HolyC text) and no linker. See `docs/cursedc.md` for the design.

## What "tools in CursedC" can honestly mean
The Temple sun's tools are `sunshine-tools-temple` (`Sunshine.HC`, 375 lines of HolyC: doctor, backup, update, undo, the `Sunshine("...")` dispatcher). They already run inside the TempleOS guest. Almost every line calls the TempleOS API (`FileRead`, `DirMk`, `CopyTree`, DolDoc output), and the compiler has no such API (only compile-check stubs). So a whole tool cannot be recompiled. What can be: the **pure-logic cores** (parsing, comparing, path arithmetic), written once in C and run both on the host (gcc) and in the guest (translated to HolyC). The host launcher and installer scripts (bash/python) are not CursedC candidates. Asmodeus has no tools of its own: it runs the Temple system and its Temple tools; this port does not change that, and **Asmodeus stays beta and still runs the Temple system**.

## What was built (`temple/cursedc/`)
| Tool (package) | Core taken from | Functions |
|---|---|---|
| `sunshine-temple-cmd-cursedc` | `Sunshine(cmd)` dispatcher | `sun_cmd`, `sun_cmd_arg` |
| `sunshine-temple-undocheck-cursedc` | `SunWord` + the Undo.HC loop of `SunDoctor` | `sun_word`, `sun_undo_next` |
| `sunshine-temple-updiff-cursedc` | `SunUpdate` list/compare, `SunParent`, `SunMkDirs` | `sun_line_next`, `sun_classify`, `sun_parent`, `sun_dir_next` |

Each directory has the C core (`X.c`), fixtures (`X_test.c`), the hand-checked golden output (`X.out`), a host CLI (`X_cli.c`) and the HolyC that `c2hc` produced (`X.HC`). The packages ship the CLI, the `.HC` and the `.c`, are opt-in, installed next to the originals, and are in no ISO or base list.

## Verification
- Host: the fixtures built with gcc equal the golden files (read by hand against the HolyC original); pytest `test/test_cursedc_tools.py`: 13 passed, 1 skipped (guest run, opt-in), `-Wall -Wextra -Werror` clean CLIs.
- Guest: `temple/cursedc/run_guest.py` translates the three tools, builds a RedSea CD, boots a clean TempleOS V5.03 (QEMU/KVM, 1 GB, 2 vCPU, under the VM lock), runs them and compares COM1 output with the host output. See the result block at the end of this file. It also runs the ORIGINAL `SunWord` and `SunParent` from `Sunshine.HC` on the same inputs and compares.
- Packages: `makepkg` succeeds in a plain /tmp dir (checked before the reboot; hashes in the PR text).

## Not verified / missing
- `sun_cmd_arg` reads decimal only; HolyC `Str2I64` also reads hex. `sun_line_next` cuts at a buffer size (HolyC has none). The doctor, backup, update and undo commands as a whole are not rebuilt (they need the TempleOS API); the original `Sunshine()` dispatcher was compared by fixtures, not run against the original in the guest.
- Real hardware, Asmodeus image boot: not run.
- Compiler findings for the CursedC repo: `c2hc` rejects C comments (pycparser; the runner strips them), `strncmp`/`memcmp` are outside the translator's libc subset although `Libc.HC` has them (cores avoid them), and it emits `for (;;)`, which the TempleOS compiler rejects (`Missing expression`): cores use `while (1)`.

## Risks and recommendation
Cores duplicate logic that stays in `Sunshine.HC`, so two copies can drift; the oracle run in the guest is the guard. Ship as opt-in alpha only (matches the planned testing repo). Next steps: fix the three translator findings, add `strncmp`/`memcmp`, then replace the HolyC helpers in `Sunshine.HC` by the translated cores.

## Result block (run 2026-12-29, clean TempleOS V5.03, QEMU/KVM, 1 GB, 2 vCPU)
    guest session 69 s, serial 1039 bytes
    host build == guest translation: True        (cmd, undocheck, updiff: every output line equal)
    original HolyC SunWord == translated: True   (5 inputs)
    original HolyC SunParent == translated: True (5 inputs)
Serial log: `temple/cursedc/guest-serial.txt`. The first guest attempts found the `for (;;)` problem above (the run aborted with a compiler error in the guest; fixed in the cores).
