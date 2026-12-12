#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
R=$T/root
mkdir -p "$R/usr/local/bin" "$T/bin"
cat > "$R/usr/local/bin/sunshine-bootguard" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$SUNSHINE_ROOT/bootguard.calls"
SH
chmod +x "$R/usr/local/bin/sunshine-bootguard"
SUNSHINE_ROOT=$R bash overlay/system/usr/share/sunshine/migrations/0015-selfrepair-bootguard.sh
grep -qx enable "$R/bootguard.calls"
grep -q '^Type=Package$' overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook
grep -qx 'Operation=Install' overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook
grep -qx 'Operation=Upgrade' overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook
grep -q '^Target=\*$' overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook
grep -q '^When=PreTransaction$' overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook
grep -q '^Exec=/usr/local/bin/sunshine-bootguard arm$' overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook
grep -q '"$A/usr/share/libalpm/hooks"' tools/stage-base.sh
sed -n '/  - bootloader/{n;p;}' profile/airootfs/etc/calamares/settings.conf | grep -q 'shellprocess@bootguard'
grep -q 'g=/usr/local/bin/sunshine-bootguard; \[ -x \$g \] || g=/usr/bin/sunshine-bootguard' profile/airootfs/etc/calamares/modules/shellprocess-bootguard.conf
grep -q 'grub-install --target=x86_64-efi' overlay/system/usr/local/bin/sunshine-bootguard
grep -q 'grub-mkconfig -o /boot/grub/grub.cfg' overlay/system/usr/local/bin/sunshine-bootguard
grep -q 'g=/usr/local/bin/sunshine-bootguard; \[ -x \$g \] || g=/usr/bin/sunshine-bootguard' profile/airootfs/usr/local/bin/sunshine-install
printf 'selfrepair stage 2: migration, pacman hook packaging, and rollback bootloader refresh passed\n'
