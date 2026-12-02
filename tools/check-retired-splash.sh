#!/usr/bin/env bash
# check-retired-splash.sh DIR: fails when DIR holds a file whose content is one of the retired splash files (tools/retired-splash.sha256:
# the Win11 splash, the five-ray sprite and the early Splash.qml versions). Recognised by content, so the current compatibility files that
# reuse the old names pass. The terminal logo animation (usr/share/sunshine/logo-anim) is a different consumer of the same pixel sprite and is not checked. Publishing scripts run this on what they are about to publish.
list=$(dirname "$0")/retired-splash.sha256; bad=0
while read -r sum f; do
  [ -n "$sum" ] || continue
  hit=$(find "$1" -type f -not -path '*/usr/share/sunshine/logo-anim/*' -exec sha256sum {} + 2>/dev/null | awk -v s="$sum" '$1 == s {print $2}')
  [ -z "$hit" ] || { echo "retired splash file ($f): $hit" >&2; bad=1; }
done < "$list"
exit $bad
