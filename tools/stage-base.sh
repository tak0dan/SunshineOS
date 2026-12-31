#!/usr/bin/env bash
# Stages the source tarballs of sunshine-base and sunshine-update (one tree per package, laid out like the installed files) from this
# checkout: pkgs/sunshine-base/sunshine-base-src.tar.zst and pkgs/sunshine-update/sunshine-update-src.tar.zst (generated, not tracked).
# Scripts that the ISO keeps in /usr/local/bin are installed to /usr/bin, and their references are rewritten. make-iso.sh runs this
# before the packages are built, so sunshine-base and sunshine-update are built with all the other packages and published in [sunshine].
# The converter (sunshine-converge, sunshine-payload-apply, sunshine-sddm-theme) lives in the sunshineos-repo repository:
#   SUNSHINE_REPO_SRC=/path/to/sunshineos-repo   (default ../sunshineos-repo; cloned from GitHub into cache/ when missing)
# usage: tools/sync-overlay.sh && tools/stage-base.sh
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SRC=$ROOT
A=$ROOT/profile/airootfs
REPO_SRC=${SUNSHINE_REPO_SRC:-$ROOT/../sunshineos-repo}
if [ ! -f "$REPO_SRC/overlay/usr/bin/sunshine-converge" ]; then
  REPO_SRC=$ROOT/cache/sunshineos-repo
  rm -rf "$REPO_SRC"; git clone -q --depth 1 https://github.com/tak0dan/sunshineos-repo.git "$REPO_SRC"
fi
[ -f "$A/usr/share/sunshine/repos.toml" ] || { echo "stage-base: run tools/sync-overlay.sh first" >&2; exit 1; }
# File modes are normalised (dirs 755, files 644, or 755 when the owner can execute), owner root: a checkout made with a restrictive
# umask or ACL (770/660) must never reach another machine, where rsync/pacman would apply it to system directories.
normalise() { find "$1" -type d -exec chmod u=rwx,go=rx,g-s {} +; find "$1" -type f -perm -u+x -exec chmod 755 {} +; find "$1" -type f ! -perm -u+x -exec chmod 644 {} +; }
pack() { tar --zstd --owner=0 --group=0 --numeric-owner -C "$1" -cf "$2" .; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
# the package lists a converted system installs (from the ISO's own lists; what is not listed on purpose: kernel, firmware, bootloader, base system)
LISTS=$T/lists; mkdir -p "$LISTS"
strip() { sed 's/#.*//' "$1" | awk 'NF{print $1}'; }
{ echo "# Generated from profile/packages.x86_64 by tools/stage-base.sh."
  # The deferred first-update catalogue is metadata only and never belongs in a converted system's package list.
  sed '/^# --- Deferred first-update package catalogue/,$d' "$ROOT/profile/packages.x86_64" | sed 's/#.*//' | awk 'NF{print $1}' | sed -n '/^plasma-desktop$/,$p' | grep -Ev '^(calamares|archinstall)$' | awk '!s[$0]++'; } > "$LISTS/desktop.txt"
{ echo "# Generated from hyprland/packages.txt by tools/stage-base.sh."
  strip "$ROOT/hyprland/packages.txt" | awk '!s[$0]++'; } > "$LISTS/hyprland.txt"

# ---- sunshine-base
B=$T/base; mkdir -p "$B/usr/bin" "$B/usr/share" "$B/usr/lib/systemd/user" "$B/etc/grub.d"
for s in doctor care-show identity info update-notifier update-run welcome pet pods term prompt session session-notice set-shell \
         cleanup boot-repair grub-sync esp-fallback fix-pacman keyring-ensure hold-explicit hyprland-install plasma-setup nixos-grub eirwen-install crypt-setup repo repos apps webapp update-check update-gui health-gui update-tray news access rescue rescue-boot kernel performance gaming drivers desktops toolsync migrate pacnew fastfetch-default reset-plasma fix support backup state-hook health-scan game-run secureboot diagnose restore-visuals downgrade interventions conflicts theme-wallpapers sessions sources-install flavor-install sddm-theme repair-mode autorotate bootguard factory-reset readonly sanity session-select steam-session xfce-setup visuals visuals-gui end4 reboot-recommended nvidia-initramfs clock update-space services selfheal; do
  [ -f "$A/usr/local/bin/sunshine-$s" ] && install -m755 "$A/usr/local/bin/sunshine-$s" "$B/usr/bin/sunshine-$s" || echo "note: sunshine-$s not in the checkout"
done
mkdir -p "$B/usr/lib/systemd/system" "$B/etc/sunshine"; cp -a "$A"/usr/lib/systemd/system/sunshine-*.service "$A"/usr/lib/systemd/system/sunshine-*.timer "$B/usr/lib/systemd/system/" 2>/dev/null; cp -a "$A"/etc/sunshine/snapshots.conf "$B/etc/sunshine/"
cp -a "$A/etc/sunshine/edition-logo.png" "$B/etc/sunshine/edition-logo.png"
install -Dm644 "$A/etc/modules-load.d/virtualbox-host-dkms.conf" "$B/etc/modules-load.d/virtualbox-host-dkms.conf"   # quiet when the VirtualBox modules are not built (sunshine-vbox-modules.service loads them)
# System-wide behaviour (watchdog, SDDM login theme and session list) is never installed into /etc by the package: it would act on a plain Arch
# system that only has sunshine-base as a dependency. The files are templates under usr/share/sunshine/adopt (the same tree as /); "sunshine-identity apply"
# copies them where they belong on a Sunshine system (the identity hook does it on every sunshine-base update there).
adopt=$B/usr/share/sunshine/adopt
if [ -f "$A/etc/systemd/system.conf.d/50-sunshine-watchdog.conf" ]; then install -Dm644 "$A/etc/systemd/system.conf.d/50-sunshine-watchdog.conf" "$adopt/etc/systemd/system.conf.d/50-sunshine-watchdog.conf"; fi
if [ -d "$A/usr/share/libalpm/hooks" ]; then mkdir -p "$B/usr/share/libalpm/hooks"; cp -a "$A/usr/share/libalpm/hooks/." "$B/usr/share/libalpm/hooks/"; fi
cp -a "$A"/etc/systemd/user/sunshine-update-notifier.* "$B/usr/lib/systemd/user/"
cp -a "$A"/usr/lib/systemd/user/sunshine-diagnose.* "$B/usr/lib/systemd/user/" 2>/dev/null || true
mkdir -p "$B/usr/lib/sunshine"; cp -a "$A/usr/local/lib/sunshine/ui.sh" "$A/usr/local/lib/sunshine/common.sh" "$A/usr/local/lib/sunshine/nvidia.sh" "$A/usr/local/lib/sunshine/initcpio-dropins.sh" "$A/usr/local/lib/sunshine/kernel-dirs.sh" "$A/usr/local/lib/sunshine/update-lib.sh" "$A/usr/local/lib/sunshine/bootstrap.sh" "$A/usr/local/lib/sunshine/hook-run" "$A/usr/local/lib/sunshine/if-sunshine" "$A/usr/local/lib/sunshine/i18n.py" "$B/usr/lib/sunshine/"
cp -a "$A/usr/local/lib/sunshine/ui-style.conf" "$A/usr/local/lib/sunshine/sunshine_ui.py" "$A/usr/local/lib/sunshine/care_ui.py" "$B/usr/lib/sunshine/"   # the look: the style data and its Python reader sit beside ui.sh
cp -a "$A/usr/local/lib/sunshine/repo_order.py" "$B/usr/lib/sunshine/"   # the one place that orders the repositories (sunshine-repo order)
cp -a "$A/usr/local/lib/sunshine/sunshine_news.py" "$A/usr/local/lib/sunshine/sunshine_notices.py" "$A/usr/local/lib/sunshine/update_progress.py" "$B/usr/lib/sunshine/"   # What's new, the update window
cp -a "$A/usr/local/lib/sunshine/care_model.py" "$A/usr/local/lib/sunshine/sunshine_theme.py" "$A/usr/local/lib/sunshine/sunshine_qt.py" "$A/usr/local/lib/sunshine/tools-style-tokens.json" "$B/usr/lib/sunshine/"   # the care windows: model, Qt look, design tokens
install -Dm644 "$A/usr/share/sunshine/pacman-replaces.tsv" "$B/usr/share/sunshine/pacman-replaces.tsv"; install -Dm644 "$A/usr/share/sunshine/interventions.d/README" "$B/usr/share/sunshine/interventions.d/README"
install -Dm644 "$A/usr/share/sunshine/repos.toml" "$B/usr/share/sunshine/repos.toml"   # the optional repositories of sunshine-repos   # the Plasma theme and widgets are the sunshine-plasma-theme package
cp -a "$A/etc/sunshine/tools.conf" "$A/etc/sunshine/repos.conf" "$B/etc/sunshine/" 2>/dev/null || true
# The installed system is assembled from the package tree, not copied from the live root. Keep the system fastfetch default,
# first-user logo link and login-session defaults in sunshine-base along with the tools and assets that consume them.
# /etc/environment is owned by Arch's pam package. Packaging it here causes duplicate ownership and makes pacman -Dk
# report a broken package database on later transactions. The live ISO still receives this file from overlay/system.
for f in etc/xdg/fastfetch/config.jsonc etc/xdg/autostart/sunshine-user-palette.desktop etc/xdg/autostart/sunshine-de-visuals.desktop \
         etc/profile.d/sunshine-fastfetch-logo.sh \
         etc/fish/conf.d/sunshine-fastfetch-logo.fish etc/sddm.conf.d/10-sunshine.conf \
         etc/sddm.conf.d/20-sunshine-sessions.conf etc/firefox/policies/policies.json; do
  [ -f "$A/$f" ] || { echo "sunshine-base: required installed-system file is missing: $f" >&2; exit 1; }
  case $f in etc/sddm.conf.d/*|etc/firefox/*) install -Dm644 "$A/$f" "$adopt/$f";; *) install -Dm644 "$A/$f" "$B/$f";; esac
done
# the palette autostart runs at every login of every user: only on a Sunshine system
sed -i 's#^Exec=#Exec=/usr/local/lib/sunshine/if-sunshine #' "$B/etc/xdg/autostart/sunshine-user-palette.desktop" "$B/etc/xdg/autostart/sunshine-de-visuals.desktop"
skel_logo=$ROOT/overlay/skel/.config/fastfetch/logo/current
[ -L "$skel_logo" ] || { echo "sunshine-base: required fastfetch skeleton link is missing: $skel_logo" >&2; exit 1; }
mkdir -p "$B/etc/skel/.config/fastfetch/logo"
cp -a "$skel_logo" "$B/etc/skel/.config/fastfetch/logo/current"
# sunshine-migration (formerly its own package, folded in like sunshine-modules-cleanup): move between suns, build a custom sun, change the look
MG=$ROOT/pkgs/sunshine-base/migration
install -Dm755 "$MG/bin/sunshine-migration" "$B/usr/bin/sunshine-migration"
install -Dm644 -t "$B/usr/lib/sunshine-migration/sunshine_migration" "$MG"/lib/sunshine_migration/*.py
install -Dm644 "$MG/data/combinations.json" "$B/usr/share/sunshine/migration/combinations.json"
install -Dm755 "$MG/bin/sunshine-compose-gui" "$B/usr/bin/sunshine-compose-gui"   # the compose window (sunshine-migration compose --gui)
install -Dm644 "$MG/data/sunshine-compose.desktop" "$B/usr/share/applications/sunshine-compose.desktop"
install -Dm644 "$MG/README.md" "$B/usr/share/doc/sunshine-base/sunshine-migration.md"
# kernel-modules-hook replacement (formerly the sunshine-modules-cleanup package): keeps the running kernel's modules across updates
MC=$ROOT/pkgs/sunshine-base/modules-cleanup
install -Dm755 "$MC/sunshine-modules-cleanup" "$B/usr/bin/sunshine-modules-cleanup"
install -Dm644 "$MC/10-sunshine-modules-pre.hook" "$B/usr/share/libalpm/hooks/10-sunshine-modules-pre.hook"
install -Dm644 "$MC/10-sunshine-modules-post.hook" "$B/usr/share/libalpm/hooks/10-sunshine-modules-post.hook"
install -Dm644 "$MC/linux-modules-cleanup.service" "$B/usr/lib/systemd/system/linux-modules-cleanup.service"
install -Dm644 "$MC/linux-modules-cleanup.conf" "$B/usr/lib/tmpfiles.d/linux-modules-cleanup.conf"
install -Dm644 "$MC/README.md" "$B/usr/share/doc/sunshine-base/modules-cleanup.md"
install -Dm644 "$MC/LICENSE" "$B/usr/share/licenses/sunshine-base/modules-cleanup.LICENSE"
# keys, pins, channel addresses and the key check are the sunshine-keyring package, never part of sunshine-base
install -m755 "$A/etc/grub.d/42_nixos" "$B/etc/grub.d/42_nixos"
for d in libalpm aurorae color-schemes icons pixmaps plasma sddm wallpapers; do [ -d "$A/usr/share/$d" ] && cp -a "$A/usr/share/$d" "$B/usr/share/"; done
install -m755 "$A/etc/grub.d/09_sunshine_kernelcheck" "$B/etc/grub.d/09_sunshine_kernelcheck"
install -m755 "$A/etc/grub.d/11_sunshine_modes" "$B/etc/grub.d/11_sunshine_modes"
install -m755 "$A/etc/grub.d/90_sunshine_power" "$B/etc/grub.d/90_sunshine_power"
# repair mode: the first console login of the "repair mode" boot entry opens the menu
install -Dm644 "$A/etc/profile.d/sunshine-repair.sh" "$B/etc/profile.d/sunshine-repair.sh"
install -Dm644 "$A/etc/fish/conf.d/sunshine-repair.fish" "$B/etc/fish/conf.d/sunshine-repair.fish"
mkdir -p "$B/usr/share/applications" "$B/usr/share/grub"
cp -a "$A"/usr/share/applications/sunshine-*.desktop "$B/usr/share/applications/"; rm -f "$B/usr/share/applications/sunshine-install.desktop" "$B/usr/share/applications/sunshine-update.desktop"
cp -a "$A/usr/share/grub/themes" "$B/usr/share/grub/"
rsync -a --exclude=/hyprland --exclude=/rescue --exclude=/pkgs --exclude=/preinstalled.toml "$A/usr/share/sunshine/" "$B/usr/share/sunshine/"   # includes apps-setup/, catalogue.toml
# Old profile trees can retain edition text logos after the source overlay drops them.
# PNGs are the edition logos; Sol's text file is the sole Fastfetch text fallback.
for sun in sirius betelgeuse capella polaris canopus; do
  rm -f "$B/usr/share/sunshine/logos/fastfetch/$sun.txt"
done
alias_dir=$B/usr/share/sunshine/fastfetch/logos
install -d "$alias_dir"
for logo in "$ROOT"/pkgs/sunshine-starmap/flavors/*/logo.png; do
  [ -f "$logo" ] || continue
  sun=${logo%/logo.png}; sun=${sun##*/}
  ln -sfn "../../flavors/$sun/logo.png" "$alias_dir/$sun.png"
done
ln -sfn ../sunshine_os.txt "$alias_dir/sunshineos.txt"
ln -sfn ../sunshine_os.txt "$alias_dir/sunshine.txt"
ln -sfn ../sunshine_os.txt "$alias_dir/sunshine_os.txt"
# keyboard-character logos, the remaining pictures and the descriptions, from what sunshineos_suns_logos.json points at
python3 "$ROOT/tools/make-fastfetch-logos.py" "$alias_dir"
test -s "$B/usr/share/sunshine/fastfetch/sunshine_os.txt" || { echo "sunshine-base: installer ASCII logo is missing" >&2; exit 1; }
expected=$(find "$ROOT/pkgs/sunshine-starmap/flavors" -mindepth 2 -maxdepth 2 -type f -name logo.png | wc -l)
actual=$(find "$alias_dir" -maxdepth 1 -type l -name '*.png' | wc -l)
[ "$expected" -gt 0 ] && [ "$actual" -eq "$expected" ] || { echo "sunshine-base: staged $actual Sun PNG aliases; expected $expected" >&2; exit 1; }
mkdir -p "$B/usr/share/sunshine/package-lists"; cp "$LISTS"/*.txt "$B/usr/share/sunshine/package-lists/"
install -m755 "$REPO_SRC"/overlay/usr/bin/sunshine-converge "$REPO_SRC"/overlay/usr/bin/sunshine-payload-apply "$B/usr/bin/"
# The shared wrapper migration runs outside pacman's lock: updater preflight or a
# queued service after the first sunshine-base update, and retries on next boot.
install -Dm755 "$REPO_SRC/overlay/usr/lib/sunshine/migrate-wrappers" "$B/usr/lib/sunshine/migrate-wrappers"
install -Dm755 "$REPO_SRC/overlay/usr/lib/sunshine/pre-update.d/20-migrate-wrappers" "$B/usr/lib/sunshine/pre-update.d/20-migrate-wrappers"
install -Dm644 "$REPO_SRC/overlay/usr/share/libalpm/hooks/96-sunshine-wrappers.hook" "$B/usr/share/libalpm/hooks/96-sunshine-wrappers.hook"
# the wrapper-migration hook comes from sunshineos-repo: it queues work only on a Sunshine system
sed -i 's#^Exec = #Exec = /usr/local/lib/sunshine/if-sunshine #' "$B/usr/share/libalpm/hooks/96-sunshine-wrappers.hook"
install -Dm644 "$REPO_SRC/overlay/usr/lib/systemd/system/sunshine-wrapper-migration.service" "$B/usr/lib/systemd/system/sunshine-wrapper-migration.service"
mkdir -p "$B/usr/lib/systemd/system/multi-user.target.wants"
ln -sf ../sunshine-wrapper-migration.service "$B/usr/lib/systemd/system/multi-user.target.wants/sunshine-wrapper-migration.service"

# the live-only pieces of the hook directory: none today; the rest refers to /usr/local/bin/sunshine-*
grep -rlI '/usr/local/lib/sunshine/' "$B" 2>/dev/null | xargs -r sed -i 's#/usr/local/lib/sunshine/#/usr/lib/sunshine/#g'
grep -rlI '/usr/local/bin/sunshine-' "$B" 2>/dev/null | grep -v '/usr/share/sunshine/sessions/' | xargs -r sed -i 's#/usr/local/bin/sunshine-#/usr/bin/sunshine-#g'
# the Steam Console entry (left out above with the Hyprland one) runs a tool of this package
sed -i 's#/usr/local/bin/sunshine-steam-session#/usr/bin/sunshine-steam-session#' "$B/usr/share/sunshine/sessions/sunshine-steam-console.desktop"
# the Hyprland session wrapper comes with the payload under /usr/local: a rewritten path would drop Hyprland from the login screen
if grep -rqI '/usr/bin/sunshine-hyprland-session' "$B"; then echo "sunshine-base: a reference to the Hyprland session wrapper was rewritten" >&2; grep -rlI '/usr/bin/sunshine-hyprland-session' "$B" >&2; exit 1; fi
# every pacman hook, systemd unit and menu entry in the package must run a Sunshine program that is in the package too: a tool that is
# missing from the list above leaves a hook that fails on every update ("call to execv failed") and is only noticed on installed systems
missing=$(grep -rhoE '^(Exec|ExecStart|ExecStartPre|ExecStartPost|ExecStop)[[:space:]]*=[[:space:]]*[-@!+:]*/usr/(bin|lib)/sunshine[^[:space:]]*' \
            "$B/usr/share/libalpm/hooks" "$B/usr/lib/systemd" "$B/usr/share/applications" 2>/dev/null \
          | sed -E 's/^[^=]*=[[:space:]]*[-@!+:]*//; s/[;"]+$//' | sort -u | while read -r p; do [ -e "$B$p" ] || [ "$p" = /usr/bin/sunshine-update ] || echo "$p"; done)   # sunshine-update ships its own program; sunshine-base depends on it
[ -z "$missing" ] || { echo "sunshine-base: referenced but not packaged (add them to the tool list):" $missing >&2; exit 1; }
# the wallpapers and logos in this package are not under the GPL: their notice travels with them
install -Dm644 "$ROOT/branding/IMAGES-LICENSE" "$B/usr/share/licenses/sunshine-base/IMAGES-LICENSE"
install -Dm644 "$ROOT/docs/third-party/cachy-chroot.BSD-3-Clause.txt" "$B/usr/share/licenses/sunshine-base/cachy-chroot.BSD-3-Clause.txt"   # sunshine-rescue (BSD-3 asks for the notice with the code)
# 0019 reaches installed systems through the tools only: it clears the way for this very package on systems whose updater cannot adopt
# files, and a package that owned it would conflict with its own tools copy.
rm -f "$B/usr/share/sunshine/migrations/0019-release-base-files.sh" "$B/usr/share/sunshine/migrations/0020-tolerate-kept-wrappers.sh"   # 0020 likewise
# framework self-repair (spec sections 5 and 10): hooks and units generated from automation.d, tool dependency lists, the minimal fallback payload
# (what restores everything else), the integrity manifest and its root hash. The payload and manifest are made last, from the final files.
mkdir -p "$B/usr/share/sunshine/tools.d" "$B/usr/share/sunshine/automation.d"; cp "$A"/usr/share/sunshine/tools.d/*.toml "$B/usr/share/sunshine/tools.d/"; cp "$A"/usr/share/sunshine/automation.d/*.toml "$B/usr/share/sunshine/automation.d/"
python3 "$ROOT/tools/gen-automation.py" "$B/usr/share/sunshine/automation.d" "$B"
chmod 755 "$B/usr/lib/sunshine/hook-run"
normalise "$B"
mkdir -p "$B/usr/share/sunshine/fallback"
tar --zstd --owner=0 --group=0 --numeric-owner --mode=u=rwX,go=rX -C "$B" -cf "$B/usr/share/sunshine/fallback/framework.tar.zst" \
  usr/bin/sunshine-selfheal usr/lib/sunshine/bootstrap.sh usr/lib/sunshine/hook-run usr/lib/sunshine/common.sh usr/lib/sunshine/ui.sh
"$ROOT/tools/make-manifest.sh" sunshine-base "$B" "$(sed -n 's/^pkgver=//p' "$ROOT/pkgs/sunshine-base/PKGBUILD")"
"$ROOT/tools/make-manifest.sh" --root "$B"
normalise "$B"; pack "$B" "$ROOT/pkgs/sunshine-base/sunshine-base-src.tar.zst"
echo "sunshine-base source: $(du -h "$ROOT/pkgs/sunshine-base/sunshine-base-src.tar.zst" | cut -f1)"

# ---- sunshine-update: the dedicated update command and the Evolution Engine
# The wrapper and the engine sources live in pkgs/sunshine-update; sunshine-base keeps the update-run helper and notifier.
UPD=$(cd "$ROOT" && tools/apply-components.sh path sunshine-update 2>/dev/null || echo "$ROOT/pkgs/sunshine-update"); case $UPD in /*) ;; *) UPD=$ROOT/$UPD;; esac
U=$T/update; mkdir -p "$U/usr/bin" "$U/usr/lib/sunshine/evolution-engine" "$U/usr/share/applications"
install -m755 "$UPD/sunshine-update" "$U/usr/bin/sunshine-update"
cp -a "$UPD/engine/." "$U/usr/lib/sunshine/evolution-engine/"
cp -a "$UPD/sunshine-update.desktop" "$U/usr/share/applications/"
normalise "$U"; pack "$U" "$ROOT/pkgs/sunshine-update/sunshine-update-src.tar.zst"
echo "sunshine-update source: $(du -h "$ROOT/pkgs/sunshine-update/sunshine-update-src.tar.zst" | cut -f1)"

