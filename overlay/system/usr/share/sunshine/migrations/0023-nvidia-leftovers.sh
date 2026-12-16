#!/usr/bin/env bash
# Systems that already lost the NVIDIA driver still carry its blacklist of nouveau and its initramfs modules: clean them up once.
# It uses the library, not sunshine-drivers: a tools sync can bring this script while an older package still owns that command.
here=$(dirname "$(realpath "$0")")
for lib in "$here"/../../../local/lib/sunshine/nvidia.sh "$here"/../../../lib/sunshine/nvidia.sh; do
  [ -r "$lib" ] && break
done
[ -r "$lib" ] || { echo "the NVIDIA library is not installed yet: tried again later"; exit 75; }
. "$lib"
nv_reconcile; rc=$?
if declare -f nv_rebuild_pending >/dev/null && nv_rebuild_pending || [ "$NV_CHANGED" -gt 0 ]; then nv_rebuild || rc=1; fi
exit $rc
