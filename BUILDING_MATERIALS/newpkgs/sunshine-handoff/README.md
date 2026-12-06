# sunshine-handoff

Sunshine packages yield to mainstream ones (migration design, section 6.4). `data/package-map.toml` is the one list of Sunshine-supplied
components and their repository or AUR counterparts. When a counterpart is installed, `sunshine-handoff` sets Sunshine's unpackaged copies
aside (they would shadow the real package), records it in `/var/lib/sunshine/handoff.json`, and `sunshine-toolsync` refuses to write those
paths. Removing the mainstream package brings Sunshine's copy back. Only unpackaged files below `/usr/local` are ever moved, and nothing
changes when the package database cannot be read. A pacman hook runs `apply` after each transaction.

`sunshine-handoff status | apply | skip-paths`.

## Preinstalled packages are one-time copies (`sunshine-sources`)

Packages the image ships ready-built (so installing works offline) are listed in `/usr/share/sunshine/preinstalled.toml`, written when the
image is built. With the internet, during installation or otherwise at the first update, each is installed again from its real source, never
from `[sunshine]`. For the exact same package name, the newest acceptable version across the official repositories, Chaotic-AUR, and the
AUR wins; equal versions prefer the official repository, then Chaotic-AUR, then the AUR. Differently named variants still follow source and
variant preferences, and the trusted git fallback is used only when no acceptable package candidate exists.

`lib/sunshine-handoff/variants.py` chooses the replacement and `pkgquery.py` feeds it from pacman's sync databases and the AUR RPC.
Outside the official repositories a candidate must provide the exact base name (or have the installed name) and name a known upstream URL:
the installed package's URL, or `url_aliases` (detected from the build recipes by the image build). A source that cannot be read blocks
every weaker source. A differently named variant replaces the installed package only when it declares a conflict with it and the swap
would remove nothing else. A same-name AUR package is built automatically as the upstream counterpart for that package. A differently
named AUR variant still needs an approved recipe commit before it is built. Sunshine-only packages such as `sunshine-base` are not in the preinstalled handoff list,
so this mechanism leaves their update policy with Sunshine's own release channel.

**URL and `provides` are written by the uploader and prove nothing about what is built.** Same-name AUR recipes for packages on the
image's preinstalled list update automatically; builds run as an ordinary user and the built package name is checked before installation.
Differently named AUR replacements require recipe review, interactively in a terminal or with `sunshine-sources review NAME` and
`--approve COMMIT`. Approval is per commit, so every recipe change is reviewed again. Git repositories from the image's own list need no approval.

Builds run as an ordinary user (only dependencies and the finished package are installed as root); nothing is ever downgraded; a package
that cannot be fetched or built stays as it is and is retried at the next update. Names the `[sunshine]` repository also carries are held
with `IgnorePkg`. `sunshine-sources update` (run by `sunshine-update`) updates handed-over packages from their sources.

Optional administrator choices, `/etc/sunshine/sources.toml`: `[defaults]` and `[package.NAME]` with `preferred`, `pinned`, `excluded`,
`allow_prerelease`, `url_aliases`.

`sunshine-sources status | plan [--explain] | review | apply | update`. Tests: `tests/run.sh`.
