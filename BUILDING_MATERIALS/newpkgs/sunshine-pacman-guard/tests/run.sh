#!/usr/bin/env bash
# Behaviour tests with a fake root and fake pacman/grub tools; nothing outside a temp dir is touched.
cd "$(dirname "$0")/.."; G=$PWD/bin/sunshine-pacman-guard; pass=0; fail=0
check() { local n=$1; shift; if "$@" >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; fi; }
new() { W=$(mktemp -d); mkdir -p "$W/bin" "$W/r/proc" "$W/r/sys/firmware/efi" "$W/r/boot/efi/EFI/sunshineos" "$W/r/boot/efi/EFI/BOOT" "$W/r/boot/grub"; : > "$W/log"
  echo 'root=UUID=1 rootflags=subvol=@ rw' > "$W/r/proc/cmdline"; echo OLD > "$W/r/boot/efi/EFI/sunshineos/grubx64.efi"; cp "$W/r/boot/efi/EFI/sunshineos/grubx64.efi" "$W/r/boot/efi/EFI/BOOT/BOOTX64.EFI"
  cat > "$W/bin/pacman" <<S
#!/bin/sh
case "\$1" in -Dk) [ -f $W/broken ] && echo "error: missing 'libx' dependency for 'y'";; -Qtdq) printf 'a\nb\n';; -Qmq) echo c;; esac
S
  printf '#!/bin/sh\necho "grub-install $*" >> %s\n[ -f %s ] && exit 1\nfor a in "$@"; do case $a in --efi-directory=*) d=${a#*=};; --bootloader-id=*) i=${a#*=};; esac; done\necho NEW > "$d/EFI/$i/grubx64.efi"\n' "$W/log" "$W/gfail" > "$W/bin/grub-install"
  printf '#!/bin/sh\necho "grub-mkconfig $*" >> %s\n' "$W/log" > "$W/bin/grub-mkconfig"; printf '#!/bin/sh\ncat %s 2>/dev/null\n' "$W/pacfiles" > "$W/bin/pacdiff"
  printf '#!/bin/sh\n[ -f %s ] && echo "SecureBoot enabled" || echo "SecureBoot disabled"\n' "$W/sb" > "$W/bin/mokutil"; chmod +x "$W/bin/"*; }
run() { SUNSHINE_ROOT=$W/r PATH=$W/bin:$PATH "$G" "$@" >"$W/out" 2>&1; }
efi() { cat "$W/r/boot/efi/EFI/sunshineos/grubx64.efi"; }

new; run snapshot-reject; check "normal boot allowed" [ $? = 0 ]
echo 'root=UUID=1 rootflags=subvol=@/.snapshots/42/snapshot rw' > "$W/r/proc/cmdline"; run snapshot-reject; check "snapshot boot refused" [ $? = 1 ]
SUNSHINE_SNAPSHOT_PACMAN=1 run snapshot-reject; check "expert override" [ $? = 0 ]
new; echo /etc/pacman.conf.pacnew > "$W/pacfiles"; run report; check "lists new pacnew" grep -q '/etc/pacman.conf.pacnew' "$W/out"; check "counts orphans" grep -q '2 orphaned' "$W/out"
run report; check "second run: nothing new" grep -q 'new in this transaction: 0' "$W/out"
: > "$W/broken"; run report; check "broken deps shown, hook still ok" bash -c "grep -q 'Broken dependencies' $W/out"
new; run grub-refresh; check "image refreshed" [ "$(efi)" = NEW ]; check "no nvram writes" grep -q -- '--no-nvram' "$W/log"; check "fallback follows when it was our copy" grep -qx NEW "$W/r/boot/efi/EFI/BOOT/BOOTX64.EFI"
new; echo OTHER > "$W/r/boot/efi/EFI/BOOT/BOOTX64.EFI"; run grub-refresh; check "foreign fallback loader untouched" grep -qx OTHER "$W/r/boot/efi/EFI/BOOT/BOOTX64.EFI"
new; mkdir -p "$W/r/boot/efi/EFI/other"; echo X > "$W/r/boot/efi/EFI/other/grubx64.efi"; run grub-refresh; check "two GRUBs: nothing touched" [ "$(efi)" = OLD ]; check "two GRUBs: no grub-install" bash -c "! grep -q grub-install $W/log"
new; : > "$W/gfail"; run grub-refresh; check "failed install: previous image restored" [ "$(efi)" = OLD ]; check "failed install: non-zero" bash -c "SUNSHINE_ROOT=$W/r PATH=$W/bin:\$PATH $G grub-refresh; [ \$? = 1 ]"
new; : > "$W/sb"; run grub-refresh; check "secure boot: untouched" [ "$(efi)" = OLD ]
new; rm -rf "$W/r/sys/firmware/efi"; run grub-refresh; check "BIOS: only advice" bash -c "[ $(efi) = OLD ] && grep -q 'BIOS mode' $W/out"
new; mkdir -p "$W/r/run/archiso"; run grub-refresh; check "live session: nothing" [ "$(efi)" = OLD ]
echo "passed $pass, failed $fail"; [ $fail = 0 ]
