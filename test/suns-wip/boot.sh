#!/bin/bash
# boot.sh iso|disk NAME  (qcow2 vm/NAME.qcow2, ssh 127.0.0.1:2225)
D=$HOME/shrimp-work/suntest/vm; cd $D
[ "$1" = iso ] && { [ -f $2.qcow2 ] || qemu-img create -q -f qcow2 $2.qcow2 30G; cp /usr/share/edk2/x64/OVMF_VARS.4m.fd $2.vars; MEDIA="-drive file=$HOME/research/suntest/s.iso,media=cdrom,readonly=on -boot d"; }
exec qemu-system-x86_64 -name suntest-$2 -enable-kvm -cpu host -smp 4 -m 3584 -machine q35 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd -drive if=pflash,format=raw,file=$D/$2.vars \
 -drive file=$D/$2.qcow2,if=virtio,discard=unmap $MEDIA -netdev user,id=n,hostfwd=tcp:127.0.0.1:2225-:22 -device virtio-net-pci,netdev=n \
 -device virtio-vga -device qemu-xhci -device usb-kbd -display none -serial file:$D/serial.log -qmp unix:$D/qmp,server,nowait -pidfile $D/pid -daemonize
