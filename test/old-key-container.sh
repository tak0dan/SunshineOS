#!/usr/bin/env bash
# Real run (not a unit test) of the recovery for an installation that trusts only the revoked 2026-C key:
# `sunshine-update --repair-current-repo-trust` against the PUBLIC repo-2026d channel, with real pacman, pacman-key and gpg
# in a disposable Arch container. Needs docker and network; it reads no private key (only the published sunshine.gpg files).
#   test/old-key-container.sh [path/to/repo-keys-checkout]     (default: ../../repos/repo-keys next to this tree)
# Expected: pacman -Sy fails before ("key D529... is unknown"), succeeds after, and a second run is a no-op. Task 12.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
rk=${1:-$here/../../repos/repo-keys}
[ -x "$rk/bin/repo-keys" ] || { echo "repo-keys checkout not found: $rk" >&2; exit 2; }
inner=$(mktemp); trap 'rm -f "$inner"' EXIT
cat > "$inner" <<'IN'
set -u
fail() { echo "FAIL: $*"; exit 1; }
pacman -Sy --noconfirm --needed python gnupg curl >/dev/null 2>&1 || fail "cannot install the tools"
CU=https://github.com/tak0dan/sunshineos-repo/releases/download
D=D529E172B85954614BE625CDA74372511A583EBA
pacman-key --init >/dev/null 2>&1 || fail "pacman-key --init"
mkdir -p /w && cd /w
curl -fsSL $CU/repo-2026c/sunshine.gpg -o c.gpg && curl -fsSL $CU/repo-2026d/sunshine-trusted -o d-trusted || fail "download"
CF=$(gpg --with-colons --show-keys c.gpg | awk -F: '$1=="fpr"{print $10; exit}')
[ "$CF" != "$D" ] || fail "channel C and D share a key"
pacman-key --add c.gpg && pacman-key --lsign-key "$CF" >/dev/null 2>&1
install -Dm644 /dev/null /etc/repo-keys/sunshine.pins; echo "$CF" > /etc/repo-keys/sunshine.pins
install -Dm755 /src/repo-keys/bin/repo-keys /usr/bin/repo-keys
install -Dm755 /src/SunshineOS/pkgs/sunshine-update/sunshine-update /usr/bin/sunshine-update
install -Dm644 d-trusted /usr/share/pacman/keyrings/sunshine-2026-trusted
printf '[sunshine]\nSigLevel = Required DatabaseRequired TrustedOnly\nServer = %s/repo-2026d\n' "$CU" >> /etc/pacman.conf
pacman -Sy --noconfirm >/dev/null 2>&1 && fail "pacman synced before the repair: the old state is not reproduced"
echo "ok: before the repair the database is refused"
sunshine-update --repair-current-repo-trust >/dev/null 2>&1 || fail "the repair failed"
pacman -Sy --noconfirm >/dev/null 2>&1 || fail "pacman cannot sync after the repair"
echo "ok: after the repair pacman syncs the signed database"
sunshine-update --repair-current-repo-trust >/dev/null 2>&1 || fail "the second repair failed"
echo "ok: the repair can be repeated"
IN
docker run --rm --network host -v "$rk":/src/repo-keys:ro -v "$here":/src/SunshineOS:ro -v "$inner":/inner.sh:ro archlinux:latest bash /inner.sh
