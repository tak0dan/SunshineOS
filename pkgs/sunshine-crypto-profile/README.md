# SunshineOS Crypto Profiles

This package provides an opt-in SSH key-exchange policy for Arch-based Sunshine Suns. It does not change package-signing keys, TLS certificate trust, Secure Boot, disk encryption, or SSH server settings.

Hybrid key exchange can protect SSH traffic recorded today from later decryption by a cryptographically capable quantum computer, when the peer negotiates the same hybrid method. It does not make SSH host keys, signatures, repositories, or other network applications post-quantum.

```sh
sudo sunshine-crypto set prefer-hybrid
sudo sunshine-crypto set require-hybrid
sudo sunshine-crypto set automatic
sunshine-crypto status
```

`automatic` removes the Sunshine-owned SSH client drop-in and uses the installed OpenSSH defaults. `prefer-hybrid` uses OpenSSH's `^` list operator to move supported hybrid exchanges to the front of the live default list. This preserves current and future default fallbacks without copying a version-specific list into the Sunshine config. Algorithms reported as implemented by OpenSSH but disabled by its active defaults stay disabled. `require-hybrid` permits only hybrid exchanges that the installed client supports and enables; connections to peers without a common hybrid exchange fail. It does not claim that every connection or application uses PQC.

The manager detects algorithms from the installed `ssh` binary and validates a candidate with `ssh -G` before atomically installing it. It refuses to overwrite an unowned file at `/etc/ssh/ssh_config.d/95-sunshine-pqc.conf`. System profile changes are global for the SSH client. This first adapter is for the Arch-based Suns; TLS and non-Arch adapters remain separate work and are not changed by this package.

This is a wildcard default, not enforcement. OpenSSH keeps the first value it obtains, so an earlier matching rule in `~/.ssh/config` or another client config can override Sunshine's setting for a specific host.

After an OpenSSH update, `status` distinguishes a malformed file from a managed profile whose selected hybrid method is no longer enabled. Reapply `prefer-hybrid` to select the currently enabled methods, or choose `automatic` to return to upstream policy.

`status` reports a separate custom/unmanaged state if that drop-in path already contains another tool's configuration; it does not label external SSH settings as the Sunshine automatic profile.

Ubuntu 26.04 LTS ships OpenSSL 3.5 and OpenSSH 10.2; compatible peers can negotiate hybrid X25519 + ML-KEM key exchange for TLS and SSH by default. This package adapts only the SSH client policy for Arch-based Sunshine Suns; it does not extend that policy to TLS. OpenSSH algorithm names vary by version, so it queries the installed client instead of assuming one version's capability. See [Canonical's overview](https://ubuntu.com/blog/ubuntu-post-quantum-cryptography).
