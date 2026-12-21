# Fastfetch Sun aliases

This package ships the unmodified upstream Fastfetch binary and a small Bash
adapter at `/usr/bin/fastfetch`. The upstream binary lives at
`/usr/lib/sunshine-fastfetch/fastfetch`; all normal arguments and output are passed
through unchanged unless `--logo NAME` or `--logo=NAME` names an installed Sun
alias.

The adapter checks `FASTFETCH_LOGO_ALIAS_DIR` (default:
`/usr/share/sunshine/fastfetch/logos`) for `name.png`, then `name.txt`, using
ASCII case-insensitive names containing only letters, digits, `_` and `-`.
It converts a matched alias to an absolute file path and selects `auto` logo
rendering. An explicitly supplied non-auto `--logo-type` is preserved. Names
without an installed alias, path-like names and all unrelated arguments retain
upstream handling. The system Fastfetch config points at the current Sun logo
file directly, so the adapter does not need to parse or rewrite user config.

`fastfetch --list-logos` keeps the upstream list and appends the aliases present
on the system, including `SunshineOS` when its ASCII mark is installed. Use any
listed name with `fastfetch --logo NAME`; aliases are case-insensitive. The list
is built from installed files, so it only advertises logos that are actually
available on that Sun. The upstream `--list-logos autocompletion` mode keeps its
one-name-per-line output and appends the same aliases, so Fastfetch's Bash, Fish,
and Zsh completions can offer the Sun names without parsing the human-readable
list.

The adapter intentionally avoids patching Fastfetch internals. That keeps it
independent of upstream C source layout and permits the same argument boundary
to be tested against upstream releases from the first published 2.15.x release (2.15.0) through 2.72.0. The regular
package build tests the pinned upstream binary; run
`./test-upstream-compat.sh` to fetch, build and test the representative release
matrix (2.15.0, 2.30.0, 2.45.0, 2.50.0, 2.60.0 and 2.72.0). This networked
matrix is a maintainer test, not part of routine package builds.
