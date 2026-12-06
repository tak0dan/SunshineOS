#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
TARGET="$TMP/target"
mkdir -p "$TARGET/usr/bin" "$TARGET/etc" "$TARGET/home/testuser/.config/quickshell/ii" "$TARGET/home/noshell"
touch "$TARGET/usr/bin/sunshine4" "$TARGET/home/testuser/.config/quickshell/ii/shell.qml"
chmod +x "$TARGET/usr/bin/sunshine4"
cat > "$TARGET/etc/passwd" <<'EOF'
root:x:0:0:root:/root:/bin/bash
testuser:x:1000:1000:Test:/home/testuser:/bin/bash
noshell:x:1001:1001:No shell:/home/noshell:/bin/bash
nobody:x:65534:65534:Nobody:/:/usr/bin/nologin
EOF
mkdir "$TMP/bin"
cat > "$TMP/bin/chroot" <<'EOF'
#!/usr/bin/env bash
set -e
if [[ ${1:-} == --userspec=* ]]; then
  user=${1#--userspec=}; root=$2; shift 2
  printf '%s %s\n' "$user" "$*" >> "$CHROOT_LOG"
  exit 0
fi
root=$1; shift
case "$1" in
  pacman) exit 0 ;;
  test) exit 0 ;;
  *) exit 1 ;;
esac
EOF
chmod +x "$TMP/bin/chroot"
CHROOT_LOG="$TMP/chroot.log" PATH="$TMP/bin:$PATH" "$ROOT/profile/airootfs/usr/local/bin/sunshine-hyprland-addons" "$TARGET"
[[ $(wc -l < "$TMP/chroot.log") == 6 ]]
grep -Fq '1000:1000 /usr/bin/env HOME=/home/testuser USER=testuser LOGNAME=testuser /usr/bin/sunshine4 check desktop --shell /home/testuser/.config/quickshell/ii' "$TMP/chroot.log"
grep -Fq '1000:1000 /usr/bin/env HOME=/home/testuser USER=testuser LOGNAME=testuser /usr/bin/sunshine4 apply taskbar --shell /home/testuser/.config/quickshell/ii' "$TMP/chroot.log"
grep -Fq '1000:1000 /usr/bin/env HOME=/home/testuser USER=testuser LOGNAME=testuser /usr/bin/sunshine4 apply windowmode --shell /home/testuser/.config/quickshell/ii' "$TMP/chroot.log"
echo 'Sunshine4 installer applies only validated add-ons to real end-4 user shells'
