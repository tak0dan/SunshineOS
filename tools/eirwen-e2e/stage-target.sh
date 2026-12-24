#!/usr/bin/env bash
# Runs INSIDE the NixOS live system: reproduce what Calamares leaves behind (partitioned disk, mounted target holding a
# staged Arch skeleton with one user), then run the REAL Eirwen installer hook on it.
#   stage-target.sh [gpt|msdos] [ext4|btrfs]
#     gpt = Calamares' hybrid layout (ESP + bios_grub + root), msdos = BIOS-only layout;
#     btrfs = Calamares' default subvolume layout (@ @home @root @srv @cache @log @tmp with noatime,compress=zstd)
set -euo pipefail
systemctl stop nscd 2>/dev/null || true   # the NixOS live nscd caches failed lookups and breaks name resolution
layout=${1:-gpt}; fs=${2:-ext4}
disk=/dev/disk/by-id/virtio-EIRWENE2E
[[ -b $disk ]] || { echo "no test disk $disk" >&2; exit 1; }
user=eirwen-test
swapoff -a 2>/dev/null || true
umount -R /mnt 2>/dev/null || true
wipefs -a "$disk" >/dev/null
if [[ $layout == gpt ]]; then
  parted -s "$disk" mklabel gpt mkpart SUNSHINE_ESP fat32 1MiB 2049MiB set 1 esp on \
    mkpart bios_grub 2049MiB 2051MiB set 2 bios_grub on mkpart root ext4 2051MiB 100%
  esp=${disk}-part1; root=${disk}-part3
else
  parted -s "$disk" mklabel msdos mkpart primary ext4 1MiB 100% set 1 boot on
  root=${disk}-part1; esp=
fi
udevadm settle
if [[ $fs == btrfs ]]; then
  mkfs.btrfs -q -f -L SUNSHINE_ROOT "$root"
  mount "$root" /mnt
  for sv in @ @home @root @srv @cache @log @tmp; do btrfs -q subvolume create "/mnt/$sv"; done
  umount /mnt
  o=noatime,compress=zstd
  mount -o "$o,subvol=/@" "$root" /mnt
  for pair in home:@home root:@root srv:@srv var/cache:@cache var/log:@log var/tmp:@tmp; do
    mkdir -p "/mnt/${pair%%:*}"; mount -o "$o,subvol=/${pair##*:}" "$root" "/mnt/${pair%%:*}"
  done
else
  mkfs.ext4 -q -F -L SUNSHINE_ROOT "$root"
  mount "$root" /mnt
fi
if [[ -n $esp ]]; then mkfs.vfat -F32 -n SUNSHINEESP "$esp" >/dev/null; mkdir -p /mnt/boot/efi; mount "$esp" /mnt/boot/efi; fi
# the staged Arch skeleton Calamares copies before the hook replaces it
mkdir -p /mnt/{etc,usr/bin,var/lib/pacman,var/lib/sunshine,home/$user,boot,root}
echo "arch skeleton" > /mnt/usr/bin/pacman; echo vmlinuz > /mnt/boot/vmlinuz-linux; echo x > /mnt/var/lib/pacman/local
hash=$(openssl passwd -6 'eirwen-e2e-pass')
printf '%s\n' "root:x:0:0::/root:/bin/bash" "$user:x:1000:1000::/home/$user:/bin/bash" > /mnt/etc/passwd
printf '%s\n' "root:!:20000::::::" "$user:$hash:20000::::::" > /mnt/etc/shadow
echo nixos > /mnt/var/lib/sunshine/installer-backend
# the installer inputs of the live ISO
mkdir -p /run/sunshine-installer
printf 'eirwen\n\n\n' > /run/sunshine-flavor
printf '%s' '{"sun":"eirwen","platform":"nixos","moons":[],"selected":[],"packages":[]}' > /run/sunshine-installer/apps.json
chmod 600 /run/sunshine-installer/apps.json
# the pinned artwork exactly as the ISO's preflight fetches it
SUNSHINE_EIRWEN_ASSET_ROOT=/usr/share/sunshine/nixos/eirwen/assets /usr/local/bin/sunshine-fetch-eirwen-assets
echo "STAGED layout=$layout fs=$fs root=$root esp=${esp:-none}"
exec /usr/local/bin/sunshine-eirwen-install /mnt
