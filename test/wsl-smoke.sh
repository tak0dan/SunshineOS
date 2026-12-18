#!/usr/bin/env bash
# Smoke test of a built WSL rootfs, chrooted in a throwaway container (not WSL itself: WSLg, systemd boot and
# "wsl --import" are only verified on Windows). Needs Docker and network.
#   test/wsl-smoke.sh [tarball [repo-dir [shot-dir]]]
set -euo pipefail
cd "$(dirname "$0")/.."
tarball=$(realpath "${1:-out/sunshineos.rootfs.tar.zst}")
repo=$(realpath "${2:-repo}")
shots=$(realpath -m "${3:-out/wsl-smoke}")
mkdir -p "$shots"; chmod 777 "$shots"
( cd "$(dirname "$tarball")" && sha256sum -c "$(basename "$tarball").sha256" )
inner=$(mktemp); trap 'rm -f "$inner"' EXIT
cat > "$inner" <<'EOF'
export LANG=C.UTF-8
fail=0
ok()  { printf '  ok   %s\n' "$*"; }
bad() { printf '  FAIL %s\n' "$*"; fail=1; }
t()   { local d=$1; shift; if timeout 120 "$@" >/tmp/t.log 2>&1; then ok "$d"; else bad "$d (rc=$?): $(tail -3 /tmp/t.log | tr '\n' ' ')"; fi; }

echo "== image"
cat /etc/sunshine/wsl-release
[ -s /var/lib/sunshine/tools-version ] && ok "tools-version $(cat /var/lib/sunshine/tools-version)" || bad "no tools-version"
echo "installed packages: $(pacman -Qq | wc -l)"
t "dependencies are complete (pacman -Dk)" pacman -Dk
n=$(pacman -Qk 2>/dev/null | grep -v ' 0 missing files' | grep -vc '^warning')
[ "$n" = 0 ] && ok "no package has missing files" || { bad "$n packages with missing files"; pacman -Qk 2>/dev/null | grep -v ' 0 missing' | head; }
# Arch packages keep a few private files on purpose; ours (local repository and overlays) must not
unreadable=$({ bsdtar -xOf /mnt/repo/sunshine.db.tar.gz --include='*/desc' | sed -n '/^%NAME%$/{n;p}' | while read -r p; do pacman -Qlq "$p" 2>/dev/null; done
  find /usr/local /etc/skel /etc/xdg /etc/sunshine; } | while read -r f; do [ -L "$f" ] || [ ! -e "$f" ] || find "$f" -maxdepth 0 ! -perm -o+r; done | head -20)
[ -z "$unreadable" ] && ok "Sunshine packages and overlay files are readable by users" || bad "not readable by users: $unreadable"

echo "== versions against the local repository"
mkdir -p /tmp/ldb && bsdtar -xf /mnt/repo/sunshine.db.tar.gz -C /tmp/ldb
same=0; stale=0
for d in /tmp/ldb/*/desc; do
  name=$(sed -n '/^%NAME%$/{n;p}' "$d"); ver=$(sed -n '/^%VERSION%$/{n;p}' "$d")
  have=$(pacman -Q "$name" 2>/dev/null | awk '$1==n {print $2}' n="$name"); [ -n "$have" ] || continue
  if [ "$have" = "$ver" ]; then same=$((same+1)); else stale=$((stale+1)); echo "    $name installed $have, local repo $ver"; fi
done
[ "$stale" = 0 ] && [ "$same" -gt 0 ] && ok "$same installed packages match the local repo, 0 differ" || bad "$stale differ, $same match"

echo "== first run (through a terminal)"
python3 - <<'PY' >/tmp/first.log 2>&1
import os, pty, select, sys, time
pid, fd = pty.fork()
if pid == 0: os.execv("/usr/local/bin/sunshine-wsl-first-run", ["first-run"])
buf, end = b"", time.time() + 240
answers = [(b"User name:", b"tester\n"), (b"New password:", b"Smoke-Pw-91x\n"), (b"Retype new password:", b"Smoke-Pw-91x\n")]
while time.time() < end:
    if select.select([fd], [], [], 1)[0]:
        try: d = os.read(fd, 4096)
        except OSError: break
        if not d: break
        buf += d; sys.stdout.buffer.write(d)
        if answers and answers[0][0] in buf: os.write(fd, answers.pop(0)[1]); buf = b""
sys.exit(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
PY
rc=$?
[ $rc = 0 ] && ok "first-run exits 0" || bad "first-run rc=$rc: $(tail -5 /tmp/first.log)"
[ "$(id -u tester 2>/dev/null)" = 1000 ] && id -nG tester | grep -qw wheel && ok "tester is uid 1000 in wheel" || bad "no user"
grep -qx 'default=tester' /etc/wsl.conf && ok "wsl.conf default user" || bad "wsl.conf default user not set"
t "second first-run is harmless" /usr/local/bin/sunshine-wsl-first-run

echo "== signed [sunshine]"
fpr=$(sed -n 's/^\([0-9A-F]\{40\}\):.*/\1/p' /usr/share/pacman/keyrings/sunshine-2026-trusted | head -1)
echo "    trusted key $fpr"
t "pacman keyring has the 2026 key" pacman-key --list-keys "$fpr"
sed -n '/^\[sunshine\]$/,/^$/p' /etc/pacman.conf
t "pacman -Syy" pacman -Syy --noconfirm
t "database signature verifies" pacman-key --verify /var/lib/pacman/sync/sunshine.db.sig /var/lib/pacman/sync/sunshine.db
rm -f /var/cache/pacman/pkg/*
t "signed packages download and verify" pacman -Swdd --noconfirm sunshine/sunshine-keyring sunshine/repo-keys sunshine/sunshine-toolbox sunshine/sunshine-base
sed 's/^SigLevel = PackageRequired.*/SigLevel = PackageRequired DatabaseRequired/' /etc/pacman.conf >/tmp/strict.conf
mkdir -p /tmp/nokeys /tmp/nodb /tmp/nocache; pacman-key --gpgdir /tmp/nokeys --init >/dev/null 2>&1; pacman-key --gpgdir /tmp/nokeys --populate archlinux >/dev/null 2>&1
if printf 'n\nn\nn\n' | timeout 120 pacman --config /tmp/strict.conf --gpgdir /tmp/nokeys --dbpath /tmp/nodb --cachedir /tmp/nocache -Syy >/tmp/neg.log 2>&1; then bad "[sunshine] accepted without the key"
elif grep -q 'unknown\|PGP\|signature' /tmp/neg.log; then ok "[sunshine] is refused without the 2026 key"
else bad "negative key test failed for another reason: $(tail -3 /tmp/neg.log)"; fi
echo "    published [sunshine] vs installed:"
pacman -Sl sunshine | while read -r _ name ver _; do have=$(pacman -Q "$name" 2>/dev/null | awk '$1==n {print $2}' n="$name"); [ -z "$have" ] || [ "$have" = "$ver" ] || echo "      $name image $have, published $ver ($(vercmp "$have" "$ver"))"; done
echo "    pending upgrades: $(pacman -Qu | wc -l)"; pacman -Qu | head -15

echo "== tools"
broken=0; count=0
for f in /usr/local/bin/sunshine-* /usr/local/lib/sunshine/*; do
  [ -f "$f" ] || continue; count=$((count+1))
  read -r first < <(head -n1 "$f" | tr -d '\0')
  case "$first" in
    '#!'*bash*|'#!'*/sh) bash -n "$f" || { echo "    syntax: $f"; broken=1; } ;;
    '#!'*python*) python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$f" || { echo "    syntax: $f"; broken=1; } ;;
  esac
done
[ $broken = 0 ] && ok "$count tool files parse" || bad "tool files with syntax errors"
t "sunshine-repo check" sunshine-repo check
t "sunshine-repo url is repo-2026d" bash -c 'sunshine-repo url | grep -q /repo-2026d$'
t "sunshine-toolsync status" sunshine-toolsync status; cat /tmp/t.log
t "sunshine-toolsync update keeps newer tools" sunshine-toolsync update; tail -4 /tmp/t.log
t "repo-keys --help" repo-keys --help
t "sunshine-identity" sunshine-identity apply --quiet
t "uni --help" runuser -u tester -- uni --help
t "fastfetch" runuser -u tester -- fastfetch
t "sunshine-doctor --help" runuser -u tester -- sunshine-doctor --help
t "sunshine-info" runuser -u tester -- sunshine-info
t "sunshine-health-scan" sunshine-health-scan
t "sunshine-evolve --help" sunshine-evolve --help
t "sudo works for the new user" runuser -u tester -- bash -c 'echo Smoke-Pw-91x | sudo -S -k id -u | grep -qx 0'
# on a terminal, as the user types it; SUN_INHIBITED: the chroot has no logind for systemd-inhibit
pacman -Qq >/tmp/before.txt
# the chroot has no terminal input: answer pacman's question (script ends on EOF of stdin)
if yes y | SUN_INHIBITED=1 timeout 600 script -qefc sunshine-update /dev/null >/tmp/t.log 2>&1; then ok "sunshine-update (full run)"; else bad "sunshine-update (full run) rc=$?: $(tail -5 /tmp/t.log | tr '\n' ' ')"; fi
cp /tmp/t.log /mnt/shots/update.log
added=$(pacman -Qq | grep -vxFf /tmp/before.txt | tr '\n' ' ')
echo "    packages added by the update: ${added:-none}"
echo " $added" | grep -qE ' (linux|linux-firmware[a-z-]*|mkinitcpio|grub|sddm|networkmanager) ' && bad "the update installs kernel/boot/login packages into WSL" || ok "the update installs no kernel, boot loader, firmware or login manager"
t "sunshine-doctor --fix runs in WSL" bash -c 'yes y | sunshine-doctor --fix'; sed 's/^/    /' /tmp/t.log | head -60
pacman -Qq | grep -qxE 'linux|linux-firmware|mkinitcpio|grub|sddm|networkmanager' && bad "doctor --fix installed kernel/boot/login packages" || ok "doctor --fix installs no kernel, boot loader or login manager"
t "sunshine-base registers from [sunshine] (as sunshine-apps does)" pacman -S --noconfirm --needed --overwrite '*' sunshine/sunshine-base
# sunshine-base 0.9-10 depends on the login theme, which brings sddm: the package may be there, the service must stay off
t "login theme package installs" bash -c 'pacman -U --noconfirm --needed /mnt/repo/sunshine-sddm-sunrise-*-any.pkg.tar.zst'
sunshine-doctor --fix >/tmp/t.log 2>&1
pacman -Qq sddm >/dev/null 2>&1 && [ ! -e /etc/systemd/system/display-manager.service ] && ok "doctor --fix leaves sddm off in WSL" || bad "sddm missing or enabled by doctor --fix: $(grep -i sddm /tmp/t.log | head -3 | tr '\n' ' ')"

echo "== Plasma against a headless stand-in for WSLg (weston backend)"
install -d -m 700 -o tester -g tester /tmp/wslg
runuser -u tester -- env XDG_RUNTIME_DIR=/tmp/wslg weston --backend=headless --renderer=pixman --debug --width=1600 --height=900 --socket=wayland-0 >/tmp/outer.log 2>&1 &
sleep 4
runuser -u tester -- env HOME=/home/tester SUNSHINE_WSL_HOST_WAYLAND=/tmp/wslg/wayland-0 sunshine-wsl-plasma --check
runuser -u tester -- env HOME=/home/tester SUNSHINE_WSL_HOST_WAYLAND=/tmp/wslg/wayland-0 timeout 110 sunshine-wsl-plasma --backend weston >/tmp/plasma.log 2>&1 &
sleep 90
for p in weston kwin_wayland plasmashell; do pgrep -x "$p" >/dev/null && ok "$p is running after 90 s" || bad "$p is not running"; done
( cd /tmp/wslg && runuser -u tester -- env XDG_RUNTIME_DIR=/tmp/wslg WAYLAND_DISPLAY=wayland-0 bash -c 'cd /tmp/wslg && timeout 20 weston-screenshooter' ) && cp /tmp/wslg/*.png /mnt/shots/plasma.png && ok "screenshot taken" || echo "    no screenshot"
cp /home/tester/.cache/sunshine-wsl-plasma.log /mnt/shots/ 2>/dev/null
chown -R "@HOST@" /mnt/shots
echo; [ $fail = 0 ] && echo "WSL smoke test passed" || echo "WSL smoke test FAILED"
exit $fail
EOF
sed -i "s/@HOST@/$(id -u):$(id -g)/" "$inner"
chmod 644 "$inner"
# SYS_ADMIN (for /proc and bind mounts), not --privileged: no host devices inside. SYS_NICE: kwin_wayland
# carries that file capability and cannot be executed without it in the bounding set (WSL has it).
docker run --rm --name "wsl-smoke-$$" --memory 4g --network host --cap-add SYS_ADMIN --cap-add SYS_NICE --security-opt apparmor=unconfined \
  -v "$tarball:/rootfs.tar.zst:ro" -v "$repo:/repo:ro" -v "$shots:/shots" -v "$inner:/inner.sh:ro" \
  archlinux:latest bash -ec '
    mkdir /r && bsdtar -xpf /rootfs.tar.zst --numeric-owner -C /r
    mount -t proc proc /r/proc
    mount --rbind /dev /r/dev
    mkdir -p /r/mnt/repo /r/mnt/shots
    mount --bind /repo /r/mnt/repo
    mount --bind /shots /r/mnt/shots
    cp /etc/resolv.conf /r/etc/resolv.conf   # WSL generates it at every start
    cp /inner.sh /r/mnt/inner.sh
    # run as a file with no stdin: a pacman question would otherwise eat the rest of the script
    exec chroot /r /usr/bin/env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/bin HOME=/root TERM=xterm /bin/bash /mnt/inner.sh </dev/null'
