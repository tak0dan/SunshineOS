# Repair mode (boot entry): the first console login opens the repair menu
if status is-interactive; and not set -q SUNSHINE_REPAIR_SHOWN; and grep -qw sunshine.repair /proc/cmdline 2>/dev/null; and string match -qr '^/dev/tty' -- (tty)
    set -gx SUNSHINE_REPAIR_SHOWN 1
    sunshine-repair-mode
end
