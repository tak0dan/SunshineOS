# Owner decisions needed (2026-12-18, from the TODO sweep 400/430)

Everything below needs the owner. Nothing here was done. Each item has options and a recommendation.

## 1. New AUR names (task 14)
Current AUR: `sunshine-store-git`, `uni-pkg-git`, `windfall`. Rule so far: a package never on the AUR needs the owner's OK; `suspcheck`, `sunshine4`, `sunshine-health` stay Sunshine-repo-only.
Candidates with standalone value: `repo-keys` (generic key rotation for any custom pacman repo), `spkg` (pacman output styling), `sunshine-unison` (settings across desktops), `sunshine-hwdetect` (hardware/driver detection).
- A: publish none (keep the SAUR as the only source). Safest, nothing to maintain.
- B: publish `repo-keys` only (useful to others, no Sunshine branding, pinned-key model is a good fit for the AUR).
- C: publish B plus `sunshine-unison` and `sunshine-hwdetect`.
Recommendation: B. Needs: the owner's AUR account/key, and "ambiguous package" rule (tools/ambiguous-aur.txt) then makes the ISO take the AUR version.
Also still open: the owner files AUR deletion requests for the mistaken `suspcheck` and `sunshine4` and the orphaned `calamares-sunshine`.

## 2. Betelgeuse immutability: hosting and signing (task 05)
Design is not decided by me: choose one.
- A: new repo `sunshine-atomic`, an own CLI over btrfs snapshots (subvolume per deployment, GRUB entry per deployment, `sunshine-bootguard` for boot counting). Reuses what exists; no new signing trust.
- B: adopt ostree/bootc (composefs, fs-verity). Fedora-level integrity, but needs OCI images built and hosted and a signing key for them.
- C: Arkdep-style image deployments (tarball per deployment on the SAUR release host).
Hosting: images are 1-3 GB, GitHub release assets (2 GB limit per file) fit only A or split C; B needs a registry (ghcr.io under the owner's account).
Signing: B and C need a new signing key for images or reuse of the 2026-D repo key (not recommended: a leaked image key must not sign packages).
Recommendation: A for the first milestone (done when in QEMU: staged update, reboot, failed update falls back, layer survives, reset works); no new key; revisit B after A works. Needs the owner's yes to create the repo `tak0dan/sunshine-atomic`.

## 3. `~/signing.txt` permissions
I did not read it. Its mode must be 600 and the owner only. Command for the owner: `chmod 600 ~/signing.txt; ls -l ~/signing.txt`. Recommendation: move its contents into a password manager and delete the file.

## 4. Global git email
Commits in this sweep were made as `tak0dan <200241398+tak0dan@users.noreply.github.com>` through per-repo config. The global `~/.gitconfig` is a host change and was not touched.
- A: set it globally: `git config --global user.email 200241398+tak0dan@users.noreply.github.com`.
- B: keep per-repo config (a different email can then leak in new repos).
Recommendation: A, plus GitHub setting "Block command line pushes that expose my email".

## 5. TOOM licence (Temple conversion)
Open: the licence limits of the TOOM game files. Options: A: ship without TOOM (the conversion's own code only). B: ship a fetcher that downloads TOOM at the user's request from its author's site (no redistribution). C: ask the author for permission.
Recommendation: B, with A as the default in the ISO.

## 6. Windows VM tests (task 11)
`~/Projects/winvm` is untouchable for agents and there is no clean snapshot. Options: A: the owner makes one clean Windows 10 and one 11 snapshot, then an agent runs the store `.exe` install tests on copies; B: owner runs the checklist by hand (store installer, updater, the "1 in 3" failure; never send keys during a Windows boot).
Recommendation: A, copies of the snapshot only, one VM at a time.

## 7. Package naming policy deviations (task 13)
`sunshine-fastfetch` replaces upstream `fastfetch` under a Sunshine name (policy: real name, lower pkgver). It is the only Sunshine package that takes over an upstream name (enforced by `test/test_packaging_policy.py`).
- A: rename to `fastfetch` with pkgver lower than Arch's (2.72.0 now, so `2.72.0` pkgrel `0.1`), so the first update replaces it with upstream; the Sunshine logo aliases then need the wrapper to ship separately as `sunshine-fastfetch-config` (a Sunshine-only package, no conflict).
- B: keep as is, accept the deviation (upstream updates are held back until the owner bumps it).
Recommendation: A. Affects the ISO package list, the starmap and the SAUR, so it needs a signed release; I did not change it.
The three `illogical-impulse-*` copies in `pkgs/` are not built by the ISO (end-4's recipes are used); recommend deleting them from `pkgs/` (owner: say yes) so there is one source.

## 8. Old-key (`repo` channel, key 2FEC...A4B6BE) transition (task 12)
Installed systems that trust only the oldest key can only be moved by `scripts/publish-transition.sh` run on the machine that holds that key. Option A: owner runs it (steps in research/430-todo-sweep.md, section 12). Option B: declare those systems unsupported, tell them to reinstall or run `sunshine-update --repair-current-repo-trust` after a manual `repo-keys` install. Recommendation: B unless real users exist on the oldest channel; the 2026-C to 2026-D path is verified.

## 9. Repository hygiene items (task 15, owner-only)
GitHub Support cache purge text, the third-party fork with old history, `Cyberpunk.jpg` source, Arch "A" resemblance of the logo, deleting `lotus-game` and `lotus-game-private-archive` on GitHub, tracked duplicates (`overlay/system` vs `profile/airootfs` are already untracked copies; remaining: built packages and screenshots in git).
Recommendation: do the GitHub deletions and the support request now (10 minutes); replace `Cyberpunk.jpg` with an own image; the logo needs a one-line legal opinion or a small redesign.
