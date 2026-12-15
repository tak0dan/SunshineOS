#!/usr/bin/env bash
# Before sunshine-base 0.9-54 the check 20-migrate-wrappers failed whenever a wrapper (sunshine-app-*) was deliberately left installed
# because it has an install script or owns files, and a failed check stops the whole update before the package that fixes it can be
# installed. Here the one three-line check is replaced by a version that ignores only those "left installed" notes; the package brings
# its own corrected files back at the same update. Only the exact shipped text is replaced, and only on a base older than 0.9-54.
R=${SUNSHINE_ROOT:-}
SINCE=0.9-54
H=$R/usr/lib/sunshine/pre-update.d/20-migrate-wrappers
command -v pacman >/dev/null && pacman -Qq sunshine-base >/dev/null 2>&1 || exit 0
[ "$(vercmp "$(pacman -Q sunshine-base | cut -d' ' -f2)" "$SINCE")" -lt 0 ] || exit 0
[ -f "$H" ] && [ ! -L "$H" ] || exit 0
printf '%s\n' '#!/usr/bin/env bash' '# Outside pacman: remove obsolete wrappers before the next update'"'"'s resolver runs.' 'exec /usr/lib/sunshine/migrate-wrappers' | cmp -s - "$H" || exit 0
cat > "$H.new" <<'HOOK'
#!/usr/bin/env bash
# Outside pacman: remove obsolete wrappers before the next update's resolver runs.
# A wrapper that is deliberately left installed is a note, not a failure; anything else still stops the update.
out=$(/usr/lib/sunshine/migrate-wrappers 2>&1); rc=$?
[ -z "$out" ] || printf '%s\n' "$out" >&2
[ "$rc" = 0 ] && exit 0
printf '%s\n' "$out" | grep -qvE 'left installed$|^Replace obsolete wrappers:|^Retain installed packages:' || exit 0
exit "$rc"
HOOK
chmod 755 "$H.new" && mv -f "$H.new" "$H"
echo "the wrapper check no longer stops updates for wrappers that stay installed"
exit 0
