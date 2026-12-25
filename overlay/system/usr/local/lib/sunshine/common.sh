# Shared start of the Sunshine shell tools (source it right after `set ...`):
#   . "$(dirname "$(readlink -f "$0")")/../lib/sunshine/common.sh"
# 1. the look of the tools (ui.sh: sec / ok / bad / loc / t / colours ...). Without ui.sh (a minimal system, the test harness) plain
#    fallbacks with the same names are defined, so a tool never needs its own copy of them.
# 2. SUDO: empty for root, "sudo" for everyone else (use as `$SUDO command`).
# SUN_UI may point at another ui.sh (set it BEFORE sourcing; default /usr/local/lib/sunshine/ui.sh).
# shellcheck disable=SC2034 # the fallback colour names mirror ui.sh even when a tool does not use all of them
[ -n "${SUN_COMMON_LOADED:-}" ] && return 0; SUN_COMMON_LOADED=1
if [ -r "${SUN_UI:-/usr/local/lib/sunshine/ui.sh}" ]; then
  . "${SUN_UI:-/usr/local/lib/sunshine/ui.sh}"
else
  sec() { echo "* $*"; }
  ok() { echo "+ $*"; }
  bad() { echo "x $*"; }
  loc() { printf '%s' "$*"; }
  t() { printf '%s' "${2:-$1}"; }
  sun_wait() { local o=$2; shift 2; "$@" >"$o" 2>&1; }
  cozy_done() { :; }
  sun_banner() { :; }
  sun_success_anim() { :; }
  Y=; G=; R=; B=; N=
fi
# a library older than this tool (a half-updated system) lacks the newer blocks: plain stand-ins, so a repair tool never dies on a missing function
declare -F sun_sec >/dev/null || sun_sec() { printf '\n* %s\n' "$*"; }
declare -F sun_item >/dev/null || sun_item() { local m; case $1 in ok) m=+;; bad) m=x;; warn) m='!';; fixed) m='~ fixed:';; *) m=i;; esac; shift; printf '  %s %s\n' "$m" "$*"; }
declare -F sun_bullet >/dev/null || sun_bullet() { printf '  - %s\n' "$*"; }
SUDO=; [ "$(id -u)" -ne 0 ] && SUDO=sudo
