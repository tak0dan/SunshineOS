# Blood ports of system tools (opt-in, alpha)

> **Repository:** the Blood ports belong to `[sunshine-sangvine]` (`sunshine-repo sangvine enable`; on by default only on Sangvinius, opt-in on every other Arch Sun; see docs/REPOSITORIES.md). `sunshine-repo-testing` stays the generic alpha channel.

Owner request: "rebuild the system-specific tools to blood if possible and repack them as `<tool>-blood`". Three read-only reporters and one user-level utility (sunshine-prompt) are ported;
each is its own pacman package that installs `/usr/bin/<tool>-blood` **beside** the shell original. They are not in `sunshine-base` depends and
not on the ISO. The shell tools stay the supported ones.

| Package | Original | Exit codes / output | Sizes |
|---|---|---|---|
| `sunshine-clock-blood` | `sunshine-clock check` | 0 / 1 / 2, same stderr text, same words (loc) | 522 KB |
| `sunshine-conflicts-blood` | `sunshine-conflicts` | 0 / 10 (`--ask 4`) / 11 (pairs), same table rules | 466 KB |
| `sunshine-update-space-blood` | `sunshine-update-space` | 0 / 2, same report, same `GiB` rounding | 522 KB |
| `sunshine-prompt-blood` | `sunshine-prompt` | 0 / 1 / 2, same stdout and resulting files (error text of a failed copy differs) | 195 KB |
| `sunshine-gpu-order-blood` | `sunshine-gpu-order` | always 0, same stdout (preview, not wired into the shim yet) | about 200 KB |

## Toolchain

Blood **0.0.26** (pre-alpha, MIT, `github.com/anomalyco/blood`), prebuilt `linux-x86_64` toolchain installed with the project's `install.sh`
(read first; SHA-256 verified; into `$HOME/.blood` only). `blood new/check/test/build/run` all work on this Arch host (clang 23.1.7).
Archive sha256 `48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6`. No compatibility before 1.0, so every PKGBUILD pins this version
and checksum; a newer Blood needs a new port review.

## Survey: what is a candidate

| Class | Tools | Decision |
|---|---|---|
| Read-only reporter, small, no root | sunshine-clock (check), sunshine-conflicts, sunshine-update-space | **ported** |
| Reporter but writes user state / needs network+JSON / python libs | sunshine-update-check (curl, JSON, cache file), sunshine-care-show (python libs), sunshine-access (gsettings, writes config), sunshine-news | not now (would need an HTTP+JSON story and writes) |
| Root, boot path, pacman hook, repair | bootguard, doctor, update-run, selfheal, migrate, kernel, rescue, secureboot, reboot-recommended, if-sunshine (hook gate), pacman-guard, preflight, trust-repair, fix-* | **excluded by rule** this round |
| Large GUI / Qt / session | visuals(-gui), update-gui/tray, health-gui, autorotate | out of scope |
| External repos (python, own release) | hwdetect, mirrors, health | not ours to rewrite here |

`sunshine-clock ensure` switches NTP on (changes the system): it is **not** ported; `sunshine-clock-blood ensure` exits 64 and names the original.
Needs from std: files (`Fs.list/read_text`), processes (`Process.run_status` with timeout, env, stderr merge), env, args, stdout. No JSON/network needed (`std.json` exists in std, and 0.0.28 lists an official `http` package; neither was needed or tried).

## Behaviour parity

`test/test_blood_tools.py` runs original and port on identical fixtures (stub `pacman`, `timedatectl`, `date`, `df`, `findmnt`, `btrfs`, fake pacman
db, word lists) and compares exit code, stdout, stderr and the exact commands run: 11 tests, **169 comparisons, all equal** (hand-written scenarios from the
existing tests plus seeded random inputs and shell quirks: tab runs in the table, last line without newline, awk number parsing, `printf %.1f` ties).
Translations are compared only when the real `ui.sh` exists (it gates `loc` in the original; the port does the same).
One intended difference: with a missing replaces table the shell prints bash's `No such file` line on stderr; the port stays silent (same exit code and stdout).

## Packaging choice: build from source with a pinned toolchain

Options: (a) ship a prebuilt binary, (b) build in the PKGBUILD with the pinned official toolchain download (sha256) + `clang>=16`. Chosen **(b)**: no
opaque blobs in git, the source is the thing reviewed, no network at install time (only at build time), `blood test` runs in `check()`. Builds are
hermetic (`HOME`, store and cache inside `$srcdir`, `BLOOD_TOOLCHAIN=local`) and use `BLOOD_CPU=generic`: the default is x86-64-v3 (AVX2) and would
SIGILL on older CPUs. Reproducibility: two builds in the same directory give identical sha256; a different build directory gives a different binary
(paths are embedded), so the repository package is the reference, not a rebuild by someone else. Binaries are stripped, link only libc (`depends=glibc`).
Licence: our code GPL-3.0-or-later; the binary contains Blood std/runtime (MIT) and numerics derived from third parties, so the MIT text,
`THIRD-PARTY-NOTICES.md` and the Unicode licence ship in `/usr/share/licenses/<pkg>/`. No `conflicts`/`provides`/`replaces`: the file names differ.

## Benchmarks

`tools/bench-blood-tools.py --runs 30 --blood-dir DIR` (stub `pacman`/`df` on PATH so only the tools' own cost counts; the shell tools source `ui.sh`).
**Caveat:** the run was made on a loaded laptop (load average about 14, a QEMU guest running), so medians are inflated and noisy; read the `min`.
Columns are `median / min` in ms.

```
scenario                                        | original ms (median/min) | blood ms (median/min) | orig RSS KiB | blood RSS KiB
sunshine-clock: startup: bad argument           | 1493.3 / 259.1           | 48.3 / 2.0            | 17848        | 17976        
sunshine-clock: check, 100 packages             | 3632.1 / 753.5           | 17.5 / 16.0           | 18104        | 18104        
sunshine-clock: check, 1500 packages            | 889.1 / 598.5            | 130.5 / 67.4          | 18104        | 18104        
sunshine-clock: check, 5000 packages            | 589.0 / 464.4            | 192.8 / 154.1         | 18360        | 18360        
sunshine-conflicts: 40 conflicts, 200-row table | 1206.7 / 767.5           | 481.3 / 178.2         | 19256        | 19384        
sunshine-update-space: startup: --help          | 10.7 / 4.8               | 4.7 / 2.5             | 19384        | 19384        
sunshine-update-space: plan of 50 packages      | 777.9 / 414.1            | 78.4 / 31.2           | 19384        | 19384        
sunshine-update-space: plan of 500 packages     | 522.5 / 227.1            | 54.2 / 44.8           | 19384        | 19384        
sunshine-clock: file size (bytes)               | 2917                     | 522080                |              |              
sunshine-conflicts: file size (bytes)           | 1456                     | 465568                |              |              
sunshine-update-space: file size (bytes)        | 2895                     | 522272                |              |              
```

Peak memory: not resolved. `ru_maxrss` of a spawned child includes the spawning process, so every row reads about the same floor (10 to 18 MiB); no
claim is made. Binary size: Blood binaries are 160 to 350 times larger than the scripts (a static runtime and std); `--opt s --lto full` gave 334 KB for sunshine-clock instead of 522 KB (not used).
Takeaways: the ports start in about 2 ms and are faster wherever the shell forks many helpers (awk/sort/grep, a `pacman -Q` per table row), 3 to 10 times at the minimum; not a reason by itself to switch.

## What Blood lacked / risks

- No `exec`, no PATH-free spawn control, no separate stderr passthrough: used `Process.run_status` with `Stream.MergeStdout/Null` instead (enough here).
- `date` is still spawned for local-time formatting (`Clock.zone_offset` gives the UTC offset, but std has no calendar or strftime-style formatting; a hand-written formatter was not worth the risk); the clock port keeps that to stay identical to the stubs.
- Strict ownership makes every kept slice need `.clone()`; error messages are good, the learning curve is real. No library/FFI interop was needed, so "blood + rust" was **not** tried and nothing is faked.
- Cold builds take 1 to 2 minutes each (std is compiled into a store first); the `blood` store/cache must be kept out of the checkout.
- Pre-alpha: syntax and std change between 0.0.x releases, crypto/TLS packages are unaudited (unused here), only Linux x86_64/arm64 and macOS arm64 toolchains exist.

## Recommendation

| Tool | Verdict |
|---|---|
| sunshine-clock-blood | **wait**: works and is equal, but `ensure` stays shell and the original is what other tools call; offer as opt-in |
| sunshine-conflicts-blood | **ship as opt-in** (best gain: no per-row process storm); keep original as the default |
| sunshine-update-space-blood | **ship as opt-in**; keep original as the default |
| everything on the exclusion list | **keep original**; revisit after Blood 1.0 |

Rebuild: `makepkg` in `pkgs/<tool>-blood/` (needs `clang>=16`, downloads the pinned toolchain once). Tests: `cd test && python3 -m pytest test_blood_pkgbuilds.py test_blood_tools.py` (the second skips without Blood; `BLOOD_PREBUILT_DIR` reuses built binaries).
