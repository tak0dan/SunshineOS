# Unattended mode is off by default and must defer (exit 3) without touching anything; when switched on, blocking Arch news still defers it.
before=$(pacman -Q | md5sum)
run sunshine-update --unattended
ok_if off_defers "off by default: deferred with exit 3" [ "$RC" = 3 ]
ok_if off_untouched "no package changed" [ "$(pacman -Q | md5sum)" = "$before" ]
ok_if journal "the deferral is journaled" a_journal 'policy'
