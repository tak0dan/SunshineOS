# 600 - Integration of the finished branches into main (2026-12-23)

Order merged (each rebased on origin/main, full suite run, fast-forward pushed): teamA/hw, team-d/tools, eirwen-beta, team-c (+ site team-c-site), temple/beta. Conflicts were in `profile/airootfs/.gitignore` (union), `tools/stage-base.sh` (union of tool names and staged files), `profile/packages.x86_64` (union), `pkgs/sunshine-base/PKGBUILD` (pkgrel), `pkgs/sunshine-starmap/tests/test_flavor.py` (Midra available+beta and Temple beta both asserted).

Extra fixes caused by the combination: `test_packaging_policy` lists gentoo-sandbox as an intended takeover of `sandbox`; README (EN/UK) readiness table says Eirwen beta (research/510 evidence).

Suite result on every branch: only the known `test_visuals::...test_manifest_matches_the_shipped_logos_and_the_branding` fails (also on main).

## Versions that need publishing (nothing was published)

| Package | Version | Why |
|---|---|---|
| sunshine-base | 0.9-93 | Team A (Secure Boot, grub-install wrapper, GPU order) + team D tools; one bump above published 0.9-90 |
| sunshine-starmap | 1.1.18-4 | Eirwen beta, Polaris roles, Temple selectable; higher than published 1.1.18-1 |
| sunshine-health | 1.0.0-8 | team D |
| sunshine-edition-polaris | 1.0.0-3 | hardening, only Sunshine dependencies |
| sunshine-edition-canopus | 1.0.0-6 | unchanged by this integration; publish only if 1.0.0-6 is not out yet |
| sunshine-art-midra | 1.0.0-1 | from Midra merge |
| gentoo-sandbox | 2.51-1 | Priorus/Midra stable path |
| portage-unprefixed | 3.0.84-2 | depends on gentoo-sandbox |
| sunshine-portage | 0.3.1-1 | tag v0.3.1 and commit 12e1f94 pushed; PKGBUILD sha256 = ddc349844572ff61b98aa7bd1a8d7bdca2f5bae9198b2b3212e9127592f801f2 (from the GitHub tag tarball) |
| signed tools release | new | `tools/publish-tools.sh` (interventions.d, pacman-replaces.tsv, new tools) |

## Open
* The site repo (pushed fast-forward) still labels Eirwen alpha in `editions.json` / `tools/make-suns.py` and the generated suns pages; regenerate to beta.
* Temple is selectable beta; no package of it is in sunshine-base (stage-base.sh has no sunshine-temple), so base was not bumped for it.
