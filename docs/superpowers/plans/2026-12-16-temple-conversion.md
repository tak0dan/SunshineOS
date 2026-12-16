# Temple conversion, milestone 1: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A CD that converts a fresh, pure TempleOS install: adds TOOM (with Freedoom) and one TinkerOS app, and can undo itself.

**Architecture:** Host-side Python fetches pinned sources, stages the components named in a manifest and writes an ISO9660 CD. Inside TempleOS, `Convert.HC` on that CD copies files to C:, backs up anything it overwrites and writes `Undo.HC`. A QMP-driven QEMU script installs TempleOS and checks the result by screenshot.

**Tech Stack:** Python 3 (stdlib, unittest), xorriso, QEMU with KVM, HolyC.

**Spec:** `docs/superpowers/specs/2026-12-16-temple-sun-design.md`

## Global Constraints
- Base is the official TempleOS ISO `https://templeos.org/Downloads/TOS_Distro.ISO`, SHA-256 `3c68ca395d0b64f779f1ffa330e2685798b17862e3c36ae4e349537fd676b40b`.
- TOOM: `Church-of-Templeos/TOOM` at `9d24014e749fee376396c8a6a4acca152e48a250`. TinkerOS: `tinkeros/TinkerOS` at `a888f18b330f650b05bcbba880da0f1d145427dd`.
- `doom1.wad` is never put on the CD; `freedoom1.wad` is the game data.
- TOOM has no licence: the CD is for local testing only, not published, until its authors agree. The builder prints this.
- QEMU: `-machine pc -accel kvm -m 2g -smp 4`, IDE disk, BIOS boot, no network device.
- Every name on the CD is at most 37 characters.
- Downloads are untrusted: fetched into their own directory, never executed on the host.
- All code under `temple/`; tests under `test/`, run by `python3 -m unittest test.test_temple`.

## Review Focus
- Conversion run twice: second run changes nothing and keeps the first Undo.HC intact.
- Target already has a different file at a component's path: it is backed up, and Undo restores it byte for byte.
- Disk full or a copy fails midway: conversion stops, says which file, and Undo removes the partial work.
- CD drive is not `T:`: Convert.HC uses the drive it was included from.
- A pinned download changed upstream: the build fails on the hash and writes no ISO.

---

### Task 1: Pinned sources

**Files:** Create `temple/sources.json`, `temple/fetch.py`, `test/test_temple.py`

**Interfaces:**
- Produces: `fetch.load(path) -> dict`; `fetch.verify(path, sha256) -> None` (raises `ValueError`); `fetch.fetch(name, cache_dir) -> pathlib.Path` (an ISO file, or a git checkout at the pinned commit).

- [ ] **Step 1:** Write tests `test_sources_are_pinned` (every entry has `url` and either a 64-hex `sha256` or a 40-hex `commit`) and `test_verify_rejects_changed_file` (`assertRaises(ValueError)` for a wrong hash; no file left at the final name after a failed download).
- [ ] **Step 2:** Run `python3 -m unittest test.test_temple`; expect failure (no module `temple.fetch`).
- [ ] **Step 3:** Implement. Download to `<name>.part`, verify, then rename. Git sources: clone with `--no-checkout`, check out the commit, assert `rev-parse HEAD`.
- [ ] **Step 4:** Tests pass. `python3 temple/fetch.py --all` downloads all three.
- [ ] **Step 5:** Commit `temple: pinned sources`.

### Task 2: Conversion CD builder

**Files:** Create `temple/components.json`, `temple/build_cd.py`; extend `test/test_temple.py`

**Interfaces:**
- Consumes: `fetch.fetch`.
- Produces: `build_cd.plan(manifest, sources_dir) -> list[tuple[Path, str]]` (host file, CD path); `build_cd.build(manifest, sources_dir, out_iso) -> Path`. CD layout: `/Convert.HC`, `/Files.TXT`, `/Payload/<target path under C:>`. `Files.TXT`: one target per line, `/Home/TOOM/Menu.HC`.

Manifest entries: `{"name","source","from","to","exclude":[],"license"}`. Two entries: `toom` (`from` `.`, `to` `/Home/TOOM`, exclude `doom1.wad`, `.git*`, `Install.HC`) and `minesweeper` (`from` `Apps/Minesweeper`, `to` `/Apps/Minesweeper`).

- [ ] **Step 1:** Tests with a temporary fake source tree: `test_excludes_doom1_wad`, `test_rejects_name_over_37_chars`, `test_rejects_two_components_writing_one_target`, `test_rejects_symlink`, `test_files_txt_lists_every_payload_sorted`.
- [ ] **Step 2:** Run; expect failure.
- [ ] **Step 3:** Implement; ISO by `xorriso -as mkisofs -iso-level 3 -l`. Print the licence warning for any component whose licence is `none`.
- [ ] **Step 4:** Tests pass; `python3 temple/build_cd.py out/temple-convert.iso` creates the ISO.
- [ ] **Step 5:** Commit `temple: conversion CD builder`.

### Task 3: VM driver and pure TempleOS install

**Files:** Create `temple/vm.py`; extend the tests; create `temple/INSTALL.md`

**Interfaces:**
- Produces CLI: `vm.py start --cd ISO [--disk IMG] | key K... | type TEXT | shot PNG | cd ISO | stop`; `vm.qcodes(text) -> list[list[str]]`; `vm.command(cd, disk) -> list[str]`. State in `~/.cache/temple-vm/`; `stop` kills only the pid from its own pidfile.

- [ ] **Step 1:** Tests `test_qcodes_shifted` (`qcodes('A;"')` gives `[["shift","a"],["semicolon"],["shift","apostrophe"]]`), `test_command_is_bios_pc_without_network` (contains `-machine pc`, `-nic none`; no `virtio`).
- [ ] **Step 2:** Run; expect failure.
- [ ] **Step 3:** Implement with QMP as in `test/qvm.py` (`send-key`, `screendump`, `blockdev-change-medium`), `-display none`.
- [ ] **Step 4:** Tests pass. Install TempleOS by hand through the driver onto a 2 GB qcow2, record each prompt and answer in `temple/INSTALL.md`, keep a copy of the clean disk as `clean.qcow2`. Verify: reboot from disk shows the desktop (screenshot).
- [ ] **Step 5:** Commit `temple: VM driver and install record`.

### Task 4: Convert.HC and Undo

**Files:** Create `temple/cd/Convert.HC`, `temple/cd/SelfTest.HC`; extend the tests

**Interfaces:**
- Consumes: `/Files.TXT`, `/Payload` from Task 2.
- Produces in TempleOS: `#include "T:/Convert.HC";` converts; writes `C:/Temple/Log.DD`, `C:/Temple/Undo.HC`, backups under `C:/Temple/Backup`; `C:/Temple/Done` marks success. `SelfTest.HC` prints `TEMPLE-TEST PASS <name>` or `FAIL <name>`.

Order for each file: check source exists; back up an existing target; append its undo line to Undo.HC; copy; compare sizes. The undo line is written before the copy so a failed run is still undoable. If `Done` exists, say so and change nothing.

- [ ] **Step 1:** Write `SelfTest.HC` with cases `fresh`, `rerun`, `existing_file_restored`, `missing_source_stops`, using a scratch root `C:/TempleTest` (Convert exposes `U0 TempleConvert(U8 *cd,U8 *root)`).
- [ ] **Step 2:** Run it in the VM from a CD without `TempleConvert`; expect a compile error.
- [ ] **Step 3:** Implement `TempleConvert` and `U0 TempleUndo()`; the CD drive comes from `__DIR__`.
- [ ] **Step 4:** Run SelfTest in the VM; four `PASS` lines in the screenshot.
- [ ] **Step 5:** Commit `temple: convert and undo`.

### Task 5: End-to-end proof

**Files:** Create `temple/e2e.py`, `temple/README.md`

- [ ] **Step 1:** `e2e.py` starts from a copy of `clean.qcow2`, includes `Convert.HC`, reboots, runs `C:/Home/TOOM/SinglePlayer.HC`, picks `freedoom1.wad`, and saves screenshots `converted.png`, `toom-menu.png`, `toom-level.png`, `toom-moved.png` under `out/temple-evidence/`.
- [ ] **Step 2:** Run it. Expected: level visible, and `toom-moved.png` differs from `toom-level.png` after holding the Up key.
- [ ] **Step 3:** Run `TempleUndo`; verify `C:/Home/TOOM` and `C:/Apps/Minesweeper` are gone (screenshot `undone.png`).
- [ ] **Step 4:** README: how to build, convert, undo; the TOOM licence note; what was not tested (real hardware).
- [ ] **Step 5:** Commit `temple: end-to-end proof`.
