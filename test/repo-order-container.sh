#!/usr/bin/env bash
# Real pacman in an archlinux container: repositories that start in the wrong order are put in the order core, extra, multilib, chaotic-aur,
# sunshine, then the others, and `pacman-conf`, `pacman -Sl` and `pacman -S --print` all show it (the same package name in two repositories
# comes from the first one). Local file:// repositories only; the real /etc of this machine is never touched.
#   test/repo-order-container.sh        (needs docker and the archlinux image; installs python inside the throw-away container)
set -euo pipefail
cd "$(dirname "$0")/.."
SRC=$PWD
mkdir -p /home/tak/shrimp-work/locks
exec flock -w 1700 /home/tak/shrimp-work/locks/heavy.lock docker run --rm --memory 2g --name repoorder-container-$$ -v "$SRC:/src:ro" archlinux:latest bash -c '
set -euo pipefail
pacman -Sy --noconfirm python >/dev/null 2>&1 || { echo "SKIP: cannot install python (offline?)"; exit 77; }
T=$(mktemp -d); cd $T
mkpkg() { # repo name version
  local d=$T/pk/$1-$2; mkdir -p $d; printf "pkgname = %s\npkgver = 1-%s\npkgdesc = from %s\narch = any\nsize = 1\nbuilddate = 1\n" "$2" "$3" "$1" > $d/.PKGINFO
  bsdtar --zstd -cf $T/repo-$1/$2-1-$3-any.pkg.tar.zst -C $d .PKGINFO; }
for r in core extra multilib chaotic-aur sunshine garuda mine; do mkdir -p $T/repo-$r; done
for r in core extra multilib chaotic-aur sunshine garuda mine; do mkpkg $r dup 1; mkpkg $r only-$r 1; repo-add -q $T/repo-$r/$r.db.tar.gz $T/repo-$r/*.pkg.tar.zst; done
cat > $T/pacman.conf <<CONF
[options]
Architecture = x86_64
SigLevel = Never
DBPath = $T/db
CacheDir = $T/cache
LogFile = $T/log
GPGDir = $T/gnupg
HookDir = $T/hooks

[garuda]
Server = file://$T/repo-garuda

[sunshine]
SigLevel = PackageRequired DatabaseOptional
Server = file://$T/repo-sunshine

[mine]
Server = file://$T/repo-mine

[chaotic-aur]
Server = file://$T/repo-chaotic-aur

[extra]
Server = file://$T/repo-extra

[core]
Server = file://$T/repo-core
CONF
mkdir -p $T/db $T/gnupg $T/hooks $T/cache
export SUNSHINE_PACMAN_CONF=$T/pacman.conf SUNSHINE_REPO_ORDER=/src/overlay/system/usr/local/lib/sunshine/repo_order.py
fail=0; chk() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got [$2] wanted [$3]"; fail=1; fi; }
chk "before: pacman-conf shows the wrong order" "$(pacman-conf --config $T/pacman.conf --repo-list | tr "\n" " ")" "garuda sunshine mine chaotic-aur extra core "
python3 $SUNSHINE_REPO_ORDER check --quiet && { echo "FAIL check passed on a wrong order"; fail=1; } || echo "ok   check reports the wrong order"
out=$(python3 $SUNSHINE_REPO_ORDER fix); echo "$out"
W="core extra chaotic-aur sunshine garuda mine "      # multilib is absent from this file: it stays absent
chk "after: pacman-conf" "$(pacman-conf --config $T/pacman.conf --repo-list | tr "\n" " ")" "$W"
pacman --config $T/pacman.conf -Sy >/dev/null 2>&1
chk "after: pacman -Sl lists the repositories in that order" "$(pacman --config $T/pacman.conf -Sl | awk "{print \$1}" | uniq | tr "\n" " ")" "$W"
chk "same name in all repositories comes from core" "$(pacman --config $T/pacman.conf -S --print --print-format "%r" dup)" "core"
python3 $SUNSHINE_REPO_ORDER check --quiet && echo "ok   check passes now" || { echo "FAIL check after fix"; fail=1; }
cp $T/pacman.conf $T/again; python3 $SUNSHINE_REPO_ORDER fix >/dev/null; [ "$(cat $T/pacman.conf)" = "$(cat $T/again)" ] && echo "ok   second fix changes nothing" || { echo "FAIL not idempotent"; fail=1; }
[ -f $T/pacman.conf.pre-repo-order ] && echo "ok   backup written" || { echo "FAIL no backup"; fail=1; }
# the sunshine-repo tool itself reads the same answer
SUNSHINE_REPO_URL=https://example.invalid bash /src/profile/airootfs/usr/local/bin/sunshine-repo order check --quiet && echo "ok   sunshine-repo order check" || { echo "FAIL sunshine-repo order check"; fail=1; }
exit $fail
'
