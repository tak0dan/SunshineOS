set -e
cd $MIDRA_WORK
docker export midra-e2e > tree.tar
docker run --rm --memory 2g -v $PWD:/w midra-stage3:test sh -c 'rm -rf /t; mkdir /t && tar xf /w/tree.tar -C /t --exclude=./proc/* --exclude=./sys/* --exclude=./dev/* && : > /t/etc/machine-id; mke2fs -q -t ext4 -d /t /w/disk.img 12G && ls /t/boot'
rm -f tree.tar
