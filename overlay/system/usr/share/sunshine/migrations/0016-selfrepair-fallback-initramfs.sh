#!/usr/bin/env bash
set -u
R=${SUNSHINE_ROOT:-}
PRESET=$R/etc/mkinitcpio.d/linux.preset
[ -f "$PRESET" ] || exit 0
sed -i \
  -e "s/^PRESETS=.*/PRESETS=('default' 'fallback')/" \
  -e 's|^fallback_image=.*|fallback_image="/boot/initramfs-linux-fallback.img"|' \
  -e "s|^fallback_options=.*|fallback_options='-S autodetect'|" "$PRESET"
grep -q "^fallback_image=" "$PRESET" || echo 'fallback_image="/boot/initramfs-linux-fallback.img"' >> "$PRESET"
grep -q "^fallback_options=" "$PRESET" || echo "fallback_options='-S autodetect'" >> "$PRESET"
free_kb=$(df -Pk "$R/boot" 2>/dev/null | awk 'NR==2 {print $4}')
if [ "${free_kb:-0}" -lt 150000 ]; then
  echo "Sunshine OS: fallback initramfs is configured but was not generated; /boot has less than 150 MB free."
  exit 0
fi
if command -v mkinitcpio >/dev/null 2>&1 && mkinitcpio -P; then
  if command -v grub-mkconfig >/dev/null 2>&1 && [ -d "$R/boot/grub" ]; then
    grub-mkconfig -o "$R/boot/grub/grub.cfg"
  fi
else
  echo "Sunshine OS: fallback initramfs could not be generated; the preset will retry on a kernel update."
fi
