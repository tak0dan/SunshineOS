# Sunshine OS in Docker: compose the ISO and boot-test it

Nothing needs to be installed on the host except Docker with the compose plugin. The sources are fetched from GitHub **on every run**,
so the ISO is always built from the newest commit of the chosen branch.

| Channel | Where the compose file is | Builds from |
|---|---|---|
| **Stable testing** | here (`SunshineOS`, `docker/`) | `main` of SunshineOS and sunshineos-repo |
| **Rolling release** | `SunshineOS_Development-Testing`, `iso-rolling/` | the development branch of both |

```
cd docker
docker compose run --rm --build iso            # -> output/sunshineos-<date>-x86_64.iso, SHA256SUMS, build-info.json
docker compose run --rm --build boot-test      # -> output/boot-test/report.json and screenshots; exit code 0 = passed
```

* Builds and the `iso` container use the host network, like `build.sh`.
* `FAST=1` makes a test build (light compression). `ZSTD_LEVEL=15` is the default and what releases use.
* `SUNSHINE_REF` / `TOOLS_REF` accept a branch, a tag or a full commit hash. `build-info.json` records the commits that were built.
* Needs about 30 GB of free space. The `cache` volume keeps downloads and built packages; a package is rebuilt when its version changes.
  `docker compose down -v` starts from nothing.
* The `iso` container is **privileged** (mkarchiso mounts filesystems). It does not get the host's Docker socket: `docker-shim` runs
  the build scripts' container steps inside the builder itself.
* `boot-test` uses `/dev/kvm`. It checks that GRUB draws its menu under UEFI, that the live system reaches the graphical target with no
  failed unit, and that the desktop draws. It does not test the installer: use `test/install-test.sh` for that.
* Release numbering uses the maintainer's local `ANCHOR` file, so publishing (`tools/release-github.sh`) stays outside the container.
