# Repair mode (boot entry): the first console login opens the repair menu
case $- in *i*)
  if [ -z "${SUNSHINE_REPAIR_SHOWN:-}" ] && grep -qw sunshine.repair /proc/cmdline 2>/dev/null; then
    case $(tty) in /dev/tty[0-9]*|/dev/ttyS*) export SUNSHINE_REPAIR_SHOWN=1; sunshine-repair-mode ;; esac
  fi ;;
esac
