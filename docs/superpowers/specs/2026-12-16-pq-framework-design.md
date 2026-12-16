# Post-quantum profiles (sunshine-crypto-profile 0.2)

Research: `research/140..143` in the elephant workspace. Layout idea (static
fragments, one `current` link) from canonical/crypto-config; no code copied.

## Profiles
One directory per profile, four native fragments each. Each fragment starts with
`# sunshine-crypto level: required|preferred|classical|any`. The level drives
validation and status. A fragment without directives is inert: nothing is wired.

| profile | ssh | sshd | openssl | gnutls |
|---|---|---|---|---|
| hybrid (default) | upstream | upstream | upstream | hybrid groups first |
| strict | PQ only | PQ only | PQ only | PQ only |
| strict-client | PQ only | upstream | upstream | hybrid first |
| compat | no PQ | upstream | no PQ | upstream |
| off | nothing of ours on the system | | | |

SSH lists are only ever subtracted (`KexAlgorithms -pattern`), so a removed or
new algorithm name never stops ssh from starting.

## Switching
1. Copy the profile to `/etc/sunshine-crypto/<name>.<random>`.
2. Test every non-inert fragment with the installed tool (ssh -G, sshd -T, a
   localhost TLS handshake). Failure: `preferred` backend is skipped, any other
   level aborts with nothing changed.
3. Flip `current`, wire, test the real system configuration, else restore all.

Wiring: `ssh_config.d` / `sshd_config.d` links into `current/`; one marked block
in `openssl.cnf` (`.include`) and in `gnutls/config` (a copy, no include exists).
The copies in `/etc` keep links valid if the package is removed without scripts
or `/var` is rolled back (a dangling sshd Include stops sshd).

## Safety
- A profile that restricts sshd needs `--yes`.
- `status` probes the effective system, never the profile files. Exit 2 on mismatch.
- pacman hook: unwire, apply again; on failure fall back to hybrid. If the
  system's own configuration is broken, leave everything as it was.
- Package removal runs `off`. Lock file, atomic writes, rollback on any signal.
- Migration from `95-sunshine-pqc.conf`: prefer-hybrid to hybrid,
  require-hybrid to strict-client (never adds a server restriction), none to hybrid.

## Not covered
Signatures, certificates, host and user keys, packages, Secure Boot, disks, VPN,
programs with their own crypto settings (Go, Java, rustls, browsers, NSS).
