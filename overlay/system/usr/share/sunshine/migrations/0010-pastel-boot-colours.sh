#!/usr/bin/env bash
[ -d /run/archiso ] && exit 0
# The boot log is visible (0006) and drawn in Sunshine's pastel console colours: the 16-colour palette travels on the kernel command line
# (vt.default_red/grn/blu), as in sunshine-install and the Calamares grubcfg module. Systems converted from another distribution or installed
# before the palette existed only have "loglevel=6". Only that exact Sunshine default is extended; a command line the user edited is left alone.
[ -f /etc/default/grub ] || exit 0
line=$(grep -E '^GRUB_CMDLINE_LINUX_DEFAULT=' /etc/default/grub) || exit 0
case "$line" in *vt.default_red*) exit 0;; esac
[ "$line" = 'GRUB_CMDLINE_LINUX_DEFAULT="loglevel=6"' ] || exit 0
cp -a /etc/default/grub /etc/default/grub.sunshine-bak
sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT="loglevel=6 vt.default_red=11,243,166,249,137,245,148,205,88,243,181,249,137,245,148,239 vt.default_grn=16,139,227,226,180,194,226,184,91,139,240,226,180,194,226,229 vt.default_blu=32,168,161,175,250,231,213,240,112,168,174,175,250,231,213,255"/' /etc/default/grub
command -v grub-mkconfig >/dev/null && [ -d /boot/grub ] && grub-mkconfig -o /boot/grub/grub.cfg >/dev/null 2>&1
echo "pastel boot colours set"
