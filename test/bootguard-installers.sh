#!/usr/bin/env bash
# The boot guard step of both installers (Calamares and text), run for real against fake roots:
# the real Calamares command, helper, installer lines and sunshine-bootguard. No root, no block devices.
cd "$(dirname "$0")/.." || exit 1
REPO=$PWD; pass=0; fail=0
ALL=$(mktemp -d); trap 'rm -rf "$ALL"' EXIT
check() { local n=$1; shift; if "$@"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n (status $rc)"; sed 's/^/    /' "$W/out"; fi; }

new() { # uefi|bios btrfs|ext4
  W=$(mktemp -d -p "$ALL"); R=$W/root
  mkdir -p "$W/bin" "$R/usr/local/bin" "$R/boot/efi" "$R/boot/grub" "$R/etc" "$R/root"
  [ "$1" = bios ] || mkdir -p "$R/sys/firmware/efi"
  cp overlay/system/usr/local/bin/sunshine-bootguard "$R/usr/local/bin/"
  cat > "$W/bin/findmnt" <<S
#!/bin/sh
case "\$*" in
  "-no FSTYPE /") echo $2 ;;
  "-no FSROOT /") if [ $2 = btrfs ]; then echo /@; else echo /; fi ;;
  *"--target $R/boot") echo $R ;;
  "-no FSTYPE $R/boot/efi") echo vfat ;;
  *) echo 1111 ;;
esac
S
  # chroot: run the same program inside the fake root
  cat > "$W/bin/chroot" <<'S'
#!/bin/bash
r=$1; shift; export SUNSHINE_ROOT=$r
case "$1 ${2-}" in
  "/bin/bash -c") exec bash -c "${3//\/usr\//$r/usr/}" ;;
  "/bin/bash "*) exec bash <(sed "s|/usr/|$r/usr/|g" "$r$2") ;;
  *) p=$r$1; shift; exec "$p" "$@" ;;
esac
S
  printf '#!/bin/sh\nexit 0\n' > "$W/bin/systemctl"; cp "$W/bin/systemctl" "$W/bin/grub-script-check"
  printf '#!/bin/sh\n[ ! -e %s/mkfail ] || exit 1\nprintf "function sunshine_count\\nmenuentry x\\n" > "$2"\n' "$W" > "$W/bin/grub-mkconfig"
  chmod +x "$W/bin/"*
}

calamares() { # the command of shellprocess-bootguard.conf, as Calamares runs it (dontChroot); non-zero aborts the installation
  local cmd
  cmd=$(sed -n 's/^ *- command: "\(.*\)"$/\1/p' profile/airootfs/etc/calamares/modules/shellprocess-bootguard.conf)
  cmd=${cmd//'${ROOT}'/$R}; cmd=${cmd//\/usr\/local\/bin/$REPO/profile/airootfs/usr/local/bin}
  PATH=$W/bin:$PATH SUNSHINE_FLAVOR_FILE=$W/no-flavor bash -c "$cmd" > "$W/out" 2>&1; rc=$?
}
text() { # every boot guard line of sunshine-install, then the chroot script if those lines wrote one
  { echo "MNT=$R"; awk '!/^ *#/ && (/sunshine-bootguard/ || more) { print; more = /\|\|$/ }' profile/airootfs/usr/local/bin/sunshine-install   # with continuation lines
    echo '[ ! -s "$MNT/root/.sunshine-chroot.sh" ] || chroot "$MNT" /bin/bash /root/.sunshine-chroot.sh >/dev/null 2>&1'; } > "$W/step.sh"   # sun_run shows nothing of a successful step
  PATH=$W/bin:$PATH bash "$W/step.sh" > "$W/out" 2>&1; rc=$?
}
on() { [ -x "$R/etc/grub.d/15_sunshine_bootguard" ]; }
said() { grep -qi -- "$1" "$W/out"; }

for layout in "bios btrfs" "bios ext4" "uefi ext4"; do
  new $layout; calamares
  check "Calamares $layout: the installation goes on" [ $rc = 0 ]
  check "Calamares $layout: says why it is skipped" said 'cannot be used here'
  check "Calamares $layout: nothing switched on" eval '! on'
  new $layout; text
  check "text $layout: the installation goes on" [ $rc = 0 ]
  check "text $layout: says why, on screen" said 'cannot be used here'
  check "text $layout: no warning" eval '! said WARNING'
done

new uefi btrfs; calamares; check "Calamares uefi btrfs: switched on" eval '[ $rc = 0 ] && on'
new uefi btrfs; text; check "text uefi btrfs: switched on" eval '[ $rc = 0 ] && on && ! said WARNING'

new uefi btrfs; : > "$W/mkfail"; calamares
check "Calamares: a real failure still fails" [ $rc != 0 ]
check "Calamares: a real failure is reported" said 'could not be'
new uefi btrfs; : > "$W/mkfail"; text
check "text: a real failure does not abort" [ $rc = 0 ]
check "text: a real failure is reported on screen" said 'could not be'
check "text: a real failure warns" said WARNING

echo "bootguard-installers: $pass passed, $fail failed"; [ $fail = 0 ]
