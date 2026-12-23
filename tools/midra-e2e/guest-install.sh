#!/bin/bash
# Runs INSIDE the live ISO (pushed by iso-e2e.py): builds the target the way Calamares leaves it (hybrid GPT: ESP + BIOS boot + root,
# optionally LUKS1 as Calamares creates it), then runs the real sunshine-midra-install. usage: guest-install.sh [plain|luks] ; progress: /root/install.log
set -euo pipefail
mode=${1:-plain}; disk=/dev/vda; pw=midra-test-pw
sgdisk -Z "$disk" >/dev/null
sgdisk -n1:0:+512M -t1:EF00 -n2:0:+2M -t2:EF02 -n3:0:0 -t3:8300 "$disk" >/dev/null; partprobe "$disk"; sleep 2
mkfs.fat -F32 ${disk}1 >/dev/null
root=${disk}3
if [ "$mode" = luks ]; then
  printf '%s' "$pw" | cryptsetup luksFormat --type luks1 -q "$root" -; printf '%s' "$pw" | cryptsetup open "$root" cryptroot -
  luksuuid=$(blkid -s UUID -o value "$root"); root=/dev/mapper/cryptroot
fi
mkfs.btrfs -q -f "$root"; mount "$root" /mnt
mkdir -p /mnt/etc /mnt/boot/efi /mnt/home; mount ${disk}1 /mnt/boot/efi
hash=$(openssl passwd -6 "$pw")
echo "tester:x:1000:1000::/home/tester:/bin/bash" > /mnt/etc/passwd; echo "tester:$hash:20000:0:99999:7:::" > /mnt/etc/shadow
printf 'UUID=%s / btrfs defaults 0 0\nUUID=%s /boot/efi vfat umask=0077 0 2\n' "$(blkid -s UUID -o value "$root")" "$(blkid -s UUID -o value ${disk}1)" > /mnt/etc/fstab
[ "$mode" = luks ] && echo "cryptroot UUID=$luksuuid none luks" > /mnt/etc/crypttab
echo midra > /run/sunshine-flavor; echo "myhost" > /mnt/etc/hostname
echo "en_US.UTF-8 UTF-8" > /mnt/etc/locale.gen; echo "LANG=en_US.UTF-8" > /mnt/etc/locale.conf
sunshine-midra-install /mnt > /root/install.log 2>&1 && echo INSTALL-OK >> /root/install.log || echo INSTALL-FAILED >> /root/install.log
sync; umount -R /mnt; [ "$mode" = luks ] && cryptsetup close cryptroot; true
