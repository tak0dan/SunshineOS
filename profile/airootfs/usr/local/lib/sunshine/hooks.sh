# shellcheck shell=bash
# The initramfs HOOKS (and FILES) of an installed system, shared by the text installer and sunshine-post-install.
#   sunshine_hooks ROOT [encrypt] [udev|systemd]
#   sunshine_initramfs_files ROOT FILE...
# They edit the REAL config, ROOT/etc/mkinitcpio.conf. A drop-in in mkinitcpio.conf.d is not enough: the preset ALL_config="/etc/mkinitcpio.conf"
# (used by `mkinitcpio -P`, so by Calamares' initcpio job and by every later kernel update) does not read it, and an encrypted system then
# boots without its unlock hook (research/240 B0). The style follows the config that is already there, because Calamares' grubcfg job decides
# the kernel line from it (HOOKS with "systemd" -> rd.luks.uuid=, otherwise cryptdevice=): systemd -> sd-encrypt/sd-vconsole, udev -> encrypt/keymap.
# lvm2 activates logical volumes (after unlocking, so LVM on LUKS works; harmless without LVM); usr mounts a separate /usr.
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/initcpio-dropins.sh" 2>/dev/null || true
# a HOOKS=/FILES= line is appended at the end: the block that reads Sunshine's drop-ins must stay behind it
sunshine_rewire() { declare -F sunshine_dropins_wire >/dev/null && sunshine_dropins_wired "$1" && sunshine_dropins_wire "$1"; return 0; }
sunshine_set_config_line() {   # file NAME value: replace every uncommented NAME= line by one
  local file=$1 name=$2 value=$3
  [ -f "$file" ] || : > "$file"
  sed -i "/^$name=/d" "$file"
  printf '%s=%s\n' "$name" "$value" >> "$file"
}
sunshine_hooks() {
  local root=$1 encrypt=${2:-} style=${3:-} conf=$1/etc/mkinitcpio.conf lvm='' usr='' list
  mkdir -p "$root/etc"
  if [ -z "$style" ]; then
    if grep -q '^HOOKS=.*systemd' "$conf" 2>/dev/null; then style=systemd; else style=udev; fi
  fi
  [ -e "$root/usr/lib/initcpio/install/lvm2" ] && lvm=' lvm2'
  awk '$1 !~ /^#/ && $2 == "/usr" {f=1} END {exit !f}' "$root/etc/fstab" 2>/dev/null && usr=' usr'
  if [ "$style" = systemd ]; then
    [ -z "$encrypt" ] || encrypt=sd-encrypt
    list="base systemd autodetect microcode modconf kms keyboard sd-vconsole block${encrypt:+ $encrypt}$lvm filesystems$usr fsck"
  else
    [ -z "$encrypt" ] || encrypt=encrypt
    list="base udev autodetect microcode modconf kms keyboard keymap consolefont block${encrypt:+ $encrypt}$lvm filesystems$usr fsck"
  fi
  sunshine_set_config_line "$conf" HOOKS "($list)"
  sunshine_rewire "$root"
  rm -f "$root/etc/mkinitcpio.conf.d/sunshine.conf"   # an older drop-in must not say something else (or be mistaken for the truth)
}
sunshine_initramfs_files() {
  local root=$1; shift
  sunshine_set_config_line "$root/etc/mkinitcpio.conf" FILES "($*)"
  sunshine_rewire "$root"
}
