#!/usr/bin/env bash
# Runs inside the builder container before mkarchiso: fetches the complete profile transaction in one pacman run so configured
# ParallelDownloads can work. If that transaction fails, it retries package-by-package so one bad mirror/package is isolated.
set -u
CONF=/profile/pacman.conf
pacman --config "$CONF" -Sy --noconfirm >/dev/null 2>&1 || pacman --config "$CONF" -Sy --noconfirm
mapfile -t PKGS < <(grep -v '^\s*#' /profile/packages.x86_64 | grep -v '^\s*$')
total=${#PKGS[@]}; n=0; failed=()
if pacman --config "$CONF" -Sw --noconfirm --needed --disable-download-timeout "${PKGS[@]}" >/tmp/prefetch-bulk.log 2>&1; then
  echo "prefetch: all $total profile packages cached in one transaction"
  exit 0
fi
echo "prefetch: bulk download failed; isolating packages and retrying individually"
grep -i -m3 'error' /tmp/prefetch-bulk.log | cut -c1-160 || true
for p in "${PKGS[@]}"; do
  n=$((n + 1))
  ok=0
  for try in 1 2 3; do
    if pacman --config "$CONF" -Sw --noconfirm --needed --disable-download-timeout "$p" >/tmp/prefetch.log 2>&1; then ok=1; break; fi
    echo "[$n/$total] $p: attempt $try failed, retrying in 10 s (3 tries) ($(grep -m1 -i 'error' /tmp/prefetch.log | cut -c1-90))"
    sleep 10
  done
  if [ $ok = 1 ]; then echo "[$n/$total] $p ok"; else echo "[$n/$total] $p FAILED"; failed+=("$p"); fi
done
if [ ${#failed[@]} -gt 0 ]; then echo "prefetch: failed packages: ${failed[*]}"; exit 1; fi
echo "prefetch: all $total packages cached"
