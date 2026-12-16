#!/bin/sh
# Run the whole suite in throwaway containers. Never run test_system.py on a real system.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
for distro in arch debian; do
  docker build -q -t "sunshine-crypto-test:$distro" - <"$here/tests/Dockerfile.$distro" >/dev/null
  echo "== $distro"
  docker run --rm --network none -v "$here:/src:ro" -e SUNSHINE_CRYPTO_CONTAINER=1 "sunshine-crypto-test:$distro" sh -ec '
    cp -r /src/bin /src/lib /src/share /usr/
    mkdir -p /run/sshd
    cd /src/tests && python3 -B -m unittest discover -q'
done
