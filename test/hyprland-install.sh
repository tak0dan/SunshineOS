#!/usr/bin/env bash
# Offline test of sunshine-hyprland-install with a fake target and a fake pacman (no root, no network): the mirrors are
# preferred over the offline repo, one blocking package costs a handful of transactions, the bulk error stays in the log, noisy hooks are masked.
# usage: test/hyprland-install.sh [script]
set -u
cd "$(dirname "$0")/.."
S=${1:-profile/airootfs/usr/local/bin/sunshine-hyprland-install}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/root/etc" "$T/root/tmp" "$T/pay/root" "$T/pay/repo"
printf '[options]\nArchitecture = auto\n[sunshine]\nServer = https://example.invalid\n[extra]\nServer = https://example.invalid\n' > "$T/root/etc/pacman.conf"
{ for i in $(seq 1 114); do echo "pkg$i"; done; echo gtksourceviewmm; echo darkly-bin; } > "$T/pay/packages.txt"
cat > "$T/bin/chroot" <<'FAKE'
#!/usr/bin/env bash
root=$1; shift
[ "$1" = timeout ] && shift 2   # the step bounds each pacman run with `timeout N`
[ "$1" = pacman ] || exit 0
case " $* " in *" -T "*) shift; for a; do [ "$a" = -T ] || [ "$a" = darkly-bin ] || echo "$a"; done; exit 0;; *" -Qq "*) echo darkly-bin; exit 0;; *" darkly-bin "*) echo darkly-bin >> "$T/touched";; esac
case " $* " in
  *" -S --needed "*)
    echo x >> "$T/transactions"
    cp "$root/tmp/pm-hypr.conf" "$T/conf"; ls -l "$root/tmp/sunshine-hypr-hooks" > "$T/hooks" 2>/dev/null
    case " $* " in *" gtksourceviewmm "*) echo "error: failed retrieving file 'gtksourceviewmm-1:3.91.1-2-x86_64.pkg.tar.zst' : The requested URL returned error: 404"; exit 1;; esac
    for a; do case $a in pkg[0-9]*) echo "$a" >> "$T/installed";; esac; done ;;
esac
exit 0
FAKE
printf '#!/bin/sh\nexit 0\n' > "$T/bin/rsync"; chmod +x "$T/bin/"*
sed "s|^PAY=.*|PAY=$T/pay|" "$S" > "$T/script"
T=$T PATH="$T/bin:$PATH" bash "$T/script" "$T/root" > "$T/out" 2>&1
fail=0; check() { local what=$1; shift; if "$@" >/dev/null 2>&1; then echo "ok   $what"; else echo "FAIL $what"; fail=1; fi; }
n=$(wc -l < "$T/transactions")
check "every other package is installed" test "$(sort -u "$T/installed" | wc -l)" = 114
check "only the culprit is reported" grep -qx 'failed packages: gtksourceviewmm' "$T/out"
check "one culprit costs at most 20 transactions (used $n)" test "$n" -le 20
check "the reason is in the install log" grep -q '404' "$T/root/var/log/sunshine/hyprland-install.log"
check "the first bulk output survives" grep -q ', 116 arguments, exit 1' "$T/root/var/log/sunshine/hyprland-pacman.log"
check "an installed package is not reinstalled (no downgrade)" test ! -e "$T/touched"
check "the offline repo comes last (upstream first)" test "$(grep '^\[' "$T/conf" | tr '\n' ' ')" = '[options] [sunshine] [extra] [sunshine-hypr] '
for h in 05-snap-pac-pre zz-snap-pac-post 90-packagekit-refresh 98-sunshine-state; do check "hook $h masked" grep -q "$h.hook -> /dev/null" "$T/hooks"; done
check "initramfs hook not masked" bash -c '! grep -q mkinitcpio "$1"' _ "$T/hooks"
check "temporary files removed" test ! -e "$T/root/tmp/sunshine-hypr-hooks" -a ! -e "$T/root/tmp/pm-hypr.conf"
exit $fail
