# runs in the host: container test of the chroot steps on the real, signature-verified stage3
set -u
R=${R:-$PWD/repo/profile/airootfs/usr/local/lib/sunshine}
STEPS=${STEPS:-"portage_conf sync profile binhost kernel boot_tools network user services sddm update_tools"}
docker rm -f midra-e2e >/dev/null 2>&1
docker run -d --name midra-e2e --memory 2g --memory-swap 2g -v $R:/mnt/midra:ro midra-stage3:test sleep infinity >/dev/null
d() { docker exec "$@"; }
d midra-e2e bash -c 'mkdir -p /usr/local/lib/sunshine /boot/efi && cp /mnt/midra/midra-*.sh /usr/local/lib/sunshine/ && echo "\$6\$x\$y" > /root/.midra-hash && cat > /root/.midra-install.env <<E
MIDRA_USER=alice
MIDRA_HASHFILE=/root/.midra-hash
CPU_FLAGS="avx2 sse4_2"
MAKEOPTS="-j2"
JOBS=1
BOOT_MODE=uefi
BOOT_DISK=
LUKS=0
E
cp /etc/resolv.conf /etc/resolv.conf.bak 2>/dev/null; true'
for s in $STEPS; do
  t0=$(date +%s)
  d midra-e2e bash /usr/local/lib/sunshine/midra-chroot.sh $s > step-$s.log 2>&1; rc=$?
  echo "STEP $s rc=$rc $(( $(date +%s)-t0 ))s"
  [ $rc = 0 ] || { tail -5 step-$s.log; d midra-e2e tail -25 /var/log/sunshine-midra.log; break; }
done
