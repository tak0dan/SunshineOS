#!/bin/sh
# Container test only: a Docker overlay root has no block device, so the real grub-install cannot probe it.
# This builds the same EFI image with grub-mkimage into the ESP, which proves the modules and paths, not the firmware boot.
set -e
while [ $# -gt 0 ]; do case $1 in --efi-directory=*) esp=${1#*=};; --bootloader-id=*) id=${1#*=};; --removable) id=BOOT;; esac; shift; done
d=$esp/EFI/${id:-BOOT}; mkdir -p "$d" /boot/grub
f=grubx64.efi; [ "$id" = BOOT ] && f=BOOTX64.EFI
grub-mkimage -O x86_64-efi -o "$d/$f" -p /grub part_gpt part_msdos fat ext2 btrfs luks cryptodisk gcry_rijndael gcry_sha256 normal linux configfile search search_fs_uuid
