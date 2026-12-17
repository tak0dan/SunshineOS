# sunshine-crypto-profile

Post-quantum key exchange protects traffic recorded today from being decrypted
later by a quantum computer, when **both ends** support it. These profiles say
how strongly this system insists on it.

```sh
sunshine-crypto status              # what is effective now (not what was asked)
sudo sunshine-crypto set hybrid     # default
sudo sunshine-crypto set strict --yes
sudo sunshine-crypto off            # remove every setting of ours
```

| profile | effect |
|---|---|
| `hybrid` | Post-quantum first, classical fallback. SSH and OpenSSL already do this upstream; the one change is GnuTLS. Never blocks a connection. |
| `strict` | Only post-quantum key exchange, TLS 1.3 only, for SSH client, SSH server, OpenSSL and GnuTLS. **Many websites and servers will fail, and SSH clients without it cannot log in.** |
| `strict-client` | Outgoing SSH is strict; everything else as `hybrid`. |
| `compat` | No post-quantum key exchange, for broken middleboxes. Weaker. |
| `off` | Nothing of ours on the system. |

`status` exits with 2 if a tool is broken or a strict or compat promise is not
met. `not protected` next to a preference means the installed tool cannot do it.

## What it changes

* links `ssh_config.d/10-sunshine-crypto.conf` and `sshd_config.d/10-sunshine-crypto.conf`;
* a marked block in `/etc/ssl/openssl.cnf` and `/etc/gnutls/config`;
* state in `/etc/sunshine-crypto`.

Only what a profile needs is wired. Every fragment is tested with the installed
tool first and the whole switch is undone if the system does not end up as
asked. A library that already has its own `ssl_conf` or `[overrides]` is never
touched. After openssh, openssl or gnutls upgrades a pacman hook tests again and
falls back to `hybrid` if needed. Removing the package runs `off`; before
downgrading it to 0.1.x run `off` yourself (if you already downgraded: delete the two
`10-sunshine-crypto.conf` links, the marked blocks and `/etc/sunshine-crypto`,
then restart sshd). An edited 0.1.x drop-in is left in place. After
merging a `.pacnew` of `openssl.cnf` or `gnutls/config`, run
`sudo sunshine-crypto revalidate`; do the same if the install ran without a
loopback network and `status` shows `not protected`.

`strict` asks for `--yes`, and it is tested against a real HTTPS server (archlinux.org, github.com): if HTTPS worked before
and does not with the profile, the switch is undone (`--skip-web-check` overrides; offline nothing can be compared). Undo: `sudo sunshine-crypto off`.

`strict` also ends TLS 1.2 and DTLS for OpenSSL programs. A system with its own
`KexAlgorithms` line refuses profiles that restrict SSH.

An earlier drop-in, or your `~/.ssh/config`, wins over these files (`status`
shows it). Programs that are already running keep their old settings.

## Not covered

No profile makes signatures post-quantum: host and user keys, certificates,
packages, Secure Boot, kernel modules. Also not covered: disks, VPNs, and
programs with their own crypto settings (browsers, Go, Java, rustls, NSS).

## Development

Profiles are data in `share/sunshine-crypto/profiles/`; the first line of each
fragment states the level it promises. Run `tests/run-in-docker.sh`; never run
`tests/test_system.py` on a real system. The static-fragments-plus-one-link
layout follows Canonical's crypto-config; no code is shared.
