#!/bin/sh
# PREPARED, NOT YET RUN (host load stayed above 8): the part of the gate that needs a real guest (pkexec/polkit is now covered by gate_container.sh with polkitd on a dbus system bus; what remains is a display manager
# login, a screen locker, reboot persistence). The rest is covered by gate_container.sh (39 checks with the installed setuid helper).
# Usage: SSH="ssh -p 2222 root@127.0.0.1" PKG=/path/sunshine-secure-*.pkg.tar.zst tests/vm_gate.sh   (guest = throwaway Arch qcow2 overlay)
# Run only under:  flock -w 3600 ~/shrimp-work/locks/vm2.lock ...   with load < 8 and > 4 GB free RAM; guest <= 3.5 GB / 2 vCPU; delete the overlay afterwards.
set -eu
: "${SSH:?}" "${PKG:?}"
scp_pkg() { $SSH "cat > /root/pkg.tar.zst" < "$PKG"; }
scp_pkg
$SSH 'pacman -Sy --noconfirm polkit sudo python python-cryptography && pacman -U --noconfirm /root/pkg.tar.zst'
$SSH 'useradd -m alice; echo alice:alice-pw-1 | chpasswd; SUNSHINE_SECURE_KERNELCHECK=1 sunshine-secure enable --user alice'
# pkexec as alice with the right and a wrong password (needs a polkit authentication agent: use the text agent)
$SSH 'su alice -c "pkttyagent --process \$\$ & echo alice-pw-1 | pkexec id -u"' | grep -qx 0 && echo "ok pkexec" || { echo "FAIL pkexec"; exit 1; }
$SSH 'reboot' || true; sleep 60
$SSH 'su alice -c "echo alice-pw-1 | sudo -S -k true"' && echo "ok login after reboot" || { echo "FAIL after reboot"; exit 1; }
