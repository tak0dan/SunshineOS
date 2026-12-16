# Post-quantum profiles: plan

Spec: `docs/superpowers/specs/2026-12-16-pq-framework-design.md`.
All under `pkgs/sunshine-crypto-profile/`. Tests run only in throwaway containers:
`tests/run-in-docker.sh` (Arch; Debian 12 for older OpenSSH/OpenSSL/GnuTLS).

- [ ] 1. Tests first: `tests/test_units.py` (files, levels, legacy), `tests/test_system.py` (CLI against real tools); watch them fail.
- [ ] 2. `lib/sunshine-crypto/sunshine_crypto/{files,probes,backends,manager}.py`, thin `bin/sunshine-crypto`.
- [ ] 3. Static fragments in `share/sunshine-crypto/profiles/`.
- [ ] 4. PKGBUILD, `.install`, pacman hook, README; update `test/smoke.sh`.
- [ ] 5. Package build, install, upgrade from 0.1.0, removal in a container.
- [ ] 6. Two testers try to break it; fix; write research report.

Review focus: no default action may restrict SSH; every failure leaves either the
old state or upstream defaults; nothing we do not own is overwritten or deleted.
