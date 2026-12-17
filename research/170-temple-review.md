# 170 Temple conversion: fresh-eyes review (branch temple/conversion, head e1793e2)

Read completely: all of temple/ and test/test_temple.py. Host tests: 19 pass before, 25 after.
No VM used; HolyC reviewed by reading only (SelfTest 7/7 and e2e evidence are from the ledger).

## Review Focus results
- Second run keeps the first Undo: holds. Done present returns before anything is written; Undo present without Done refuses.
- Backup and restore: holds for plain files. Limit: `.Z` files are decompressed by FileRead, so restore is content-exact, not byte-exact (documented, no component affected).
- Partial failure then undo: holds. Undo.HC is complete before the first copy, lists every target, removes Done first so a half-undo still blocks a rerun. Gap: power loss during that one FileWrite leaves a truncated Undo.HC (documented).
- CD drive not T:: holds. Drive comes from the include stack (Convert.HC, SelfTest.HC). `root` is fixed to C:.
- Pin changed upstream: ISO path holds (hash fails, .part removed, no file). Git path did NOT hold (below).

## Findings fixed (test first)
1. fetch.py: an existing clone could not move to a new pin (checkout of an unknown commit failed), and files left in the cache survived `checkout --force` and would have gone onto the CD. Now: set-url, fetch when the commit is missing, `git clean -ffdx`.
2. build_cd.plan: names containing `$` or `%` passed the filter; they land inside string literals of the generated Undo.HC and in printed text (DolDoc). Rejected.
3. build_cd.plan: a payload target under /Temple could overwrite Lib.HC, Backup or Undo.HC. Rejected.
4. build_cd.plan: one component's file and another's directory of the same name (case-insensitive) passed and would fail midway on the machine. Rejected.
5. redsea.build: a name over 37 bytes was silently truncated in the 38-byte field. Now raises.
6. redsea.read: a directory loop or out-of-range cluster recursed forever or raised IndexError. Now ValueError.

## Licence
TOOM has no licence. Nothing ships it: `out/` and `*.iso` are gitignored, no tracked file contains TOOM or Freedoom content (checked with git ls-files and git grep), the manifest excludes doom1.wad, build_cd.py warns for licence "none", README says do not publish. Residual risk: it is a warning, not a gate. A future release script that globs out/ would publish it; keep the CD out of make-iso.sh and release flows.

## Downloaded content on the host
Sources are only copied (never executed). Symlinks are rejected, git checkout uses core.symlinks=false, names are restricted to the TempleOS set, ISO is hash-pinned, redsea.read is test-only and now bounded. Not checked: git submodules in TOOM (ignored by checkout, so not included).

## Not fixed, 50-year notes
- Python 3.11+ needed (hashlib.file_digest); fetch has no retry, and a cached ISO that fails its hash is an error, not re-downloaded.
- The pins (templeos.org URL, GitHub repos) can vanish; keep the hash and commit but consider storing the PD TempleOS ISO in release assets.
- Fixed `.part` name and fixed 2026 DATE are fine for single use.
- Two HolyC details (global redefinition when Convert.HC is included twice in one session, FileRead of empty files) were not re-tested in a VM.
