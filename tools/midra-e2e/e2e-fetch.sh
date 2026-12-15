set -e
. repo/profile/airootfs/usr/local/lib/sunshine/midra-lib.sh
export MIDRA_SHARE=$PWD/repo/profile/airootfs/usr/share/sunshine/midra
s=$(date +%s)
t=$(midra_get_stage3 $PWD/fetch)
echo "VERIFIED $t in $(( $(date +%s)-s ))s"
docker import "$t" midra-stage3:test
