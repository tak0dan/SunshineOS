useradd -m -u 1000 tester
cat > /tmp/in.sh <<'IN'
export XDG_RUNTIME_DIR=/tmp/rt HOME=/home/tester
mkdir -m700 -p /tmp/rt; cd /tmp
weston --backend=headless --renderer=pixman --width=1600 --height=900 --socket=w2 >/tmp/w2.log 2>&1 &
sleep 3
timeout 30 sunshine-wsl-plasma --check
env SUNSHINE_WSL_HOST_WAYLAND=/tmp/rt/w2 timeout 60 sunshine-wsl-plasma --backend kwin >/tmp/p.log 2>&1 &
sleep 40; pgrep -a 'kwin|plasma|kded|weston' | cut -c1-120
IN
chown tester /tmp/in.sh
runuser -u tester -- dbus-run-session -- bash /tmp/in.sh 2>&1
cat /tmp/p.log; grep -av "^\[" /home/tester/.cache/sunshine-wsl-plasma.log | tail -15
