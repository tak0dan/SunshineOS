# WSL root filesystem and Docker builder

**Owner decision:** `sunshineos-wsl-build.sh`, `docker/` in this repo.

## What

- Rebuild the WSL rootfs, run `test/wsl-static.sh` and `test/wsl-smoke.sh`, look at the screenshot, test on real Windows (`wsl --import`).
- Docker Compose ISO builder up to date with the current package set; boot-test script.

## State

Static checks pass; builds not rerun since the earlier fixes.

## Done when

Artifacts built, smoke-tested and published.

[← task hub](README.md)
