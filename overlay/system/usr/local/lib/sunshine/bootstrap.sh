# Sunshine bootstrap (L0): the first line of every shell tool. POSIX sh. A tool never dies on "No such file" from a failed source.
#   . "$(dirname "$(readlink -f "$0")")/../lib/sunshine/bootstrap.sh" 2>/dev/null || { sunshine-selfheal repair --only sunshine-base >/dev/null 2>&1; . "$(dirname "$(readlink -f "$0")")/../lib/sunshine/bootstrap.sh" || exit 4; }
#   sc_need common.sh          source a library of this directory; restored first when it is missing; exit 4 with the recovery commands when that fails
#   sc_require CMD [PACKAGE]   0 when CMD exists; else installs the providing package (root, online) or prints it; returns 1
# A missing library is restored by `sunshine-selfheal repair --path FILE`; when selfheal is missing too, by the embedded repair below, which takes the
# file from the fallback payload (framework.tar.zst: the installed copy, the /var/lib copy, the live medium) after checking the payload against ROOT.sha256.
# Test seam: SUN_ROOT is a fake root.
SC_ROOT=${SUN_ROOT:-}
# shellcheck disable=SC3028
SC_DIR=$(cd "$(dirname "${BASH_SOURCE:-$0}")" 2>/dev/null && pwd)
sc_msg() { printf '%s\n' "$*" >&2; }
sc_fail() { # what is missing: the exact commands, then exit 4 (a tool that cannot go on)
  sc_msg "sunshine: $1 is missing and could not be restored."
  sc_msg "  restore:  sudo pacman -S sunshine-base          (or: sudo sunshine-selfheal repair)"
  sc_msg "  offline:  sudo pacman -U /var/cache/pacman/pkg/sunshine-base-*.pkg.tar.zst     or boot the Sunshine live medium and run: sunshine-rescue"
  exit 4
}
sc_embedded_repair() { # usr/lib/sunshine/FILE: extract one member of a trusted payload copy
  _p=$1; _root=$SC_ROOT/usr/share/sunshine/integrity/ROOT.sha256
  for _t in "$SC_ROOT/usr/share/sunshine/fallback/framework.tar.zst" "$SC_ROOT/var/lib/sunshine/fallback/framework.tar.zst" "$SC_ROOT/run/archiso/bootmnt/sunshine/payload/framework.tar.zst" "${SUNSHINE_PAYLOAD:-/nonexistent}/framework.tar.zst"; do
    [ -f "$_t" ] || continue
    _want=$(sed -n 's/^\([0-9a-f]\{64\}\)  framework.tar.zst$/\1/p' "$_root" 2>/dev/null | head -1)
    [ -n "$_want" ] && [ "$(sha256sum "$_t" | cut -d' ' -f1)" = "$_want" ] || continue
    _tmp="$SC_ROOT/$_p.sc.$$"
    if tar -xOf "$_t" "$_p" > "$_tmp" 2>/dev/null && [ -s "$_tmp" ]; then
      chmod "$(tar -tvf "$_t" "$_p" 2>/dev/null | grep -q '^-rwx' && echo 755 || echo 644)" "$_tmp" && mv -f "$_tmp" "$SC_ROOT/$_p" && return 0
    fi
    rm -f "$_tmp"
  done
  return 1
}
sc_heal() { # usr/lib/sunshine/FILE
  if command -v sunshine-selfheal >/dev/null 2>&1; then sunshine-selfheal repair --quiet --path "$1" >/dev/null 2>&1; fi
  [ -e "$SC_ROOT/$1" ] || sc_embedded_repair "$1"
}
sc_need() {
  _f=$SC_DIR/$1
  [ -r "$_f" ] || sc_heal "${_f#"$SC_ROOT"/}"
  [ -r "$_f" ] || sc_fail "$_f"
  if [ "$1" = common.sh ]; then   # common.sh loads ui.sh and its style data: a missing companion is restored with it
    for _c in ui.sh ui-style.conf sunshine_ui.py i18n.py; do [ -e "$SC_DIR/$_c" ] || sc_heal "${SC_DIR#"$SC_ROOT"/}/$_c"; done
  fi
  # shellcheck disable=SC1090
  . "$_f"
}
sc_require() {
  command -v "$1" >/dev/null 2>&1 && return 0
  command -v sunshine-selfheal >/dev/null 2>&1 && { sunshine-selfheal need-cmd "$1" "${2:-}" --install >&2; command -v "$1" >/dev/null 2>&1; return; }
  sc_msg "sunshine: \"$1\" is missing${2:+; it is provided by the package $2: sudo pacman -S $2}"
  return 1
}
