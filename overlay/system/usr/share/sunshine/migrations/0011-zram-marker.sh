#!/usr/bin/env bash
# Installed systems carry the image's unmarked zram-generator.conf, which sunshine-performance never replaced. Mark it, but only when
# it is still exactly the shipped text.
F=${SUNSHINE_ROOT:-}/etc/systemd/zram-generator.conf
[ -f "$F" ] || exit 0
[ "$(cat "$F")" = "$(printf '[zram0]\nzram-size = min(ram / 2, 8192)\ncompression-algorithm = zstd')" ] || exit 0
sed -i '1i # SUNSHINE-DEFAULT' "$F" && echo "the shipped zram setting can now be sized by sunshine-performance"
