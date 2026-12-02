#!/usr/bin/env bash
# Push the working-tree installer into the running live VM and start an auto install. Usage: push-install.sh [fs]
cd "$(dirname "$0")/.."
test/vmssh.sh 'sudo tee /usr/local/bin/sunshine-install >/dev/null && sudo chmod 755 /usr/local/bin/sunshine-install' < profile/airootfs/usr/local/bin/sunshine-install
# The installer takes the password from a file only. It goes over standard input into a file nobody else can read, removed afterwards.
printf '%s\n' testpass123 | test/vmssh.sh 'rm -f /tmp/.sp; umask 077; cat > /tmp/.sp' || exit 1
test/vmssh.sh "nohup sh -c 'sudo env SUNSHINE_AUTO=1 SUNSHINE_DISK=/dev/vda SUNSHINE_USER=tester SUNSHINE_PASS_FILE=/tmp/.sp SUNSHINE_HOSTNAME=sunshine-test SUNSHINE_TZ=Europe/Madrid SUNSHINE_FS=${1:-ext4} /usr/local/bin/sunshine-install; rm -f /tmp/.sp' > /tmp/inst.out 2>&1 &"
