#!/usr/bin/env bash
# Publish the ISO from out/ to GitLab as ONE file (GitHub releases refuse files of 2 GiB or more, GitLab accepts up to 5 GB).
# The ISO goes into the project's package registry; a release then links it under a stable URL that always serves the newest ISO:
#   https://gitlab.com/<project>/-/releases/permalink/latest/downloads/sunshineos.iso      <- the website's download button
# Needs: a PUBLIC GitLab project that has a "main" branch, and a token with the "api" scope.
#   GITLAB_TOKEN=glpat-...  GITLAB_PROJECT=<user>/<project>  tools/release-gitlab.sh        (DRY=1 only prints what it would do)
set -euo pipefail
cd "$(dirname "$0")/.."
HOST=${GITLAB_HOST:-gitlab.com}
PROJECT=${GITLAB_PROJECT:?set GITLAB_PROJECT=<user>/<project>}
[ -n "${DRY:-}" ] || : "${GITLAB_TOKEN:?set GITLAB_TOKEN (personal access token, scope: api)}"
iso=$(ls -t out/*.iso 2>/dev/null | head -1); [ -n "$iso" ] || { echo "no ISO in out/ (run ./make-iso.sh)"; exit 1; }
name=$(basename "$iso"); ver=$(sed -E 's/^sunshineos-([0-9.]+)-.*/\1/' <<<"$name"); tag="v$ver"
enc=${PROJECT//\//%2F}; api="https://$HOST/api/v4/projects/$enc"
pkg="$api/packages/generic/sunshineos/$ver"
sha=$(sha256sum "$iso" | cut -d' ' -f1); echo "$sha  sunshineos.iso" > "out/$name.sha256"
run() { if [ -n "${DRY:-}" ]; then echo "DRY: $*"; else "$@"; fi; }
auth=(--header "PRIVATE-TOKEN: ${GITLAB_TOKEN:-<token>}")

echo "uploading $name ($(du -h "$iso" | cut -f1)) to $HOST/$PROJECT ..."
run curl --fail --show-error --progress-bar "${auth[@]}" --upload-file "$iso" "$pkg/$name" -o /dev/null
run curl --fail --show-error --silent "${auth[@]}" --upload-file "out/$name.sha256" "$pkg/sunshineos.iso.sha256" -o /dev/null

body=$(python3 - "$tag" "$ver" "$pkg/$name" "$pkg/sunshineos.iso.sha256" <<'PY'
import json,sys
tag,ver,iso,sha=sys.argv[1:]
print(json.dumps({"tag_name":tag,"ref":"main","name":"Sunshine OS "+ver,
 "description":"Download `sunshineos.iso` (single file). Verify with `sha256sum -c sunshineos.iso.sha256`.",
 "assets":{"links":[
  {"name":"sunshineos.iso","url":iso,"direct_asset_path":"/sunshineos.iso","link_type":"package"},
  {"name":"sunshineos.iso.sha256","url":sha,"direct_asset_path":"/sunshineos.iso.sha256","link_type":"other"}]}}))
PY
)
echo "creating release $tag ..."
run curl --fail --show-error --silent "${auth[@]}" --header "Content-Type: application/json" --data "$body" "$api/releases" -o /dev/null
echo "done. Stable download link (single file, newest release):"
echo "  https://$HOST/$PROJECT/-/releases/permalink/latest/downloads/sunshineos.iso"
