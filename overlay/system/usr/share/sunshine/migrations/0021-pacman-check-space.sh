#!/usr/bin/env bash
# pacman must refuse an update that would not fit: the image ships CheckSpace commented out (the live system needs it off).
# Also run by sunshine-post-install. Only the exact stock line is changed.
conf=${SUNSHINE_ROOT:-}/etc/pacman.conf
grep -qx '#CheckSpace' "$conf" 2>/dev/null || exit 0
sed -i 's/^#CheckSpace$/CheckSpace/' "$conf" && echo "pacman now checks free space before installing"
