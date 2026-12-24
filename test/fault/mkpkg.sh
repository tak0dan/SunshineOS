#!/usr/bin/env bash
# mkpkg.sh NAME VER TREE OUTDIR [depend...]: a signed-less pacman package from a directory tree (what makepkg would write, with an mtree so -Qkk works)
set -euo pipefail
n=$1 v=$2 tree=$3 out=$4; shift 4
tmp=$(mktemp -d); cp -a "$tree/." "$tmp/"; find "$tmp" -type d -exec chmod 755 {} +
{ echo "pkgname = $n"; echo "pkgbase = $n"; echo "pkgver = $v-1"; echo "pkgdesc = qa"; echo "url = none"; echo "builddate = $(date +%s)"; echo "packager = qa"
  echo "size = $(du -sb "$tmp" | cut -f1)"; echo "arch = any"; echo "license = GPL"; for d in "$@"; do echo "depend = $d"; done; } > "$tmp/.PKGINFO"
( cd "$tmp"; bsdtar -czf .MTREE --format=mtree --options='!all,use-set,type,uid,gid,mode,time,size,md5,sha256,link' .PKGINFO $(ls -A | grep -v -E '^\.(PKGINFO|MTREE)$') 
  bsdtar --zstd -cf "$out/$n-$v-1-any.pkg.tar.zst" .PKGINFO .MTREE $(ls -A | grep -v -E '^\.(PKGINFO|MTREE)$') )
rm -rf "$tmp"
