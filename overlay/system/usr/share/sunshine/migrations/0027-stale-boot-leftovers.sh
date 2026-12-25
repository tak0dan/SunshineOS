#!/usr/bin/env bash
# Leftovers of older installs that made "grub-mkconfig" print errors or stop during an upgrade. Everything is proven before it is touched and
# copied to /var/lib/sunshine/migration-backup/0027-DATE/ first; safe to run twice.
#  1. /etc/grub.d/05_galaxy_anim: a hand-made GRUB-syntax animation dropped into grub.d (no package owns it). grub-mkconfig runs grub.d files with
#     the shell, so it prints "terminal_output: command not found" and "[: -lt: unary operator expected" on every run. Taken out only when no package
#     owns it AND it has no interpreter line, starts with GRUB-only commands (terminal_output) and defines the function galaxy_anim.
#  2. /etc/grub.d/15_sunshine_bootguard written by an older "sunshine-bootguard enable" (it ran /usr/local/bin/sunshine-bootguard and could stop
#     grub-mkconfig): rewritten to the current form, only when it is exactly one of the known old forms.
#  3. /usr/local/bin/sunshine-* symbolic links to the same name in /usr/bin that a package owns: the old installer made them; a tool started
#     through such a link used to look for its library in /usr/local/lib/sunshine. They only duplicate the packaged tool, so they go.
#  Other files in /usr/local/bin (installer-era scripts without a packaged twin) are not touched.
[ -d /run/archiso ] && exit 0
ROOT=${SUNSHINE_ROOT:-}                                  # test hook: a fake root
PACMAN=${SUNSHINE_PACMAN:-pacman}                        # test hook: a stand-in for "pacman -Qo"
G=$ROOT/etc/grub.d; B=$ROOT/usr/local/bin
KEEP=$ROOT/var/lib/sunshine/migration-backup/0027-$(date +%Y%m%d-%H%M%S)
owned() { "$PACMAN" -Qo -- "${1#"$ROOT"}" >/dev/null 2>&1; }
save() { mkdir -p "$KEEP/$(dirname "${1#"$ROOT"/}")" && cp -a "$1" "$KEEP/${1#"$ROOT"/}"; }   # copy first; the caller removes only after this succeeded
did=0; rc=0

f=$G/05_galaxy_anim
if [ -f "$f" ] && ! owned "$f"; then
  if ! head -n1 "$f" | grep -q '^#!' && grep -Eq '^(terminal_output|insmod|set gfxpayload)[[:space:]]' "$f" && grep -q 'function galaxy_anim' "$f"; then
    if save "$f" && rm -f "$f"; then echo "05_galaxy_anim (a GRUB script that grub.d cannot run) moved to $KEEP"; did=1; else echo "could not move $f"; rc=1; fi
  fi
fi

f=$G/15_sunshine_bootguard
if [ -f "$f" ] && ! owned "$f"; then
  old1=$'#!/bin/sh\n[ -x /usr/local/bin/sunshine-bootguard ] || exit 0\nexec /usr/local/bin/sunshine-bootguard grub-snippet'
  old2=$'#!/bin/sh\n[ -x /usr/bin/sunshine-bootguard ] || exit 0\nexec /usr/bin/sunshine-bootguard grub-snippet'
  cur=$(cat "$f")
  if [ "$cur" = "$old1" ] || [ "$cur" = "$old2" ]; then
    new='#!/bin/sh
# grub-mkconfig stops at the first grub.d script that fails: this one never does
[ -x /usr/bin/sunshine-bootguard ] || exit 0
/usr/bin/sunshine-bootguard grub-snippet 2>/dev/null
exit 0'
    if save "$f" && printf '%s\n' "$new" > "$f.new" && chmod 755 "$f.new" && mv -f "$f.new" "$f"; then echo "15_sunshine_bootguard rewritten so it can never stop grub-mkconfig (old one in $KEEP)"; did=1; else rm -f "$f.new"; echo "could not rewrite $f"; rc=1; fi
  fi
fi

for l in "$B"/sunshine-*; do
  [ -L "$l" ] || continue
  n=$(basename "$l")
  [ "$(readlink "$l")" = "/usr/bin/$n" ] || continue
  [ -e "$ROOT/usr/bin/$n" ] && owned "$ROOT/usr/bin/$n" || continue      # only a link to a tool that a package really ships
  if save "$l" && rm -f "$l"; then did=1; echo "duplicate link /usr/local/bin/$n removed (copy in $KEEP)"; else echo "could not remove $l"; rc=1; fi
done
[ "$did" = 1 ] || echo "nothing to clean"
exit $rc
