#!/usr/bin/env bash
# Publishes the Sunshine themes and visual configs to the assets repository (default tak0dan/sunshineos-assets), which the
# "Restore visuals" button / sunshine-restore-visuals pulls from. The source of truth stays in this checkout (overlay/); this only mirrors it.
#   tools/publish-assets.sh            sync and push (creates the repository on first use)
#   DRY=1 tools/publish-assets.sh      only show what would change
#   SUNSHINE_ASSETS_DIR=/path/to/clone  update a clean local clone without pushing
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=${SUNSHINE_ASSETS_REPO:-tak0dan/sunshineos-assets}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
K=overlay/skel/.config
# The Sunshine Plasma layout, widgets, and colours live in the sunshine-plasma-theme sources;
# the overlay no longer has them. Publishing takes them from there, so the repository cannot keep an older copy.
THEME=${SUNSHINE_THEME_SRC:-$HOME/sunshineos-build/newpkgs/sunshine-plasma-theme}/usr/share
[ -f "$THEME/plasma/look-and-feel/com.sunshineos.sunshine/contents/splash/Splash.qml" ] || { echo "theme sources not found (SUNSHINE_THEME_SRC): $THEME" >&2; exit 1; }
mkdir -p "$T/stage/share/plasma" "$T/stage/share/color-schemes" "$T/stage/config"
# Do not carry host ACL/xattr metadata into the public source tree. Build files can inherit
# unmappable ACL entries (for example uid 4294967295) that cp -a cannot set on the staging FS.
cp -R "$THEME/plasma/look-and-feel" "$THEME/plasma/plasmoids" "$T/stage/share/plasma/"
cp -R "$THEME/color-schemes/." "$T/stage/share/color-schemes/"
for f in kwinrc kdeglobals plasmarc ksplashrc kglobalshortcutsrc katerc darklyrc dolphinrc gtk-3.0 gtk-4.0 kando kate kitty konsole; do [ -e "$K/$f" ] && cp -R "$K/$f" "$T/stage/config/"; done
# Component profiles are also fetched by restore-visuals on installed systems. Keep
# the published copy aligned with the profiles shipped in the live/install image.
if [ -d overlay/system/usr/share/sunshine/visuals/profiles ]; then
  cp -R overlay/system/usr/share/sunshine/visuals/profiles "$T/stage/"
fi
cp docs/previews/sunshine-theme/menu.png docs/previews/sunshine-theme/topbar.png docs/previews/sunshine-theme/splash.png "$T/stage/" 2>/dev/null || true
cat > "$T/stage/README.md" <<'MD'
# Sunshine OS assets

Sunshine OS visuals: the application-menu icon, Plasma layout and widgets, color scheme, splash, and default configs. Plasma controls and window frames use native Breeze.

    share/   goes to ~/.local/share/   (Sunshine Plasma layout, widgets, and color-schemes; native Breeze controls remain in use)
    config/  goes to ~/.config/        (kwinrc, kdeglobals, plasmarc, ksplashrc, kglobalshortcutsrc, gtk-3.0, gtk-4.0, kando, ...)

`profiles/` contains per-component profiles for GNOME, Xfce, COSMIC and Sway. `sunshine-restore-visuals` (the "Restore visuals" button in Sunshine Welcome)
pulls these profiles and the shared theme/config files from this repository, then applies profiles only for components installed on the system. Offline it
applies the profiles already installed in `/usr/share/sunshine/visuals/profiles`. This repository is generated from the Sunshine OS sources
(`tools/publish-assets.sh`); change things there.
The Sunshine Global Theme includes the current nine-ray splash and Plasma layout while retaining Breeze controls and window frames. After installation, choose **Restore visuals** in Sunshine Welcome or run
`sunshine-restore-visuals`; offline, it reapplies the installed theme and configuration.

## Licences

Code, configuration and theme SVGs: GPL-3.0-or-later ([LICENSE](LICENSE); the Plasma theme carries its own `NOTICE`). Other images (logo art, splash sheets,
screenshots): [SunshineOS Image License](IMAGES-LICENSE);
copies already released under another licence keep it. Third-party material keeps its owners' notices: the Kvantum style follows
Win11OS-kde by yeyushengfan258 and work by Vince Liuice (GPL-3.0); icons: Fluent icon theme by vinceliuice (GPL-3.0).

![menu](menu.png)
![Sunshine OS Plasma splash preview](splash.png)
MD
# the licence texts travel with the files (the image licence asks for it)
cp LICENSE "$T/stage/LICENSE"; cp branding/IMAGES-LICENSE "$T/stage/IMAGES-LICENSE"
tools/check-retired-splash.sh "$T/stage" || { echo "refusing to publish retired splash files" >&2; exit 1; }
if [ -n "${DRY:-}" ]; then
  find "$T/stage" -type f | sed "s#$T/stage/##" | awk 'NR <= 20 { print }'
  if [ -d "$T/stage/profiles" ]; then
    echo "component profiles: $(find "$T/stage/profiles" -type f | wc -l) files"
    find "$T/stage/profiles" -type f | sed "s#$T/stage/##"
  else
    echo "component profiles: missing"
  fi
  echo "... $(find "$T/stage" -type f | wc -l) total files"; exit 0
fi
if [ -n "${SUNSHINE_ASSETS_DIR:-}" ]; then
  REPO_DIR=$(cd "$SUNSHINE_ASSETS_DIR" && pwd)
  [ "$(git -C "$REPO_DIR" rev-parse --show-toplevel)" = "$REPO_DIR" ] || { echo "SUNSHINE_ASSETS_DIR must be a Git repository root" >&2; exit 1; }
  [ "$(git -C "$REPO_DIR" branch --show-current)" = main ] || { echo "local assets clone must be on main" >&2; exit 1; }
  [ -z "$(git -C "$REPO_DIR" status --porcelain)" ] || { echo "local assets clone has uncommitted changes; refusing to replace files" >&2; exit 1; }
else
  gh repo view "$REPO" >/dev/null 2>&1 || gh repo create "$REPO" --public --description "Themes, widgets and visual configs of Sunshine OS" >/dev/null
  git clone -q "https://github.com/$REPO.git" "$T/repo"
  git -C "$T/repo" checkout -q -B main 2>/dev/null || true
  REPO_DIR="$T/repo"
fi
find "$REPO_DIR" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
cp -R "$T/stage/." "$REPO_DIR/"
cd "$REPO_DIR"; git add -A
if git diff --cached --quiet; then echo "assets: nothing changed"; exit 0; fi
git -c user.name="$(git -C "$OLDPWD" config user.name)" -c user.email="$(git -C "$OLDPWD" config user.email)" commit -q -m "Sync from Sunshine OS $(git -C "$OLDPWD" rev-parse --short HEAD)"
if [ -n "${SUNSHINE_ASSETS_DIR:-}" ]; then echo "assets: updated local clone; not pushed"; exit 0; fi
git push -q origin HEAD:main && echo "assets: pushed to $REPO"
