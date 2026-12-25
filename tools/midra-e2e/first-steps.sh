#!/bin/bash
# The first Midra steps on the REAL Gentoo stage3, in ONE throwaway container (no disks, no VM, no ISO):
#   1. midra_get_stage3: signed index, detached signature, signed DIGESTS bound to the file name (pinned fingerprints)
#   2. docker import = unpacking the verified tarball
#   3. in the container: portage_conf, sync (signed webrsync), profile, binhost (binrepos.conf), precheck (emerge --getbinpkg --pretend of the whole set)
# usage: tools/midra-e2e/first-steps.sh [WORKDIR]      ends by deleting the container, the image and the download.
set -uo pipefail
here=$(cd "$(dirname "$0")/../.." && pwd); lib=$here/profile/airootfs/usr/local/lib/sunshine
W=${1:-$(mktemp -d /var/tmp/midra-first-steps.XXXXXX)}; IMG=midra-first-steps:test; C=midra-first-steps-run
cleanup() { docker rm -f "$C" >/dev/null 2>&1; docker rmi -f "$IMG" >/dev/null 2>&1; rm -rf "$W"; }
trap cleanup EXIT
export MIDRA_SHARE=$here/profile/airootfs/usr/share/sunshine/midra
. "$lib/midra-lib.sh"
s=$(date +%s)
tb=$(midra_get_stage3 "$W/fetch") || { echo "FAIL stage3 verification"; exit 1; }
echo "PASS stage3 verified: $(basename "$tb") $(du -h "$tb" | cut -f1) in $(( $(date +%s)-s ))s"
docker import "$tb" "$IMG" >/dev/null || { echo "FAIL import"; exit 1; }
rm -f "$tb"
docker run -d --name "$C" --memory 2g --cpus 2 -v "$lib":/mnt/midra:ro "$IMG" sleep 3600 >/dev/null
d() { docker exec "$C" "$@"; }
d bash -c 'mkdir -p /usr/local/lib/sunshine && cp /mnt/midra/midra-*.sh /usr/local/lib/sunshine/ && printf "MIDRA_USER=alice\nCPU_FLAGS=\"avx2\"\nMAKEOPTS=\"-j2\"\nJOBS=1\nBOOT_MODE=uefi\nLUKS=0\n" > /root/.midra-install.env'
rc=0
for step in portage_conf sync profile binhost precheck; do
  t=$(date +%s)
  if nice -n 19 docker exec "$C" bash /usr/local/lib/sunshine/midra-chroot.sh "$step" >"$W/$step.out" 2>&1; then echo "PASS step $step ($(( $(date +%s)-t ))s)"
  else echo "FAIL step $step"; tail -15 "$W/$step.out"; d tail -20 /var/log/sunshine-midra.log; rc=1; break; fi
done
d bash -c 'echo "--- profile:"; readlink /etc/portage/make.profile; echo "--- binrepos.conf:"; cat /etc/portage/binrepos.conf/*.conf; echo "--- plan:"; grep -c "^\[binary" /var/lib/sunshine/midra/plan.txt; grep -c "^\[ebuild" /var/lib/sunshine/midra/plan.txt; grep "^\[ebuild" /var/lib/sunshine/midra/plan.txt | head -20; tail -3 /var/lib/sunshine/midra/plan.txt' 2>&1
exit $rc
