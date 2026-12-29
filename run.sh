set -e
useradd -m b; pacman -Sy --noconfirm --needed base-devel >/dev/null 2>&1
mkdir -p /repo; chown -R b /work /repo
for d in old oldbase newbase updold updnew; do (cd /work/$d && su b -c "PKGDEST=/repo makepkg -f --nodeps --skipinteg" >/dev/null 2>&1); done
ls /repo
cp /work/../pkgs/sunshine-base-0.9-106-any.pkg.tar.zst /dev/null 2>&1 || true
set +e
echo "=== A: old installed, upgrade via sync repo (replaces)"
pacman -U --noconfirm /repo/sunshine-modules-cleanup-1.0.0-1-any.pkg.tar.zst >/dev/null 2>&1
pacman -U --noconfirm --nodeps /repo/sunshine-base-0.9-105-any.pkg.tar.zst /repo/sunshine-update-1.0.0-15-any.pkg.tar.zst >/dev/null 2>&1
mkdir /new; ls /repo | grep -E "base-0.9-106|update-1.0.0-16" ; cp /repo/sunshine-base-0.9-106-any.pkg.tar.zst /repo/sunshine-update-1.0.0-16-any.pkg.tar.zst /new/
repo-add /new/test.db.tar.gz /new/*.pkg.tar.zst >/dev/null
printf '\n[test]\nSigLevel = Never\nServer = file:///new\n' >> /etc/pacman.conf
pacman -Syu --noconfirm 2>&1 | grep -v "^(\|Arming" | tail -22
pacman -Q | grep sunshine; pacman -Qo /usr/bin/sunshine-modules-cleanup /usr/share/libalpm/hooks/10-sunshine-modules-pre.hook; pacman -Qkk sunshine-base | tail -1; ls /etc/systemd/system/basic.target.wants 2>&1 | head -2
echo "=== remove both"
pacman -R --noconfirm sunshine-base sunshine-update 2>&1 | tail -4
echo "=== B: fresh, pacman -S sunshine-update (cycle)"
pacman -S --noconfirm sunshine-update 2>&1 | grep -i "warn\|error\|cycle\|installing\|Packages" ; pacman -Q | grep sunshine
