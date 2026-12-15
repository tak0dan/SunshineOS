#!/bin/bash
# inst.sh SUN  : run inside live VM via ./s ; prints seconds
SUN=$1
umask 077; printf sunshine > /tmp/.sp
t0=$(date +%s)
SUNSHINE_AUTO=1 SUNSHINE_DISK=/dev/vda SUNSHINE_USER=sunshine SUNSHINE_PASS_FILE=/tmp/.sp SUNSHINE_HOSTNAME=sun-$SUN SUNSHINE_TZ=Europe/Kyiv SUNSHINE_LOCALE=en_US.UTF-8 SUNSHINE_KEYMAP=us SUNSHINE_FS=ext4 SUNSHINE_SWAP=none SUNSHINE_FLAVOR=$SUN sunshine-install > /tmp/install.out 2>&1
echo INSTALL_RC=$? >> /tmp/install.out
echo INSTALL_SECS=$(( $(date +%s)-t0 )) >> /tmp/install.out
