#!/usr/bin/env bash
# Publishes the Sunshine tools to the tools repository (default tak0dan/sunshine-tools): the files are committed there (bin/, lib/, share/ ...
# laid out as they are installed) and a signed release is made, which `sunshine-toolsync` on every Sunshine OS system pulls from. The release
# address comes from channels.conf of the sunshine-keyring checkout (SUNSHINE_KEYRING_SRC, default ../newpkgs/sunshine-keyring).
#   tools/publish-tools.sh --key-dir DIR --build OUT   build and sign the release assets into OUT; publishes nothing
#   tools/publish-tools.sh --publish OUT               commit + push the repository, replace the release assets with OUT (needs no key)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
: "${SUNSHINE_KEYRING_SRC:=$ROOT/../newpkgs/sunshine-keyring}"
[ -f "$SUNSHINE_KEYRING_SRC/release/lib.sh" ] || { echo "error: no sunshine-keyring checkout at $SUNSHINE_KEYRING_SRC (set SUNSHINE_KEYRING_SRC)" >&2; exit 1; }
. "$SUNSHINE_KEYRING_SRC/release/lib.sh"
keydir=; mode=; dir=
while [ $# -gt 0 ]; do case $1 in
  --key-dir) keydir=${2:?}; shift;; --build) mode=build; dir=${2:?}; shift;; --publish) mode=publish; dir=${2:?}; shift;;
  *) die "usage: publish-tools.sh --key-dir DIR --build OUT | --publish OUT";; esac; shift; done
[ -n "$mode" ] || die "usage: publish-tools.sh --key-dir DIR --build OUT | --publish OUT"
release_of "$(channel SUNSHINE_TOOLS_URL)"
REPO=$REL_REPO; TAG=$REL_TAG
WORK=${SUNSHINE_TOOLS_CLONE:-$HOME/sunshineos-build/scratch/tools}
S=$(mktemp -d); trap 'rm -rf "$S"' EXIT; mkdir -p "$S/files"
ASSETS=(manifest.json manifest.json.sig sunshine-tools.tar.gz sunshine-tools.tar.gz.sig)
if [ $mode = build ]; then
use_key "$keydir"; require_pinned
VERSION=$(date +%Y.%m.%d).$(git rev-list --count HEAD)
for root in profile/airootfs overlay/system; do
  for sub in usr/local/bin usr/local/lib/sunshine usr/share/sunshine/i18n usr/share/sunshine/migrations usr/share/sunshine/interventions.d usr/share/sunshine/logo-anim usr/share/libalpm/hooks usr/share/applications; do
    [ -d "$root/$sub" ] || continue
    (cd "$root" && find "$sub" -type f \( -path 'usr/local/bin/sunshine-*' -o -path 'usr/local/lib/sunshine/*' -o -path 'usr/share/sunshine/i18n/*' -o -path 'usr/share/sunshine/migrations/*' -o -path 'usr/share/sunshine/interventions.d/*.sh' -o -path 'usr/share/sunshine/logo-anim/*' -o -path 'usr/share/libalpm/hooks/*sunshine-*' -o -path 'usr/share/applications/sunshine-*.desktop' \) ! -name '*.pyc' ! -path '*__pycache__*') | while read -r f; do
      mkdir -p "$S/files/$(dirname "$f")"; cp -p "$root/$f" "$S/files/$f"
    done
  done
  for pl in "$root"/usr/share/plasma/plasmoids/com.sunshineos.*; do
    [ -d "$pl" ] || continue; rel=${pl#"$root"/}; mkdir -p "$S/files/$(dirname "$rel")"; cp -a "$pl" "$S/files/$(dirname "$rel")/"
  done
  for one in catalogue.toml pacman-replaces.tsv; do   # single files of usr/share/sunshine (the table sunshine-conflicts reads travels signed)
    [ -f "$root/usr/share/sunshine/$one" ] && { mkdir -p "$S/files/usr/share/sunshine"; cp -p "$root/usr/share/sunshine/$one" "$S/files/usr/share/sunshine/"; }
  done
done
# This library is sourced by privileged upgrade/update helpers under `set -u`; the live installer may not preserve HOME.
ui_library="$S/files/usr/local/lib/sunshine/ui.sh"
if [ -f "$ui_library" ]; then
  env -u HOME -u XDG_CONFIG_HOME -u SUDO_USER bash -eu -c \
    'source "$1"; [ "$SUN_CONF_USER" = /root/.config/sunshine/tools.conf ]' _ "$ui_library" \
    || die "the staged Sunshine UI library fails when HOME is unset"
fi
# the Global Theme belongs to the sunshine-plasma-theme package. Older tools releases carried its splash, and systems that have not
# updated yet may still sync those paths, so the splash files stay in the release at their old names, with the current art (taken from
# the package sources, never kept as a second copy here). Files a package owns are skipped by sunshine-toolsync.
THEME=${SUNSHINE_THEME_SRC:-$HOME/sunshineos-build/newpkgs/sunshine-plasma-theme}
SPL=usr/share/plasma/look-and-feel/com.sunshineos.sunshine/contents/splash
[ -f "$THEME/$SPL/Splash.qml" ] || { echo "theme sources not found (SUNSHINE_THEME_SRC): $THEME" >&2; exit 1; }
mkdir -p "$S/files/$SPL"; cp -a "$THEME/$SPL/." "$S/files/$SPL/"
tools/check-retired-splash.sh "$S/files" || { echo "refusing to publish retired splash files" >&2; exit 1; }
python3 - "$S" "$VERSION" <<'EOF'
import hashlib, json, os, sys
root, version = sys.argv[1], sys.argv[2]
files = {}
base = os.path.join(root, "files")
for d, _, fs in os.walk(base):
    for f in fs:
        p = os.path.join(d, f); rel = os.path.relpath(p, base)
        if os.path.islink(p): continue
        files[rel] = {"sha256": hashlib.sha256(open(p, "rb").read()).hexdigest(), "mode": "755" if (os.access(p, os.X_OK) or rel.startswith("usr/local/bin/") or rel.startswith("usr/share/sunshine/migrations/")) else "644"}
json.dump({"version": version, "files": files}, open(os.path.join(root, "manifest.json"), "w"), indent=1, sort_keys=True)
print(len(files), "files")
EOF
tar -C "$S/files" --owner=0 --group=0 -czf "$S/sunshine-tools.tar.gz" .
sign_file "$S/manifest.json"; sign_file "$S/sunshine-tools.tar.gz"
for f in manifest.json sunshine-tools.tar.gz; do check_sig "$(public_keyring)" "$KEY" "$S/$f" "$S/$f.sig" || die "the signature of $f does not verify"; done
mkdir -p "$dir"
for f in "${ASSETS[@]}"; do cp "$S/$f" "$dir/$f"; chmod 644 "$dir/$f"; done
echo "version $VERSION: $(du -h "$dir/sunshine-tools.tar.gz" | cut -f1), built and signed in $dir (nothing published)"
exit 0
fi

# ---------------- publish: only what was built and signed before
for f in "${ASSETS[@]}"; do [ -f "$dir/$f" ] || die "$dir/$f is missing"; done
for f in manifest.json sunshine-tools.tar.gz; do
  good=0; for k in $(pinned_keys); do check_sig "$(public_keyring)" "$k" "$dir/$f" "$dir/$f.sig" && good=1; done
  [ $good = 1 ] || die "$dir/$f is not signed by a pinned key"
done
tar -C "$S/files" -xzf "$dir/sunshine-tools.tar.gz"
VERSION=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$dir/manifest.json")

gh repo view "$REPO" >/dev/null 2>&1 || gh repo create "$REPO" --public --description "Tools of Sunshine OS: rescue, doctor, update, gaming, kernel, desktops. Pulled by sunshine-update (sunshine-toolsync)." >/dev/null
if [ ! -d "$WORK/.git" ]; then rm -rf "$WORK"; mkdir -p "$(dirname "$WORK")"; git clone -q "https://github.com/$REPO.git" "$WORK" 2>/dev/null || { mkdir -p "$WORK"; git -C "$WORK" init -q -b main; git -C "$WORK" remote add origin "https://github.com/$REPO.git"; }; fi
git -C "$WORK" fetch -q origin 2>/dev/null && git -C "$WORK" reset -q --hard origin/main   # the clone is a cache: others push to the tools repository
(cd "$WORK" && git ls-files -z | xargs -0 -r rm -f; find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +)
cp -a "$S/files/." "$WORK/"; cp "$dir/manifest.json" "$WORK/manifest.json"
# the four-language README of the tools repository: docs/TOOLS-README[.uk|.es|.fr].md -> README[.uk|.es|.fr].md (the wipe above would delete the translations)
for l in "" .uk .es .fr; do [ -f "docs/TOOLS-README$l.md" ] && cp "docs/TOOLS-README$l.md" "$WORK/README$l.md"; done
(cd "$WORK" && git add -A && { git diff --cached --quiet || git commit -q -m "tools $VERSION" ; } && git push -q -u origin HEAD:main 2>&1 | tail -1)
gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1 || gh release create "$TAG" --repo "$REPO" --title "Sunshine tools ($TAG)" --notes "Signed tool release pulled by sunshine-toolsync. Replaced on every publish." --latest=false
# replaced in place, the manifest last: sunshine-toolsync refuses any mix of old and new and tries again at the next update
gh release upload "$TAG" "$dir/sunshine-tools.tar.gz" "$dir/sunshine-tools.tar.gz.sig" --repo "$REPO" --clobber
gh release upload "$TAG" "$dir/manifest.json.sig" "$dir/manifest.json" --repo "$REPO" --clobber
echo "published $VERSION: https://github.com/$REPO/releases/tag/$TAG"
