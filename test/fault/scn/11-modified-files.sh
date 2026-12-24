# Fault: a packaged file modified, another deleted (sunshine-base). Expect: detected and restored from the cache with a matching hash.
echo "# tampered" >> /usr/bin/sunshine-fix; rm -f /usr/bin/sunshine-sanity
want=$(bsdtar -xOf /var/cache/pacman/pkg/sunshine-base-0.9.9-1-any.pkg.tar.zst usr/bin/sunshine-fix | sha256sum | cut -d' ' -f1)
if command -v sunshine-selfheal >/dev/null; then run sunshine-selfheal repair; else run sunshine-health --fix --yes --deep --only changed-files; fi
ok_if repaired "modified file restored to the packaged content" bash -c "[ \"\$(sha256sum /usr/bin/sunshine-fix | cut -d' ' -f1)\" = $want ]"
ok_if repaired_deleted "deleted file restored" [ -x /usr/bin/sunshine-sanity ]
ok_if strategy "restored from the pacman cache (rung 1)" a_strategy cache
ok_if journal "journaled" a_journal sunshine-fix
