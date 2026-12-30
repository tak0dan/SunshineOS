# Blood: toolchain pin review and drafted upstream issues (not posted)

## Pin review (2026-12-30)

Pinned today in every `pkgs/*-blood` and `sunshine-blood-lang`: **0.0.26**, sha256 `48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6`.
Newer releases: 0.0.27 (2026-12-30), **0.0.28** (2026-12-30, latest; daily cadence). 0.0.28 `blood-0.0.28-linux-x86_64.tar.gz` sha256
`6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b` (equals `SHA256SUMS.txt` of the release).

What the 0.0.28 release notes change that touches us: OpenSSL backends replaced by AWS-LC (TLS/crypto packages only, we use neither); "store, cache, wire and hot-reload ABI
versions are unchanged from v0.0.27"; `blood rewrite --to 0.0.28 --from 0.0.27` exists for source changes. Nothing in the notes mentions `Stdio`, `Process`, `Fs` or `Clock`.

Evidence: with the 0.0.28 toolchain (unpacked, `BLOOD_BIN`, `BLOOD_TOOLCHAIN=local`) the differential suite `test/test_blood_tools.py` (clock, conflicts, update-space, prompt) gave
**13 passed, 183 subtests passed**, same as with 0.0.26; `blood test` of the packages passes. **Not done:** a PKGBUILD bump (the release shrimp is publishing the existing packages, versions untouched),
a build of every package with 0.0.28, `sunshine-blood-lang` repackaging. **Recommendation:** do not follow the daily releases; bump once as one reviewed change (`_blood`, the sha256 in each PKGBUILD,
`PINNED_SHA` in `test/test_blood_pkgbuilds.py`, `docs/BLOOD-TOOLS.md`) after the next Arch-Sun release, re-running the differential suite; pre-alpha means no compatibility promise, so the pin stays.

## Corrections to what earlier notes in this repo said

- Local time: `std.sys.Clock` has `wall()` and `zone_offset(t)` (seconds east of UTC, local zone) in 0.0.26 already. What is missing is calendar/strftime-style formatting, not the offset.
- JSON: `std.json` (`@derive(std.Json)`, `encode`, `decode`, `Cursor`) exists. HTTP: the official `http` package (0.0.28 lists it) needs the Net capability; its TLS is marked unaudited. Neither was tried.

## Gaps found while porting (drafts for upstream issues)

Each draft states what we did, what we expected, and a minimal case. Check the current release before posting; none was posted.

1. **`std.sys.Stdio` has `eprintln` but no `println`.** Expected the stdout twin. Today: `Stdio.write_out(str)` which `fails { IoError }`, so every tool writes a wrapper
   `fn out(t: str) { try { Stdio.write_out(t)? } catch { _ => () } }` and appends `\n` by hand. Minimal case: `Stdio.println("x")` is rejected with "no method `println` on `std.sys.Stdio`".
   Suggestion: `println`/`print` that ignore or report `BrokenPipe` like `std.cli.report`.
2. **No `exec`.** A launcher that replaces itself with another program (the ports shim, thin wrappers) must spawn a child with `Process.run_status` and forward the status, losing the
   terminal/stdin/stdout passthrough (output is captured, `Stream.MergeStdout` or `Null`). Request: `Process.exec(cmd) -> never` (POSIX `execve`), or a spawn with inherited stdio.
3. **Local time formatting.** `Clock.zone_offset` exists; there is no way to format a `Timestamp` as `date +"%Y-%m-%d %H:%M"` without writing the calendar by hand. Request: a documented civil-time
   conversion (`Timestamp` + offset -> y/m/d/h/m/s) and a small strftime subset.
4. **Following a symlink with a `str` path.** `Fs.stat(path: str)` is `lstat`; the following variant exists only as `stat_follow_os(OsPath)`. Shell `[ -f p ]` follows links, so ports approximate it by reading the file.
   Request: `Fs.stat_follow(path: str)` or an `is_file`/`is_dir` pair.
5. **No `join` on `Vec<str>`** (0.0.26 `no method .join on std.Vec<str>`): every port hand-writes a loop. Check 0.0.28 before posting.
6. **Documentation gap:** the shipped guides do not list `std.json` and the `http` package together with the capabilities a CLI tool would need; we first concluded they were missing.
