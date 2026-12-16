#!/usr/bin/env bash
# end-4's illogical-impulse is a separate project, not part of the distro: drop it from the list of packages the system tools manage.
f=${SUNSHINE_ROOT:-}/usr/share/sunshine/preinstalled.toml
[ -f "$f" ] && grep -q '^name = "illogical-impulse-' "$f" || exit 0
# the list is written one [[package]] block per blank-line separated paragraph
t=$(awk 'BEGIN{RS="";ORS="\n\n"} !/name = "illogical-impulse-/' "$f") && printf '%s\n' "$t" > "$f" || exit 1
echo "end-4 packages are no longer managed by the system tools"
