#!/usr/bin/env bash
# CachyOS optimised repositories for this CPU (x86-64-v3/v4) through sunshine-repos, which checks the pinned key and the CPU level.
# Needs the internet: waits (exit 75) until it is there.
# args: id user home   (runs as root)
curl -fsI --max-time 8 https://archlinux.org >/dev/null 2>&1 || { echo "cachyos-repos: offline, waiting for the internet"; exit 75; }
exec /usr/local/bin/sunshine-repos enable cachyos
