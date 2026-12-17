# shellcheck shell=bash
# The initramfs HOOKS of an installed system, shared by the text installer and sunshine-post-install.
#   sunshine_hooks ROOT [encrypt]
# lvm2 activates logical volumes (after encrypt, so LVM on LUKS works; harmless without LVM); usr mounts a separate /usr.
sunshine_hooks() {
  local root=$1 encrypt=${2:+ $2} lvm='' usr=''
  [ -e "$root/usr/lib/initcpio/install/lvm2" ] && lvm=' lvm2'
  awk '$1 !~ /^#/ && $2 == "/usr" {f=1} END {exit !f}' "$root/etc/fstab" && usr=' usr'
  echo "HOOKS=(base udev autodetect microcode modconf kms keyboard keymap consolefont block$encrypt$lvm filesystems$usr fsck)" > "$root/etc/mkinitcpio.conf.d/sunshine.conf"
}
