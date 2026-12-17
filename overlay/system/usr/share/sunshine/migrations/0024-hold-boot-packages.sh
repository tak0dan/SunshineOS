#!/usr/bin/env bash
# pacman asks before it removes a package the computer needs to start (HoldPkg). Missing names are added to the existing line;
# yours stay. A line "# sunshine: keep-holdpkg-as-is" anywhere in pacman.conf keeps the file as it is.
conf=${SUNSHINE_ROOT:-}/etc/pacman.conf
# whatever happens below: held packages that are only dependencies become explicit (a removal would stop at them)
[ -n "${SUNSHINE_ROOT:-}" ] || trap '/usr/local/bin/sunshine-hold-explicit 2>/dev/null || true' EXIT
[ -f "$conf" ] && ! grep -q '^[[:space:]]*# sunshine: keep-holdpkg-as-is' "$conf" || exit 0
cp -p "$conf" "$conf.sunshine-new" || exit 1
# the file is read twice: first for the names already held in [options], then to write the result
awk -v need="pacman glibc mkinitcpio grub btrfs-progs sunshine-base" '
  { sub(/\r$/, "") }
  FNR == 1 { section = ""; if (NR > 1) { n = split(need, w); for (i = 1; i <= n; i++) if (!(w[i] in have)) add = add " " w[i] } }
  /^[ \t]*\[/ { section = $0; gsub(/[ \t\r]/, "", section) }
  section == "[options]" && /^[ \t]*HoldPkg[ \t]*=/ {
    if (NR == FNR) { v = $0; sub(/^[^=]*=/, "", v); sub(/#.*/, "", v); n = split(v, a); for (i = 1; i <= n; i++) have[a[i]] = 1; found = 1; next }
    if (!done) { c = index($0, "#"); if (c && add != "") print substr($0, 1, c - 1) add " " substr($0, c); else print $0 add; done = 1; next }
  }
  NR == FNR { next }
  { print }
  !found && !done && section == "[options]" && /^[ \t]*\[/ { print "HoldPkg = " substr(add, 2); done = 1 }
' "$conf" "$conf" > "$conf.sunshine-new" || { rm -f "$conf.sunshine-new"; exit 1; }
if cmp -s "$conf" "$conf.sunshine-new"; then rm -f "$conf.sunshine-new"; exit 0; fi
mv -f "$conf.sunshine-new" "$conf" && echo "pacman now asks before removing packages the computer needs to start"
