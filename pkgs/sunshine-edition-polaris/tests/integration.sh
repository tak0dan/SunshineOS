#!/usr/bin/env bash
# Integration test for sunshine-polaris against a REAL Tor, nftables and systemd. Run it inside a systemd container, as root:
#   docker run -d --name polaris-t --privileged --cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw --tmpfs /run --tmpfs /tmp \
#     -v DIR:/w archlinux:latest /usr/lib/systemd/systemd
#   (DIR holds src/ed = this package folder, src/wp = ../sunshine-polaris-wallpapers, out/ for the built packages)
#   docker exec polaris-t bash /w/integration.sh
# It needs Internet access. Expected: direct IP before, IsTor:true after `on`, no leak with tor stopped, lab reaches the LAN while the
# Internet stays on Tor, `off` restores the direct route, and a failed start rolls back to a working network.
set -u
P() { echo "== $*"; }
pacman -Sy --noconfirm --needed tor nftables python curl bind iproute2 sudo base-devel >/dev/null 2>&1 || { echo "pacman failed"; exit 1; }
id builder >/dev/null 2>&1 || useradd -m builder
chown -R builder /w
for d in ed wp; do (cd /w/src/$d && sudo -u builder makepkg -f --nodeps --skipinteg PKGDEST=/w/out >/dev/null 2>&1); done
ls /w/out
mkdir -p /etc/sunshine; : > /etc/os-release.sunshine
pacman -U --noconfirm --nodeps --nodeps /w/out/sunshine-edition-polaris-*.pkg.tar.zst /w/out/sunshine-polaris-wallpapers-*.pkg.tar.zst 2>&1 | tail -2
systemctl daemon-reload
P "direct before"; curl -s -m 15 https://check.torproject.org/api/ip; echo
P "status"; sunshine-polaris status
P "ON"; timeout 240 sunshine-polaris on 2>&1 | tail -15
P "status after on"; sunshine-polaris status
P "check via redirect (plain curl as root)"; curl -s -m 40 https://check.torproject.org/api/ip; echo
P "dns via tor port"; dig +short +time=10 +tries=1 archlinux.org | head -2
P "ipv6"; curl -6 -s -m 8 https://check.torproject.org/api/ip || echo "ipv6 blocked (expected)"
P "udp non-dns (should fail)"; timeout 5 bash -c 'echo hi > /dev/udp/1.1.1.1/123' ; nft list ruleset | grep -c 'sunshine_polaris'
P "KILL SWITCH: stop tor, traffic must not leave"; systemctl stop tor; sleep 2; curl -s -m 10 https://check.torproject.org/api/ip && echo "LEAK!" || echo "blocked (expected)"
systemctl start tor; sleep 8
P "lab on"; sunshine-polaris lab on 2>&1 | tail -4; sunshine-polaris status | head -5
P "lab: LAN reachable (gateway ping)"; gw=$(ip route | awk '/default/{print $3}'); ping -c1 -W3 $gw >/dev/null && echo "LAN ok" || echo "LAN blocked"
P "lab: Internet still via tor"; curl -s -m 40 https://check.torproject.org/api/ip; echo
P "OFF"; sunshine-polaris off 2>&1 | tail -3; curl -s -m 15 https://check.torproject.org/api/ip; echo
P "ruleset after off"; nft list tables
P "rollback test: tor unavailable -> on must roll back"; systemctl mask tor >/dev/null 2>&1; systemctl stop tor; timeout 120 sunshine-polaris on --timeout 20 2>&1 | tail -4; curl -s -m 10 https://check.torproject.org/api/ip && echo "direct network restored (rollback ok)" || echo "network dead after failed on"
