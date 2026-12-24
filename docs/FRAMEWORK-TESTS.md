# Framework tests: fault injection and the pre-publish gate

Owner: QA. Spec: docs/FRAMEWORK-SPEC.md (sections 4, 5.4, 6, 10). One command runs everything that needs no root and no VM:

```
test/static.sh                       # static gate (seconds): shipped commands, staged libs, hooks, --help, sourced paths, shellcheck
test/fault/run-all.sh [fragment...]  # fault injection in containers (about 9 min for all 13 scenarios; QA_DEBUG=1 prints each tool log)
```

## How the harness works
`test/fault/stage.sh` lays out what the packages install (same tool list and `/usr/local` to `/usr` rewrite as `tools/stage-base.sh`), `mkpkg.sh` turns the
trees into real pacman packages with an mtree, `setup.sh` (inside the container) builds a local `file:///repo` and installs `sunshine-base`, `-health`,
`-boot-rebuild`, `-update`, a `linux` marker package and a `qa-lib`/`qa-app` pair, so "reinstall from the pacman cache" and `pacman -Qkk` are real.
Containers: image `fwqa-arch:1` (archlinux + python), names `fwqa-<scenario>-<pid>`, `--rm --memory 2g --network none`; nothing outside them is touched.
Each scenario sets up the system, injects one fault, runs the tool and prints `RESULT <scenario> <assertion> PASS|FAIL`.
Assertion kinds: **repaired** (the tool's own check is healthy afterwards, not just "a file exists"), **strategy** (the right fallback rung ran, in order),
**journal** (evidence in `/var/lib/sunshine/care/journal/*.jsonl`, spec 8), **clean** (no raw "No such file" / "command not found").
`test/fault/xfail.txt` is a ratchet: known gaps of the current tools with an owner. A new FAIL fails the run; a listed gap that now passes (XPASS) fails
the run until its line is deleted, so a fix is locked in. When a team lands work, run the suite, delete the XPASS lines, commit.

## Scenario matrix (first run on main 5ee9eab3: 22 pass, 35 expected fail; after PRs #6, #12, #14 and #15: 64 pass, 5 expected fail (01 repaired and clean, 12 repaired, 13 help, 15 journal))
| # | fault injected | tool run | passes today | gaps (owner) |
|---|---|---|---|---|
| 01 | every lib in /usr/lib/sunshine deleted, one at a time | each tool `--help`, `sunshine-selfheal repair` | - | libs not restored, 10 tools print raw "No such file", no selfheal, no journal (AUTOMATION) |
| 02 | `sunshine-boot-rebuild` missing + stale initramfs | `sunshine-health --fix` | repaired, no "command not found", fallback used | journal (AUTOMATION) |
| 03 | corrupt initramfs; kernel image gone; mkinitcpio failing | `sunshine-health --fix` | rung 1 works, kernel restored, no crash | kernel not named as cache reinstall; no manual last rung; journal (REPAIR) |
| 04 | emptied keyring, offline | `sunshine-health --fix` | keyring repaired, SigLevel untouched | ladder order not shown, journal (REPAIR) |
| 05 | first mirror dead | `sunshine-update-run --yes` | - | update stops before mirrors (needs sunshine-keyring channel file); no failover record (UPDATE) |
| 06 | stale db.lck; live holder | `sunshine-fix-pacman`, `sunshine-update-run` | stale removed, live lock kept and named | journal (UPDATE) |
| 07 | partial upgrade (lib v2, app v1) | `sunshine-health --fix` | injection visible to `pacman -Dk` | pacman-deps has no automatic fix; no `-Syu` rung (REPAIR) |
| 08 | cache volume full (tmpfs 40M), no paccache | `sunshine-health --fix` | no raw error, installed packages kept | package-cache check blind to a full volume; no prune fallback (REPAIR) |
| 09 | bad fstab UUID + malformed line | `sunshine-health --fix` | - | "needs your decision": no nofail/comment strategy, no backup (REPAIR) |
| 10 | interrupted update (db.lck, .part, update.state) | `sunshine-update --repair` | - | engine needs trust material; no resume/cleanup record (UPDATE) |
| 11 | file modified + file deleted in sunshine-base | `sunshine-selfheal repair` or health `changed-files` | - | **`changed-files` runs `pacman -Qkq`, whose quiet output drops the "No such file" lines: it reports healthy with a file missing**; modified files need `-Qkk` (REPAIR) |
| 12 | update armed, boot never confirmed | `sunshine-bootguard`, `sunshine-care boot-guard` | `bootguard status` on a fake root | no boot-time guard unit (AUTOMATION) |
| 13 | regressions: `--help` without tty, one `sunshine-update`, hooks exit 0 with a lib missing | all tools | update --help, single update, hooks exit 0 | 35 tools do not answer `--help` cleanly (ALL) |

Not covered yet (needs a VM; run only under `~/shrimp-work/locks/vm.lock` when the release matrix is idle): a real failed boot after an update (rollback to the
previous kernel/snapshot), a real mkinitcpio with a real kernel, btrfs bootguard slots, ESP repair, `grub-install`. The container uses a marker kernel and a stub `mkinitcpio`,
so these scenarios prove the ladder logic, not the real image.

## Static gate (test/test_framework_gate.py, wired into test/static.sh)
Extends `test_shipped_commands.py`, `test_stage_base_libs.py`, `test_stage_base_coverage.py`. Ratchet file `test/framework-gate-baseline.txt` lists known gaps (48 tools without `--help`).
- every staged tool handles `--help` (new tools without it fail; fixed ones must leave the baseline);
- every sourced file, in any path form, exists and is staged; no package installs into `/usr/local/bin`; shellcheck errors ratchet; hook `Exec` programs are shipped;
- strict xfail, they start guarding when the spec item lands: integrity manifest per Sunshine package and `tools/make-manifest.sh` (5.1), `bootstrap.sh` under 150 lines and shellcheck-clean (5.4), every hook runs through `hook-run` (10).

## Contract checks to add when the engine lands (sec 7.1, 4)
`sunshine-care lint`, exit codes 0..6, hook exit 0 with `SUNSHINE_NO_HOOKS`, `ladder` event order, last strategy `manual`, durations over 24 h written as `null`.
