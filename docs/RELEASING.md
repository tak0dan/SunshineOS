# Releasing Sunshine OS and how the website follows

The ISO is stored on GitHub Releases in parts (GitHub refuses release files of 2 GiB or more). A Cloudflare Worker joins the parts into one download. The website's download button and the Worker read one file, `release.json`, which lists every release with its parts. **Nobody edits `release.json`**: it is generated from the GitHub releases.

```
build ISO ─► tools/release-github.sh ─► GitHub Release (parts + .sha256)
                                              │
        site repo workflow "release-json" (every 15 minutes, and started by the script)
                                              ▼
                 release.json in the site repo  ─►  download button (page)  and  Cloudflare Worker (one file download)
```

## Publishing a release (the normal way)

1. Bump the counter: `VERSION` for Sol (`VERSION.sirius` for Sirius, and so on). The file name follows from it:
   `SunshineOS_<D>.<M>.<months>.<big>.<small>_<Release|Beta|Testing>_<date>.iso` for Sol (`<D>.<M>` and `<months>` come from the local, git-ignored `ANCHOR` file), `SunshineOS-<Edition>_<version>_<channel>_<date>.iso` for other editions.
2. Build the Standard ISO with `ZSTD_LEVEL=15 ./make-iso.sh`. The site also lists Compact (`ZSTD_LEVEL=22`), Performance (`ZSTD_LEVEL=11`) and Alpha (`ZSTD_LEVEL=1`). Publish each with `SUNSHINE_COMPRESSION_PROFILE=standard|compact|performance|alpha`; Alpha defaults to the Testing channel. Give Alpha the same full version as the Standard build with `SUNSHINE_VERSION=<full-release-version>` so the site groups all four together. For a quick trial first, use `FAST=1 ./build.sh` + `test/smoke.sh`.

   **FAST test ISO recipe (zstd 1, about 25 minutes).** `build.sh` alone builds from whatever is already in `profile/` and `repo/`; it does not sync the overlay or the end-4 payload, so a build started on its own can carry stale tools. Prepare first, in this order:
   1. `git pull --ff-only`, `tools/check-sources.sh` (the source gate), and `git status` must show no stray leftovers (`profile/airootfs/usr/local/bin/sunshine-end4` must not exist).
   2. Put the published packages into `repo/` (replace the older files of the same name, with their `.sig`) and copy `sunshine-base`, `sunshine-update` and `sunshine-crypto-profile` with their `.sig` into `profile/airootfs/usr/share/sunshine/pkgs/` (remove the old versions there). `./build-aur.sh` builds only what is missing; if you run it, run `tools/fetch-chaotic.sh` afterwards (after deleting `repo/chaotic-*` if build-aur rebuilt the stale AUR copies), or the image build stops at "chaotic-mirrorlist: signature ... is unknown trust".
   3. `tools/sync-overlay.sh`; `rm -rf profile/airootfs/etc/skel && mkdir -p profile/airootfs/etc/skel && cp -a overlay/skel/. profile/airootfs/etc/skel/`; `tools/apply-components.sh apply`; if `profile/airootfs/usr/share/sunshine/hyprland/root/etc/skel` exists, `cp -a overlay/skel/. ` into it too.
   4. `tools/import-end4.sh` (needed when `hyprland/patches/sunshineos.patch`, `hyprland/packages.txt` or `hyprland/root` is newer than the payload).
   5. `find profile overlay -name __pycache__ -prune -exec rm -rf {} +` (the sync copies compiled Python into `profile/` and appends it to the tracked `profile/airootfs/.gitignore`: `git checkout profile/airootfs/.gitignore`).
   6. `test/static.sh` must pass (no "drift" lines), then `FAST=1 ./build.sh` -> `out/fast/`. Move an earlier ISO you still need out of `out/fast/` first: the build removes `out/fast/*.iso`.
   7. Check it: `test/smoke.sh` (boots a throwaway no-network QEMU), `python -m pytest test/test_offline_install_deps.py`, and look into the image (`unsquashfs -l`) for the Calamares modules and shipped packages.
   `sunshine-base` and `sunshine-update` are built in this step with all the other packages (`tools/stage-base.sh` stages them from the checkout; the converter scripts come from `SUNSHINE_REPO_SRC`, default `../sunshineos-repo`). The suns Betelgeuse, Capella, Polaris and Canopus are not separate ISOs: they are chosen on the installer's star map (see `docs/EDITIONS.md`), so one ISO carries all of them.
3. Check the ISO in a VM (boot, installer, tools) and write the build report in `docs/team/reports/`.
4. Publish each image: `ISO=out/<file>.iso SUNSHINE_COMPRESSION_PROFILE=<profile> tools/release-github.sh` (`SUNSHINE_EDITION=Sirius SUNSHINE_CHANNEL=Testing` for other editions; `DRY=1` only prints what would happen). Release titles and tags record the profile; the site groups the variants by version and date.
5. Done. The script starts the site workflow; the page and the download button show the new release a minute or two later. Without that trigger the scheduled run finds it within 15 minutes.

Which release the button serves: the newest **Sol / Release** (by date, then version). Other editions and channels are reachable with `?edition=Sirius&channel=Testing` on the Worker address. Deleting a GitHub release removes it from the site at the next run.

## Four images from one build (runbook)

Building all four images one after the other repeats the 30+ minutes of pacstrap, customisation and kernel work. Build the system **once** and compress it four times instead:

```sh
export SUNSHINE_SIGNING_HOME=<keyring dir> SUNSHINE_PASSPHRASE_FILE=<path to the passphrase file>   # paths only, never the passphrase itself
./make-iso.sh --profiles standard,compact,performance,alpha          # = PROFILES=... ./build.sh at the end of the normal pipeline
```

- `tools/mkiso-profiles.sh` (run in the builder container by `build.sh` when `PROFILES` is set) does the full `mkarchiso` pass for the cheapest profile (Alpha, zstd 1) in the work volume, then makes one derived work directory per other profile: a copy of the work directory without the airootfs tree (bind-mounted from the original), with the ISO/boot-loader stages reset. `mkarchiso` then skips everything shared and only runs `mksquashfs` + `xorriso`.
- At most `PARALLEL=2` compressions run at once (`nice -n 10`, `mksquashfs -mem 1G -processors SQ_PROCS=6` each); Compact (zstd 22) is started first so it overlaps the others. Do not raise it on a 15 GB host that also runs VMs.
- Output in `out/profiles/`: `sunshineos-<version>-<profile>-x86_64.iso` (volume labels `SUNSHINE_<YYYYMM>` for Standard and `_C`, `_P`, `_A` for Compact, Performance, Alpha), `profiles.tsv` (profile, zstd level, seconds, bytes, label) and `SHA256SUMS`.
- Disk: the work volume (`SUNSHINE_WORK_VOLUME`, default `sunshineos-work`; use a separate one beside other builds) holds one pacstrap tree, 15-20 GB, emptied at the end unless `KEEP_WORK=1`; each ISO is 3-5 GB. Keep `/home` above 50 GB free.
- The source gate (`tools/check-sources.sh`) still applies: publish packages that are newer than the repository first. `SUNSHINE_SKIP_SOURCE_CHECK=1` is for dry runs only.
- Publish each image (`DRY=1` prints the plan without copying the 4 GB file, the notes and the part list):

```sh
for p in standard compact performance alpha; do
  ISO=out/profiles/sunshineos-<version>-$p-x86_64.iso SUNSHINE_COMPRESSION_PROFILE=$p SUNSHINE_ANCHOR=2026-04-13 \
    SUNSHINE_VERSION=<same full version for all four> tools/release-github.sh
done
```

  `tools/release-notes.py` writes the notes per profile: VM-tested only, Secure Boot preview, and the stability of every sun read from `pkgs/sunshine-starmap/flavors/*.json`. Package signing happens in `make-iso.sh` step 4 (the three installer packages); the ISOs themselves are published with a `.sha256` file.

## What the site repository does

- `tools/gen-release-json.py` reads the releases of `tak0dan/SunshineOS` through the GitHub API, takes the parts (`*.iso.partN`) with their sizes and the checksum from `*.iso.sha256`, and writes `release.json` in the format the page and the Worker expect.
- `.github/workflows/release-json.yml` runs it every 15 minutes, on demand (`gh workflow run release-json.yml --repo tak0dan/sunshineos-site`) and on a `sunshine-release` dispatch, and commits the file when it changed. GitHub Pages then publishes it.
- Why not let every visitor's browser ask GitHub directly: the API allows only 60 requests an hour per address without a token, so the list is generated once, with the workflow's own token.

## Declaring an ISO by hand (no GitHub Release needed)

An ISO hosted anywhere can be listed by adding it to `releases/declared.json` in the site repository:

```json
{
  "releases": [
    {
      "file": "SunshineOS_13.4.7.1.7_Release_2026-12-01.iso",
      "parts": ["https://example.org/iso/SunshineOS_13.4.7.1.7_Release_2026-12-01.iso.part1",
                "https://example.org/iso/SunshineOS_13.4.7.1.7_Release_2026-12-01.iso.part2"],
      "sha256": "<64 hex digits>",
      "link": "https://example.org/release-page"
    }
  ]
}
```

- `file` (required) must follow the naming scheme above; edition, channel, version and date are read from it.
- `parts` (required) are `https` URLs in the order they must be joined; a single URL is fine when the ISO is one file. Sizes are read from the hosts (`Content-Length`), so the hosts must answer HEAD requests and allow range requests for resumable downloads.
- `sha256` or `sha256_url` (a file whose first word is the checksum) is optional but recommended; the page shows it.
- `link` (optional) is the page the "All files" link opens. Without it, declared entries have no such link.
- The same rules apply as for the others: the newest Sol / Release wins the button. A declared entry whose `file` equals the name of a GitHub release is ignored in favour of the release. An entry that cannot be read (wrong name, unreachable host) is skipped with a warning in the workflow log and never breaks the others.
- To publish: edit the file in the site repository (it is a normal commit), then wait for the next run or start it: `gh workflow run release-json.yml --repo tak0dan/sunshineos-site`.

## Checking that the page is right

```sh
curl -s https://tak0dan.github.io/sunshineos-site/release.json | python3 -m json.tool | head -30      # newest entry first
curl -sI https://sunshineos-download.sunshineos.workers.dev/ | grep -iE 'content-(length|disposition)'  # file name and size of the download
google-chrome-stable --headless=new --virtual-time-budget=12000 --dump-dom https://tak0dan.github.io/sunshineos-site/ | grep -E 'dlbtntext|dlinfo'
```

`content-length` must equal the size of the ISO file; the button text shows the version and size; the SHA-256 on the page must match `sha256sum` of the ISO.

## When something is wrong

| Symptom | Cause and fix |
|---|---|
| Page still shows the old release | The workflow has not run yet or failed: open the Actions tab of the site repository (`release-json`), or run it by hand. GitHub Pages can take a minute to publish. |
| `release.json` lacks the release | The release has no `*.iso.partN` assets, or the name does not match the scheme (the workflow log lists skipped entries). |
| Download starts but is cut off | The Worker streams the parts from GitHub; look at the Worker log in Cloudflare. Part sizes in `release.json` must be exact (they are read from the real files). |
| API rate limit in a local run of the generator | Set `GITHUB_TOKEN` (for example `GITHUB_TOKEN=$(gh auth token)`); the workflow always has one. |

The Worker (`worker/iso-download.js`) is deployed by hand in the Cloudflare dashboard. Deploy it when its code changes: the site’s in-page downloader uses the `compression` and `part` query parameters to stream each part into a local file. The primary button continues to use the Worker’s combined ISO stream.

## Package repositories (the Sunshine repository family)

Design: [REPOSITORIES.md](REPOSITORIES.md). The converter repository (`sunshineos-repo`) builds every member into an empty directory and verifies each signature with the public key alone; **building never publishes**. Needs a checkout of `sunshine-keyring` (`SUNSHINE_KEYRING_SRC`) and the private key directory.

| Member | Build | Publish (by hand, after review) |
|---|---|---|
| `sunshine-repo` (Arch, `repo-2026d` + `tools-2026d`) | `scripts/release-channels.sh --key-dir K --src SUNSHINEOS --out OUT` | `scripts/publish.sh OUT/repo-2026d`, `tools/publish-tools.sh --publish OUT/tools-2026d` (unchanged) |
| `sunshine-repo-gentoo` | `scripts/release-channels.sh --repo gentoo --key-dir K --out OUT` | commit `OUT/repo-gentoo-2026d/sunshine-gentoo` into `tak0dan/sunshine-repo-gentoo` with a **signed** commit, signed tag `repo-gentoo-2026d`, attach the tarball and its `.sig`; run `ebuild ... manifest` for each package first (the Manifest needs the distfile, so it is made at release time, not stored in the template) |
| `sunshine-repo-nix` | `scripts/release-channels.sh --repo nix --key-dir K --out OUT` | same, repository `tak0dan/sunshine-repo-nix`, tag `repo-nix-2026d` |
| `sunshine-repo-testing` | `scripts/release-channels.sh --repo testing --key-dir K --out OUT [--packages ALPHA_PKGS --stable-packages STABLE_PKGS]` | one repository `tak0dan/sunshine-repo-testing`: commit the tree `OUT/repo-testing-2026d/sunshine-testing` (portage overlay and flake in one root), and upload every other file of `OUT/repo-testing-2026d` to its release `repo-testing-2026d` (that release is the pacman `[sunshine-testing]` repository) |

**What "testing" means.** Alpha packages (new Blood or CursedC ports `<tool>-blood` / `<tool>-cursedc` not yet promoted, experiments; the published `*-cursedc` ports are already in stable `[sunshine]`): the build refuses a package whose description does not start with `[alpha]`, or whose name or files collide with a stable package. Nothing enables it by default; users opt in with `sudo sunshine-repo testing enable`. It is never in an ISO package list, a mirrorlist or a flavor file. With no packages the build still produces a valid, signed, empty repository, so `enable` works before the first alpha package exists. To promote a package: publish it in the stable repository, then build the next testing release without it.

The existing gate keeps working: `tools/check-sources.sh` compares only against `[sunshine]`, a testing-only name is unknown to it, and `scripts/check-channels.sh` additionally checks that the `testing` entry of `repos.toml` names a pinned key and that a testing address can be derived from `channels.conf`.

**What was validated (2026-12-29, containers deleted afterwards).** Gentoo stage3 container: `ebuild ... manifest` fetched the real distfile and wrote the `DIST` line (24497 bytes, same sha256 as the PKGBUILD); `egencache --update` generated the metadata cache for `sunshine-gentoo` (both ebuilds) and `sunshine-testing`; `emerge --pretend` resolves the package and masks it by `~amd64`, so a system needs `app-admin/sunshine-tools-gentoo ~amd64` in `package.accept_keywords` (the ebuilds are not stable-keyworded). The signed-commit sync (`sync-git-verify-commit-signature`) was **not** exercised (no git repository exists yet); the option is present in portage's git sync module. Nix container: all files parse and `nix flake show` evaluates the flake and builds the package list (`sunshine-tools-nixos-0.1.1`); no build, no cache, not run on Eirwen.
