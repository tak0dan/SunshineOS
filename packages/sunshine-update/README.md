# sunshine-update moved

The package that is built and shipped is `packages/sunshine-update` in
[sunshineos-repo](https://github.com/tak0dan/sunshineos-repo). The former 0.9.0 copy kept here was merged into it
(commit `a5f19c2`; its packaging files are in `stage-a/` there). It could not be built from this
repository: a `.gitignore` entry `src/` had kept the engine sources out of git.

The current ISO profile in this repository does not install that standalone package. It copies the
`/usr/local/bin/sunshine-update` wrapper and runner into the target; the offline `sunshine-base`
archive owns `/usr/bin/sunshine-update-run` and `/usr/bin/sunshine-migrate`.

Kept here only: `trust/` (public trust material of 0.9.0, pinned to the earlier key) and its notes, `README-0.9.0.md`.
