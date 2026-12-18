#!/bin/sh
# Boot the image from e2e-image.sh with the kernel and initramfs the install produced (GRUB and UEFI are NOT part of this test).
# One VM slot is shared by every team: the whole session runs under the lock and the disk is deleted at the end.
# usage: MIDRA_WORK=/var/tmp/midra150 boot-test.sh      -> serial.log, screen.ppm; prints the verdict
set -e
W=${MIDRA_WORK:?}; cd "$W"; : > serial.log; rm -f mon.sock screen.ppm
flock /var/tmp/sunshine-vm-slot.lock sh -c '
  qemu-system-x86_64 -name midra-boot-test -enable-kvm -cpu host -smp 4 -m 3G -machine q35 \
    -drive file=disk.img,if=virtio,format=raw -kernel kernel -initrd initramfs.img \
    -append "root=LABEL=midra rootfstype=ext4 rw console=ttyS0 systemd.show_status=1" \
    -vga virtio -display none -serial file:serial.log -monitor unix:mon.sock,server,nowait \
    -nic user,hostfwd=tcp::2292-:22 -pidfile qemu.pid &
  for i in $(seq 1 90); do sleep 5; grep -qE "Started .*SDDM|Reached target .*Graphical" serial.log && break; done
  sleep 20; echo "screendump $PWD/screen.ppm" | socat - UNIX-CONNECT:mon.sock >/dev/null 2>&1 || true; sleep 2
  kill $(cat qemu.pid); sleep 2; rm -f disk.img'
grep -E "Reached target .*(Multi-User|Graphical)|SDDM|Display Manager|NetworkManager" serial.log | tail -8
