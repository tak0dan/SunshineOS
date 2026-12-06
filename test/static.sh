#!/usr/bin/env bash
# Static checks of the sources: no ISO, no VM, a few seconds. Run before every build:   test/static.sh
# Catches the kind of mistakes that reached a release before: a Python tool that crashes on its first line, a shell library function that
# shadows a coreutils command, $variables in a Calamares command, two copies of a tool that drifted apart.
cd "$(dirname "$0")/.."
fail=0; ok() { printf '  ok   %s\n' "$*"; }; bad() { printf '  FAIL %s\n' "$*"; fail=1; }
echo "== shell syntax"
n=0; while IFS= read -r f; do
  head -1 "$f" 2>/dev/null | grep -qE '^#!.*(bash|/sh)' || continue
  n=$((n+1)); bash -n "$f" 2>/tmp/static.err || { bad "$f: $(head -1 /tmp/static.err)"; }
done < <(git ls-files overlay profile/airootfs profile/grub tools test make-iso.sh build.sh build-aur.sh 2>/dev/null | grep -v -E '\.(png|svg|pf2|json|toml|qml|css|conf|cfg|desktop|service|timer|path|hook|tsv|md|txt|xml|ini|colors|kvconfig)$')
ok "$n shell scripts parse"
echo "== mkarchiso permission overrides refer to files in the ISO tree"
missing=$(bash -c 'declare -A file_permissions; source profile/profiledef.sh; for p in "${!file_permissions[@]}"; do [[ -e "profile/airootfs$p" ]] || printf "%s\n" "$p"; done')
[ -z "$missing" ] && ok "all explicit file permissions match staged paths" || bad "stale file_permissions entries: $(printf '%s' "$missing" | tr '\n' ' ')"
out=$(bash test/build-aur-freshness.sh 2>&1) && ok "$out" || bad "AUR archive freshness: $out"
out=$(bash test/build-package-sources.sh 2>&1) && ok "$out" || bad "builder package source classification: $out"
out=$(bash test/build-lto-limit.sh 2>&1) && ok "$out" || bad "builder LTO worker limit: $out"
echo "== Calamares stays within its branded window size on short displays"
grep -q '^windowExpanding: noexpand$' profile/airootfs/etc/calamares/branding/sunshine/branding.desc && ok "Calamares does not grow past its 980x640 window on short displays" || bad "Calamares branding can expand beyond its navigation controls"
cmp -s profile/grub/themes/sunshine/theme.txt overlay/system/usr/share/grub/themes/sunshine/theme.txt && ok "live and installed GRUB theme layouts match" || bad "live and installed GRUB theme layouts have drifted"
python3 -m unittest -q test.test_grub_theme_generator 2>/tmp/static.err && ok "GRUB theme generator matches the scrolling menu and emits its 9-slice frame" || bad "GRUB theme generator: $(tail -10 /tmp/static.err | tr '\n' ' ')"
out=$(bash test/preserve-isos.sh 2>&1) && ok "$out" || bad "previous ISO preservation: $out"
echo "== python tools start (Qt offscreen, 3 s)"
for t in sunshine-welcome sunshine-pet sunshine-pods; do   # sunshine-toolbox is its own package (tested in its repository)
  f=overlay/system/usr/local/bin/$t; [ -f "$f" ] || f=profile/airootfs/usr/local/bin/$t
  out=$(SUNSHINE_I18N="$PWD/overlay/system/usr/share/sunshine/i18n" QT_QPA_PLATFORM=offscreen timeout 3 python3 "$f" 2>&1); rc=$?
  if [ $rc -eq 124 ]; then ok "$t starts"; elif python3 -c 'import PyQt6' 2>/dev/null; then bad "$t exited with $rc: $(printf '%s' "$out" | tail -1)"; else ok "$t skipped (PyQt6 missing)"; fi
done
echo "== the store comes from its package"
copy=$(ls -d {profile/airootfs,overlay/system}/usr/{bin/sunshine-store*,lib/sunshine-store,share/applications/sunshine-store.desktop,share/icons/hicolor/256x256/apps/sunshine-store.png} 2>/dev/null)
[ -z "$copy" ] && ok "the image tree carries no file of the sunshine-store package" || bad "files the sunshine-store package owns: $(echo $copy)"
grep -qx sunshine-store profile/packages.x86_64 && ok "the image installs sunshine-store" || bad "sunshine-store is not in profile/packages.x86_64"
echo "== the Plasma app-menu fix is staged into its package build"
out=$(test/test_plasma_theme_staging.sh 2>&1) && ok "local Plasma layout overlay stages cleanly" || bad "Plasma theme overlay staging: $out"
out=$(bash test/plasma-breeze-defaults.sh 2>&1) && ok "$out" || bad "Plasma native defaults: $out"
out=$(bash test/plasma-native-controls.sh 2>&1) && ok "$out" || bad "Plasma native controls: $out"
grep -q 'patch-menu-launcher.py' pkgs/sunshine-plasma-theme/PKGBUILD && grep -q 'menu-patch.sh' pkgs/sunshine-plasma-theme/PKGBUILD && ok "the package applies and tests only the Sunshine menu launcher fix" || bad "the Plasma package recipe does not apply and test the Sunshine menu launcher fix"
for f in $(git ls-files 'overlay/**/*.py' 'profile/airootfs/**/*.py' 'tools/*.py'); do python3 -m py_compile "$f" 2>/tmp/static.err && ok "$f" || bad "$f: $(tail -1 /tmp/static.err)"; done
echo "== the shell library must not shadow system commands"
shadow=$(bash -c '. overlay/system/usr/local/lib/sunshine/ui.sh; for f in $(declare -F | cut -d" " -f3); do p=$(type -P "$f"); [ -n "$p" ] && echo "$f"; done' 2>/dev/null)
[ -z "$shadow" ] && ok "ui.sh defines no function named like an installed command" || bad "ui.sh shadows: $shadow"
echo "== Sunshine Steam session and official packages"
out=$(bash test/sessions.sh 2>&1) && ok "$out" || bad "session synchronization: $out"
echo "== Calamares commands carry no \$variables of their own"
for f in profile/airootfs/etc/calamares/modules/shellprocess-*.conf; do
  v=$(grep -E '^\s*-\s*command:' "$f" | grep -oE '\$\{?[A-Za-z_][A-Za-z0-9_]*' | grep -v -E '^\$\{?(ROOT|USER)$' | sort -u | tr '\n' ' ')
  [ -z "$v" ] && ok "$(basename "$f")" || bad "$f uses $v (Calamares substitutes these: move the logic into a script)"
done
echo "== the Hyprland install step"
test/hyprland-install.sh >/tmp/static.err 2>&1 && ok "one blocked package keeps the reason in the log and costs a few transactions, not one per package" || bad "hyprland install: $(grep FAIL /tmp/static.err | tr '\n' ' ')"
echo "== Sunshine4 end-4 addon integration"
out=$(test/sunshine4-install.sh 2>&1) && ok "$out" || bad "Sunshine4 target-user setup: $out"
out=$(BUILDING_MATERIALS/newpkgs/sunshine4/tests/run.sh 2>&1) && ok "manager tests: $(tail -3 <<<"$out" | tr '\n' ' ')" || bad "Sunshine4 manager tests: $out"
out=$(bash test/windowmode-source.sh 2>&1) && ok "$out" || bad "Sunshine4 window-mode contract: $out"
out=$(bash test/hyprland-menu.sh 2>&1) && ok "$out" || bad "Hyprland application-menu wiring: $out"
grep -qx sunshine4 hyprland/packages.txt && tools/aur-list.sh | grep -qx sunshine4 && ok "sunshine4 is staged as an offline Hyprland package" || bad "sunshine4 is missing from package staging"
echo "== the installer's app choice"
python3 -m unittest -q test/test_update_inspection_cli.py test/test_app_hook.py 2>/tmp/static.err && ok "sunshine-update forwards health/rescue; sunshine-base migration hook is installed and post-transaction" || bad "update and migration-hook tests: $(tail -10 /tmp/static.err | tr '\n' ' ')"
python3 -W ignore::ResourceWarning -m unittest -q test/test_installer_apps.py test/test_db_password.py test/test_sddm_theme.py test/test_register_base.py test/test_install_secrets.py test/test_preinstalled.py 2>/tmp/static.err && ok "ticked apps reach the first update, unticked ones stay away; the database password stays hidden; the login theme keeps other SDDM settings" || bad "installer tests: $(tail -3 /tmp/static.err | tr '\n' ' ')"
echo "== installed component visual profiles and online asset staging"
out=$(bash test/restore-visuals.sh 2>&1) && ok "$(printf '%s' "$out" | tail -1)" || bad "offline visual profiles: $(printf '%s' "$out" | tr '\n' ' ')"
out=$(bash test/publish-assets-profiles.sh 2>&1) && ok "$out" || bad "published visual profiles: $(printf '%s' "$out" | tr '\n' ' ')"
echo "== system update file conflicts"
out=$(bash test/update-conflicts.sh 2>&1) && ok "$(printf '%s' "$out" | tr '\n' '; ')" || bad "update conflict handling: $(printf '%s' "$out" | tr '\n' ' ')"
echo "== boot menus and repair mode"
python3 -m unittest -q test/test_boot_menus.py 2>/tmp/static.err && ok "live and installed menus, read-only system search on a fake root, NVIDIA load and cleanup" || bad "boot menu tests: $(tail -15 /tmp/static.err)"
echo "== disk swap and hibernation"
python3 -m unittest -q test/test_swap.py 2>/tmp/static.err && ok "sizes from the RAM; fstab, initramfs hooks and resume= on fake roots" || bad "swap tests: $(tail -3 /tmp/static.err | tr '\n' ' ')"
out=$(test/swap-page.sh 2>&1) && ok "$(printf '%s' "$out" | tail -1)" || bad "swap page: $(printf '%s' "$out" | tail -3 | tr '\n' ' ')"
python3 - <<'PY' && ok "settings.conf: the swap job runs after fstab, cleanup and crypt, before initcpio and grubcfg" || bad "settings.conf: swap steps missing or out of order"
import re, sys
text = open("profile/airootfs/etc/calamares/settings.conf").read()
steps = re.findall(r"^\s*- (\S+)\s*$", text.split("- exec:", 1)[1].split("- show:", 1)[0], re.M)
at = steps.index
a = at("sunshineswapjob@apply")
sys.exit(not (at("mount") < at("sunshineswapjob@check") < at("unpackfs") and max(at("fstab"), at("shellprocess@cleanup"), at("shellprocess@crypt")) < a < min(at("initcpio"), at("grubcfg")) and "  - sunshineswap\n" in text))
PY

echo "== terminal animations (ui.sh in a pseudo-terminal)"
python3 -m unittest -q test/test_ui_anim.py test/test_logo_anim.py 2>/tmp/static.err && ok "plain without a terminal, one line at 40 columns, status and Ctrl+C kept, the sun stays whole" || bad "animation tests: $(tail -15 /tmp/static.err)"
echo "== package sources are refreshed online during install, offline at first update"
python3 -m unittest -q test/test_sources_install.py 2>/tmp/static.err && ok "online AUR/git handoff uses the created user; offline installation defers safely" || bad "source handoff install test: $(tail -15 /tmp/static.err)"
python3 -m unittest -q test/test_next_iso.py 2>/tmp/static.err && ok "source handoff step, greeting and build-aur freshness" || bad "next-iso tests: $(tail -15 /tmp/static.err)"
echo "== Calamares order: package sources need the new user account"
python3 - <<'PY' && ok "shellprocess@sources runs after cleanup (live user removed), users and usershell" || bad "settings.conf: shellprocess@sources must run after shellprocess@cleanup, users and shellprocess@usershell"
import re, sys
text = open("profile/airootfs/etc/calamares/settings.conf").read()
steps = re.findall(r"^\s*- (\S+)\s*$", text.split("- exec:", 1)[1].split("- show:", 1)[0], re.M)
at = steps.index
sys.exit(not (steps.count("shellprocess@sources") == 1 and at("shellprocess@cleanup") < at("users") < at("shellprocess@usershell") < at("shellprocess@sources") < at("umount")))
PY
echo "== copies of the same file agree (overlay/system is the source of truth)"
d=0; while IFS= read -r f; do [ -e "profile/airootfs/$f" ] && ! cmp -s "overlay/system/$f" "profile/airootfs/$f" && { bad "drift: $f (run: cp -a overlay/system/. profile/airootfs/)"; d=1; }; done < <(cd overlay/system && find . -type f -not -path '*__pycache__*' | sed 's|^\./||')
[ $d = 0 ] && ok "no drift between overlay/system and profile/airootfs"
echo "== word list"
awk -F'\t' 'NF!=2 {print FILENAME": line "NR" has "NF" fields"; bad=1} END {exit bad}' overlay/system/usr/share/sunshine/i18n/uk.tsv && ok "uk.tsv is two columns" || bad "uk.tsv malformed"
echo "== the live boot does not wait for the keyring"
u=profile/airootfs/etc/systemd/system/pacman-init.service
grep -qx 'DefaultDependencies=no' $u && grep -q '^After=.*time-sync\.target' $u && ok "pacman-init: outside multi-user.target's ordering, still after the clock sync" || bad "$u: needs DefaultDependencies=no (or multi-user.target waits for it) and After=time-sync.target"
echo "== the splash has time to finish on a slow cold start"
t=$(sed -n 's/^TimeoutStartSec=//p' overlay/system/etc/systemd/user/plasma-ksplash.service.d/timeout.conf 2>/dev/null)
[ "${t:-0}" -ge 90 ] && ok "plasma-ksplash start limit is $t s" || bad "plasma-ksplash needs a TimeoutStartSec drop-in of at least 90 s (stock: 40)"
echo "== boot parameters"
for f in profile/grub/grub.cfg profile/grub/loopback.cfg profile/syslinux/archiso_sys-linux.cfg profile/efiboot/loader/entries/01-archiso-linux.conf; do grep -q cow_spacesize "$f" && ok "$f: cow_spacesize" || bad "$f: no cow_spacesize (the live overlay would be 256 MiB)"; done
grep -q "'-processors' '2'.*'-mem' '2G'" profile/profiledef.sh && ok "ISO SquashFS compression is limited to two workers and 2 GiB" || bad "ISO SquashFS compression exceeds the two-worker/2-GiB resource budget"
grep -Fq "\\x27-processors\\x27 \\x272\\x27 \\x27-mem\\x27 \\x271G\\x27" build.sh && ok "release Zstandard override keeps the two-worker/1-GiB cap" || bad "release Zstandard override exceeds the resource budget"
echo
echo "== signing channels (keys, pins and addresses are the sunshine-keyring package; nothing here may carry its own copy)"
: "${SUNSHINE_KEYRING_SRC:=$PWD/../newpkgs/sunshine-keyring}"
: "${SUNSHINE_REPO_SRC:=$PWD/../scratch/repo}"
if [ -x "$SUNSHINE_KEYRING_SRC/tests/run.sh" ] && [ -x "$SUNSHINE_REPO_SRC/scripts/check-channels.sh" ]; then
  out=$("$SUNSHINE_KEYRING_SRC/tests/run.sh" 2>&1) && ok "sunshine-keyring: pins, keyring and trust list agree" || bad "$out"
  out=$(SUNSHINE_KEYRING_SRC="$SUNSHINE_KEYRING_SRC" "$SUNSHINE_REPO_SRC/scripts/check-channels.sh" "$PWD" 2>&1) && ok "$out" || bad "$out"
else bad "sunshine-keyring or sunshineos-repo checkout not found (set SUNSHINE_KEYRING_SRC and SUNSHINE_REPO_SRC)"; fi
[ $fail = 0 ] && echo "static checks passed" || echo "static checks FAILED"
exit $fail
