# Fault: the package cache volume (tmpfs 40M, see 08-disk-full.docker) is full of old package versions; paccache is not installed (a missing command too).
i=0; while head -c 3M /dev/urandom > /var/cache/pacman/pkg/old-$i-1.0-1-any.pkg.tar.zst 2>/dev/null; do i=$((i+1)); [ $i -lt 40 ] || break; done
before=$(df --output=avail -B1M /var/cache/pacman/pkg | tail -1 | tr -d ' ')
run sunshine-health --fix --yes --only package-cache
after=$(df --output=avail -B1M /var/cache/pacman/pkg | tail -1 | tr -d ' ')
ok_if repaired "space was freed on the full volume ($before -> $after MiB)" [ "$after" -gt "$((before+10))" ]
ok_if clean "no 'command not found' for paccache" a_no_raw_errors
ok_if strategy "a fallback pruned the cache although paccache is absent" a_strategy 'prune|keep|paccache'
ok_if installed_pkg_kept "cached copies of the installed packages are kept (rollback needs them)" [ -f /var/cache/pacman/pkg/linux-7.0.0-1-any.pkg.tar.zst ]
ok_if journal "journaled" a_journal
