# TODO sweep 400/430 (2026-12-18)

Branch `work/400-todo-sweep` on origin/main be24264. Owner items: `research/430-owner-decisions.md`.

## Baseline
`tools/sync-overlay.sh` must run before the tests in a fresh worktree (the profile copies are generated and ignored; without it `test_desktop_tools` fails with a missing file). With it: 1,020 passed, 43 skipped, 2 failed in `test_ui_anim` (timing under load; both pass alone, 9/9). With this sweep's tests added: see the last line of this file.

## Task 08, release tests of 1.9
No ISO exists on this machine (no `out/fast`, `out/fast-prev`, `release/parts` is empty, only the Temple conversion ISO). Building one is a host-level job, so the VM items were not tried and are NOT claimed. Not tried: swap 2x RAM / none / encrypted install / graphical swap page / too-small disk, real bootguard rollback, boot menu on firmware and Ventoy, NVIDIA/AMD/hybrid, hibernation on hardware, upgrading old installs. The shared VM slot lock (`flock /var/tmp/sunshine-vm-slot.lock`) was never needed.
Done in containers instead: the converge path on a plain Arch image (docker `archlinux:latest`, network): pacman health, the pinned key is fetched and trusted, `[sunshine]` is added last and verified, the system upgrades, repeat runs stay idempotent. The install of `sunshine-base` (2.4 GB with dependencies) did not finish inside 15 minutes, so the later steps are unverified. Finding: on a plain Arch the converge script must not be placed at `/usr/bin/sunshine-converge`, because `sunshine-base` ships that path (conflicting files); run it from a download directory. `sunshine-hwdetect`, swap and bootguard keep their existing unit and fixture tests only.

## Task 12, old key
Two different trust paths:
1. Systems that trust the revoked 2026-C key: `sunshine-update --repair-current-repo-trust` pins and verifies the 2026-D key (fingerprint pinned in the script, key statement checked by `repo-keys`). Run for real in a container with the public channels: `pacman -Sy` fails before ("key D529... is unknown"), works after, repeat is a no-op. Script: `test/old-key-container.sh` (docker and network; reads no private key). Unit coverage already in `pkgs/sunshine-update/tests/test_trust_repair.sh`. VM proof still open.
2. Systems on the oldest channel `repo` (key 2FEC611A...A4B6BE): needs the owner's machine. Exact steps for the owner, in `~/Projects/sunshine-elephant/repos/sunshineos-repo`:
   1. publish `repo-2026d` first (already live) and have `SUNSHINE_KEYRING_SRC` point to a sunshine-keyring checkout;
   2. `scripts/publish-transition.sh --key-dir OLD_KEY_DIR --new-repo DIR_OF_REPO_2026D --out EMPTY_DIR` (builds and verifies with the old public key alone, uploads nothing);
   3. read the "added to the old release" list, then rerun with an empty `--out` and `--publish`;
   4. to undo, upload `before/sunshine.db` and its `.sig` back.
   The plan check (`scripts/transition-plan.py`) refuses an unsafe plan; the script also refuses if the old release changed meanwhile.

## Task 13, own packages
Policy test `test/test_packaging_policy.py`: Sunshine metapackages (`sunshine-edition-*`, `sunshine-moon-*`) depend only on in-tree Sunshine packages (bash/python allowed); the netinstall Desktops group uses upstream names only; only `sunshine-fastfetch` may take over an upstream name; `librepods` keeps pkgrel 0.x. Result: policy holds except `sunshine-fastfetch` (decision 7). The `illogical-impulse-*` recipes in `pkgs/` are unused copies (ISO builds end-4's recipes).
Real runs in an Arch container: `sunshine-unison` CLI full cycle (stack add/move, set, plan, apply, undo, settings, history) with "skipped: not installed" for absent desktops as designed; TUI works in a pty (without a terminal it ends with a curses error, expected); GUI offscreen ran 15 s without a crash. Evolution Engine on the offline fixtures: `--check --plan --verify --history --health` all return JSON; without fixtures it correctly demands Stage A trust. Not run: Lazarus (no repo), sunshine4 UI (Hyprland headless failure), anything on a real installed system.

## Task 14
No new AUR names without the owner (decision 1). Existing three are published per TODO.

## Task 15 / housekeeping
Removed three merged, clean, idle worktrees: `senior/fix210`, `senior/integ150-sunshineos`, `senior/integ190` (branches kept). Not touched, because another team may still use them: `release-2026c/src` (24 GB, a shell sits in it), `senior/packages-wsl-wt/{out,cache}` (5 GB, WSL task), `senior/temple-wt/out`, `/var/tmp/sunshine-qvm-matrix*` (matrix VM). Docker: all my containers ran with `--rm` and are gone; no images or volumes were created. Candidates for the owner to approve: those four. In git: no packages/ISOs tracked, no duplicated overlay files.

## Versions needing publication
None. No package version changed; nothing here touches a signed channel. Tests and docs only.

Final: 1,026 passed expected = baseline 1,020 + 6 new policy tests; 2 timing failures in test_ui_anim pass alone.
