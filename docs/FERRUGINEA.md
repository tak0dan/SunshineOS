# Ferruginea: the Rust tool layer (PR-C)

Ferruginea is the Sun whose tools are Rust wherever that can be done safely and honestly. This page is the tool layer only (workspace, packages,
switch, tests, numbers). The full tool table is shared with Sangvinius: **`docs/PORTS.md`** (generated from `pkgs/sunshine-ferum-tools/tools.json`).

## What exists (all of it "preview": no VM run yet)

| Tool | Package (repo `[sunshine-ferum]`) | Binary | Notes |
|---|---|---|---|
| `sunshine-clock` | `sunshine-clock-rust` | `/usr/lib/sunshine/rust/sunshine-clock` | `check` **and `ensure`** (the Blood port refuses `ensure`; here the PATH shim would otherwise break it). Time and its local format still come from `date(1)`. |
| `sunshine-conflicts` | `sunshine-conflicts-rust` | `/usr/lib/sunshine/rust/sunshine-conflicts` | no per-row process storm |
| `sunshine-update-space` | `sunshine-update-space-rust` | `/usr/lib/sunshine/rust/sunshine-update-space` | xargs batching of 128 KiB reproduced |
| `sunshine-prompt` | `sunshine-prompt-rust` | `/usr/lib/sunshine/rust/sunshine-prompt` | files compared including mode |
| `sunshine-gpu-order` | `sunshine-gpu-order-rust` | `/usr/lib/sunshine/rust/sunshine-gpu-order` | first Rust port drafted with `tools/draft-agent`; compared on fake sysfs trees (not yet in the `sunshine-ferum-tools` depends: needs a release round) |
| (mechanism) | `sunshine-rust-switch` | `/usr/bin/sunshine-rust-switch`, shim, profile.d, `/etc/sunshine/ports.chain` | |

Boot-path, root-writing and pacman-hook tools have **no Rust port yet**: none was ported in this PR (see "Not done"). Their status in the table is `portable` with the gate
"restore point + shell fallback + differential tests + VM evidence, marked preview"; nothing in boot, root or hook paths calls a port.

## Layout and why

* `pkgs/sunshine-ferum-tools/`: one Cargo workspace (`ferum-common` + one crate per tool), std only (no third-party crates, so nothing to vendor), `Cargo.lock` committed,
  `rust-version = "1.87"` (needed for `std::io::pipe`; the host has 1.101), release profile as `engine/bootstrap-rust` (`lto`, `codegen-units=1`, `panic=abort`, `strip`; `opt-level="z"` like it).
* One PKGBUILD per tool in `pkgs/sunshine-<tool>-rust/` that builds `-p` that crate from the workspace (`$startdir/../sunshine-ferum-tools`). The repo's "one repo per package"
  convention is for packages with their own release; four 300-line tools sharing `ferum-common` and one lock file would need the shared crate published first. Each PKGBUILD names
  only its own crate, so splitting later means moving the crate and `ferum-common` (copy or tag). Not decided; open question below.
* `ferum-common`: `loc()` of `ui.sh` (same language choice, same table parsing incl. tab runs and the dropped last line), a process runner (timeout, `2>&1` through `std::io::pipe`, stdout read on a thread), awk number parsing.

## How Ferruginea prefers the Rust versions, and the revert

1. The packages install the binary under `/usr/lib/sunshine/rust/<tool>` and the symlink `/usr/lib/sunshine/ferruginea/bin/<tool>` to the shim is owned by `sunshine-rust-switch` (`tools.list`), so Rust and Blood ports of one tool can be installed together. The original (`/usr/local/bin/<tool>`) is never touched.
2. `/etc/profile.d/sunshine-ferruginea.sh` prepends `/usr/lib/sunshine/ferruginea/bin` to the PATH of **non-root** users. Root, `sudo` (resets PATH), pacman hooks, systemd units and any absolute path
   keep calling the original. Only login shells read profile.d: a graphical session whose environment does not come from one keeps the originals.
3. The shim runs the first working member of `/etc/sunshine/ports.chain` (`rust`; Sangvinius ships `blood rust`); a member that is missing, not executable or exits **126/127** is skipped; the last
   fallback is the first original found on PATH without the shim directory. Ports never use 126/127 themselves (clock 0/1/2/64, conflicts 0/10/11, update-space 0/2, prompt 0/1/2).
   A port is run as a child, so a legitimate exit code is passed on; the cost is one extra bash start (a few ms, see numbers).
4. Revert, one command: `sunshine-rust-switch off` (this user; effective at once, the PATH entry is dropped at next login) or `sudo sunshine-rust-switch off --system`; `on` reverses; `status` lists chain and ports. `SUNSHINE_PORTS=off` switches one process.
   Full removal: uninstall the packages.

## Sangvinius

Sangvinius is the child Sun: it inherits Ferruginea (repo order `sangvine -> ferum -> base`) and replaces Rust tools by Blood ones where a Blood port exists. The override is recorded in `tools.json`
(`blood_override`, text `overrides ferruginea:<tool>-rust with <tool>-blood`) and becomes effective through its `ports.chain` (`blood rust`). Rust stays installed as the next fallback.
The four Blood ports (clock, conflicts, update-space, prompt) are in `pkgs/sunshine-*-blood` and `blood_override` is set for each; `docs/SANGVINIUS.md` describes the Sun. Its chain is a drop-in, `/etc/sunshine/ports.chain.d/50-blood.chain`, so no file is shared with `sunshine-rust-switch`.

## Tests (real numbers)

* `cargo test --release --locked`: **18 unit tests** pass. `cargo clippy --release --locked --all-targets`: 0 warnings.
* `test/test_rust_tools.py` (harness `test/portdiff.py`; scenarios = those of `test_blood_tools.py` with the same fixtures and seeds, plus `ensure` and `sunshine-prompt`, files and modes compared):
  **14 tests, 189 subtests, all identical** to the shell original in exit code, stdout, stderr and the exact commands run (stub `pacman`, `timedatectl`, `date`, `df`, `findmnt`, `btrfs`).
  Intended differences: with a missing replaces table the shell prints bash's `No such file` (the Rust port stays silent, same exit code and stdout); when the prompt target is unwritable only the exit code is compared.
  The localisation tests run only when the real `/usr/local/lib/sunshine/ui.sh` exists on the machine (it does here).
* `test/test_rust_switch.py`: **9 tests** (order, fallback on missing / non-executable / 126 / 127, chain fall-through, three off switches, no loop, no original = 127).
* `test_blood_pkgbuilds.py` 6 pass. `test_packaging_policy.py::test_only_listed_packages_take_over_an_upstream_name` fails, **also on a clean checkout** (`sunshine-base` conflicts `kernel-modules-hook`): not caused here.
* pytest is not installed on the host; run in a venv in `/tmp` (`uv venv`, `uv pip install pytest`).

## Benchmarks

`tools/bench-blood-tools.py --runs 30 --blood-dir /tmp/ferum-target/release --suffix ''` (now generic over the port binary). Stub `pacman`/`df` on PATH so only the tools' own cost counts.
**Caveat:** load average 10 to 14 on a laptop with other jobs running, so medians are inflated: read the minimum. Columns: median / min in ms. RSS is not meaningful (it includes the spawning Python, as in `docs/BLOOD-TOOLS.md`).

```
scenario                                        | original ms (median/min) | rust ms (median/min)
sunshine-clock: startup: bad argument           | 296.2 / 198.7            | 4.9 / 2.0
sunshine-clock: check, 100 packages             | 454.5 / 264.2            | 35.4 / 24.4
sunshine-clock: check, 1500 packages            | 395.9 / 179.2            | 34.0 / 26.9
sunshine-clock: check, 5000 packages            | 669.6 / 327.3            | 164.4 / 130.9
sunshine-conflicts: 40 conflicts, 200-row table | 721.3 / 407.1            | 148.2 / 118.7
sunshine-update-space: startup: --help          | 4.9 / 4.2                | 2.1 / 1.8
sunshine-update-space: plan of 50 packages      | 218.8 / 131.6            | 33.9 / 27.4
sunshine-update-space: plan of 500 packages     | 239.9 / 132.4            | 36.1 / 25.6
file size (bytes): clock / conflicts / update-space | 2917 / 1456 / 2895 | 406856 / 371136 / 422800
```

The binaries are 130 to 290 times the size of the scripts (static std, `opt-level=z`, stripped); startup about 2 ms; 3 to 11 times faster at the minimum where the shell forks many helpers. The shim adds one bash start to each call (not benchmarked separately).
There is no hyperfine on the host; a Python loop with `wait4` is used.

## Packages built (plain `/tmp` build with `makepkg -fd`, `check()` runs `cargo test`; all files world-readable)

sha256 values are in the hand-over report (they change with every source edit and are not stored in git).

## Not done / not verified

* No port of any boot, root-writing or pacman-hook tool (`sunshine-reboot-recommended`, `sunshine-bootguard`, `sunshine-update-run`, ...). The table says `portable` with the gate above, nothing is claimed.
* No VM run, no install of the packages on a real system, no test of the profile.d snippet in a real login or of `sudo` PATH behaviour beyond the shim unit tests; no repo-database build (`repo-add`) and no fresh-build container.
* The inventory classification (`tools/gen-ports-table.py`) is a grep heuristic: 133 tools, 4 exists, 115 portable, 8 blocked, 6 never; the "portable" count includes large Python tools that nobody has read for this purpose.
* `sunshine-clock` `--wait` values beyond u64 saturate (bash wraps); awk's number parsing is reimplemented for decimal numbers only (no hex, `inf`, `nan`); `loc()` prefix entries use file order where `ui.sh` uses hash order.
* Ukrainian output of the shim itself: none (the shim prints only `original not found`).
