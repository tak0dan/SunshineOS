# SunshineOS security hardening: threat model and design

Status: **design, owner decisions recorded** (section 8: everything is prompted). Nothing in this document is "unbreakable"; section 7 lists what is **not** achieved.
Implementation lives in `pkgs/sunshine-base/secure/` (stage 2) and ships inside `sunshine-base`.

Owner's request: *hardening of password encryption and storage, double encryption mechanisms (+ custom pepper + salt); SunshineOS has to be
greatly protected, with a higher protection level than the Linux alternatives.*

**How that request is read here (research-checked, 2026-12-30).** The unqualified claim "higher than *all* Linux alternatives" is **not** made and
cannot be made: Qubes (VM compartmentalisation), Fedora Silverblue/Kinoite or Ubuntu Core with Secure Boot + TPM2 full-disk encryption, and
verified-boot systems protect against attackers this design does not. The defensible claim is narrower: *a stronger default credential-at-rest
protection than mainstream desktop distributions* (a keyed login hash with a pepper kept outside `/etc/shadow`, a vault, and a LUKS2 option), for
the people who choose it. Section 4 and section 7 list where it is equal and where it is weaker. Prior art and sources: `research/platform/hardening.md`.

Scope: login passwords, disk encryption, per-user secrets, stored credentials of the Store/Care tools, Wi-Fi/VPN secrets.
Out of scope: the owner's package-signing material (separate process, never on installed systems).

## 1. Assets

| id | asset | where it lives today | value |
|---|---|---|---|
| A1 | login password hashes | `/etc/shadow` (yescrypt via libxcrypt, Arch default `$y$j9T$`), also in snapshots, backups, rescue media copies | offline guessing gives the password, which is reused elsewhere |
| A2 | disk encryption passphrase/keys | LUKS header (installer today: `luksGeneration: luks1` in `profile/airootfs/etc/calamares/modules/partition.conf`, because GRUB unlocks LUKS1 only) | everything on the disk |
| A3 | per-user secrets | `~/.ssh`, browser profiles, GPG, wallet files, `~/.config`; plaintext once the disk is unlocked | identity, accounts |
| A4 | stored credentials of Store/Care tools | tokens/config in `/etc/sunshine`, `~/.config/sunshine*` | account takeover of mirrors/stores |
| A5 | Wi-Fi/VPN secrets | `/etc/NetworkManager/system-connections/*` (root 0600, plaintext PSK by default) | network access, lateral movement |
| A6 | the site pepper (new) | see section 3 | makes A1 useless to a thief of the hash file alone |

## 2. Attackers and what actually defends against each

Legend: **D** defends, **P** partially, **N** does not (honest non-goal).

| attacker | A1 hashes | A2 disk | A3 user data | A5 Wi-Fi/VPN | mechanism / comment |
|---|---|---|---|---|---|
| T1 offline thief with the **powered-off disk** | D | D | D | D | LUKS2 argon2id; with a strong passphrase the disk is the boundary. Pepper is irrelevant here (disk is closed). |
| T2 holder of **only a copy of `/etc/shadow`** (backup, snapshot, leaked backup, file-read vuln, old rescue media) | D | - | - | - | pepper: HMAC key not in the file; without it guesses cannot even be tested. Memory-hard KDF is the second wall. Snapshot/backup exclusion removes the file as a target. |
| T3 T2 **plus the unlocked root filesystem** (i.e. root compromise, or disk unlocked) | N | N | P | N | root can read the pepper (keyring or file). Pepper does not stop root. Layer 2 (user vault, key derived from the user's secret) still protects A3 of users who are **logged out**. |
| T4 physical access to a **suspended / locked** laptop (RAM holds keys) | - | N/P | P | N | cold boot / DMA: not defended by software. Mitigations: IOMMU on, `init_on_free`, hibernate to encrypted swap rather than suspend-to-RAM in the max profile, TPM+PIN so that a stolen sleeping machine is not "unlocked by TPM alone". |
| T5 **evil maid** (modifies unencrypted `/boot`/ESP) | N/P | N/P | N/P | N/P | defended only by Secure Boot with an own key + signed UKI + TPM2 PCR 7/11 policy + PIN; passphrase-only systems with unencrypted boot are exposed to a keylogging bootloader. Not claimed in the standard profile. |
| T6 **online brute force** (login, ssh, sudo, lock screen) | D | - | - | - | `pam_faillock` (exists: deny=10, unlock 300 s), planned exponential backoff, ssh keys only, KDF cost ~0.5 s per guess on the server side. |
| T7 **local unprivileged user** | D | - | D | D | `/etc/shadow` 0000/0640 root:shadow, `unix_chkpwd` pattern for the checker, sudo tty tickets with timeout, `dmesg_restrict`, `kptr_restrict`, `ptrace_scope`, per-user vault keys. |
| T8 **malware running as the user** | N | - | N | N | it reads everything the user can read after login and can keylog. The vault only narrows the window to "while logged in". No Linux desktop defends this without sandboxing (Flatpak) and a trusted input path. |
| T9 **backup/snapshot exposure** | D | - | P | D | snapper/`sunshine-snapshot` exclude secret paths; pepper never in a snapshot; shadow in snapshots is useless without pepper (T2). |
| T10 **keylogger / shoulder surfing / phishing the password** | N | N | N | N | out of reach of storage hardening. FIDO2/TPM+PIN reduce replay value only. |
| T11 **lost pepper / lost TPM / mainboard replaced** | availability risk | | | | recovery design in 3.1. This is the main usability cost and is addressed explicitly. |

**What the pepper buys, precisely:** it moves the offline guessing attack from "attacker has the data needed" to "attacker needs a second secret that
was never in the same file, backup or snapshot". It does not slow down a guess (the KDF does), it does not help once root is compromised, and a
reader of the TPM-sealed blob on the same running machine (root) can unseal it. It is the standard OWASP recommendation for exactly the T2 case
(OWASP Password Storage Cheat Sheet, "Peppering": HMAC of the hash/password with a key stored separately, ideally in an HSM/TPM).

## 3. Design

No home-made primitives. Used: libxcrypt/yescrypt (what `pam_unix` already uses), HMAC-SHA-256 (OpenSSL `libcrypto`), LUKS2/argon2id
(cryptsetup), systemd-cryptenroll (TPM2/FIDO2), `systemd-creds` / tpm2-tools (sealing), the kernel keyring (`add_key(2)`), libsecret/KWallet,
fscrypt or systemd-homed for Layer 2.

### 3.0 Everything is prompted (owner decision, 2026-12-30)

Nothing in this document is mandatory and nothing is switched on silently. SunshineOS installs as **generic Arch with basic protection** (the stock
yescrypt login hash, no PAM change, no pepper) when the user declines, and that is a complete, supported system.

* **Installer**: a "Protection" page with two equal choices. *Basic protection* (first-class; nothing else changes) and *extra protection* (pepper +
  recovery code). The page opens on basic protection (`defaultPeppered: false` in `sunshinesecure.conf`; the protected choice may be made the default
  once the VM gate has run). Disk encryption is offered by the partition page; LUKS2 + a separate unencrypted `/boot` is the recommended encrypted layout
  (section 3.2) and is not forced.
* **Command line**: `sunshine-secure enable` explains the trade-off and asks (default *no*); without a terminal it refuses (exit 3) unless the caller passes
  `--yes` together with a recovery code the user already acknowledged (`--recovery-code-fd`). Declining changes nothing.
* **Acknowledgement and fail-closed apply only after opt-in.** After consent a new pepper's recovery code is shown and the user types its last four
  characters back *before any file is written*; a wrong answer leaves the system untouched. Once enabled, an unavailable pepper refuses the login
  (fail closed) and the recovery code is the way back.
* The installer page generates the code in the live system (`sunshine-secure gen-code`, written nowhere), keeps it in a 0600 file under `/run` until the
  install job imports it into the new system and shreds it. If anything fails in that job the installation still succeeds with basic protection.

### 3.1 Login password storage ("pepper + salt + memory-hard")

For a peppered account the stored value in `/etc/shadow` is the ordinary libxcrypt string for the *pre-hashed* password:

```
prehash  = base64url( HMAC-SHA-256( key = pepper_v, msg = "sunshine-pepper-v1\0" || username || "\0" || password ) )   # 43 chars, no padding
shadow   = crypt_r( prehash, "$y$<cost>$<per-user random salt, 128 bit from getrandom>" )     # yescrypt, salt generated by libxcrypt
```

* salt: per-user, >=128 bit, generated by libxcrypt (`crypt_gensalt`); **pepper**: 256-bit random from `getrandom(2)`, one per site, versioned `pepper_v`.
* the username inside the HMAC message domain-separates users, so one cracked hash of a leaked pepper does not transfer between accounts' hash strings.
* prehash is a fixed-length printable string: no NUL/length truncation problems, and a password of any length (passphrases >72) works.
* cost: yescrypt cost class tuned at install/first boot to **~0.5 s on that machine for the standard profile and ~1 s for max**, stored inside the `$y$` string, re-tuned by a Care task (`sunshine-secure doctor` reports "hash cost lower than target"; `rotate-cost` re-hashes on next successful login, which is the only time the plaintext exists).
  Reference points: OWASP minimum Argon2id m=19 MiB,t=2,p=1 (equivalent classes: 46 MiB/t=1, 12 MiB/t=3, 9 MiB/t=4, 7 MiB/t=5); RFC 9106 section 4 recommends m=2 GiB,t=1,p=4 first, m=64 MiB,t=3,p=4 as the memory-constrained second choice. Debian/Arch/Fedora ship yescrypt `$y$j9T$` (measured here: 70 ms and about 22 MiB peak per hash); the Sunshine standard target is about 6 times more expensive per guess in time (409 ms, cost 8) and the maximum profile more; memory per guess is what limits GPU attackers, so it is reported by `tune`, not only time.
  yescrypt is kept (not argon2 in shadow) because it is the only memory-hard hash `pam_unix`/`chpasswd`/`passwd` already support without replacing glibc/libxcrypt; argon2id is used where a tool controls the KDF (LUKS2, vault).
* **Order versus OWASP.** The OWASP Password Storage Cheat Sheet applies the pepper *after* the slow hash (hash, then HMAC) and keeps it in a vault/HSM.
  Here the HMAC comes *first* and the slow hash second, because `/etc/shadow` must still hold one ordinary `$y$` string that `pam_unix`, `passwd` and
  `chpasswd` understand; hashing first would need a second stored value. Both orders keep the pepper out of reach of a stolen hash file; the cost of
  ours is that rotating the pepper needs each user's next login. The Argon2id numbers quoted in this document (OWASP 19 MiB / t=2 / p=1, RFC 9106) are
  from memory and must be re-checked against the current OWASP page before they are used as a standard; the vault uses 64 MiB / t=3 / p=4.
* Which accounts are peppered is recorded in `/etc/sunshine/secure/accounts` (root 0600: `user pepper_version`), because a `$y$` string cannot carry the flag. Unlisted accounts take the plain `pam_unix` path (migration, system accounts, no pepper available).

**PAM integration (feasible without touching glibc/libxcrypt).** One small C module/helper pair, `pam_sunshine_pepper.so` and a checker
`sunshine-pepper-chkpwd`, following the exact pattern of `pam_unix` + `unix_chkpwd`: the module runs in the caller's process (sddm, login, sshd, sudo,
polkit, screen locker - the locker runs as the user and cannot read the shadow or the pepper), so the secret-touching work is done by a setuid-root
helper which (like `unix_chkpwd`) only checks the **caller's own** account unless the real uid is 0, reads the password from stdin, never from argv/env,
and answers only by exit code. No HMAC oracle exists: the helper never returns the prehash.

```
auth     required   pam_faillock.so  preauth
auth     [success=2 ignore=ignore default=1]  pam_sunshine_pepper.so   # peppered: ok -> skip pam_unix AND the faillock authfail line; wrong -> skip pam_unix, faillock authfail counts it; not peppered -> ignore
auth     [success=1 default=die]  pam_unix.so  try_first_pass nullok
auth     [default=die] pam_faillock.so authfail
auth     optional   pam_permit.so ...
password [success=ok ignore=ignore default=die] pam_sunshine_pepper.so   # PRELIM: old password checked by the helper; UPDATE: PAM_AUTHTOK := prehash for pam_unix
password required   pam_unix.so  yescrypt use_authtok   shadow
password optional   pam_sunshine_pepper.so restore        # puts the real password back for pam_gnome_keyring / pam_kwallet / systemd-homed
```

Consequences: `passwd`, `chpasswd` (passes through PAM only with `-c`/`pam_chauthtok`; see below), sudo, sddm, ssh (password auth is off by default), polkit and the
lock screens all go through the same stack, so they are covered. Tools that write `/etc/shadow` directly (`chpasswd`/`usermod -p`, installers) bypass
PAM and would store an unpeppered hash: a listed account whose shadow entry was overwritten with a plain hash **cannot log in** (fail closed, by design: accepting it would be a downgrade); `passwd` as root repairs it (root needs no old password). Migration of a plain hash happens only for accounts listed as `pending`.
The `restore` step matters: keyring/wallet unlock needs the *real* password as `PAM_AUTHTOK`; only `pam_unix` sees the prehash.
The module fails **closed** for listed accounts: missing pepper = authentication failure, never fallback to an unpeppered path (that would be a downgrade).

**Where the pepper lives**
1. TPM2 present: sealed with `systemd-creds encrypt --with-key=tpm2 --tpm2-pcrs=7+11` (or host+tpm2) to `/etc/sunshine/secure/pepper.cred`. PCR 7 (Secure Boot state) alone survives kernel updates; PCR 11 (UKI) binds to the signed kernel. A boot oneshot (`sunshine-pepper-load.service`) unseals once and puts it in the kernel keyring (`add_key("user", "sunshine:pepper", ..., KEY_SPEC_USER_KEYRING` of uid 0), mlock'd copies in the helper are `explicit_bzero`d after use.
2. No TPM: the same `.cred` format with the host key `/var/lib/systemd/credential.secret` is **not** accepted as protection on its own (same disk). The pepper file is `/etc/sunshine/secure/pepper.key` root 0400 **on the LUKS-protected root only**; `sunshine-secure status` says "software-only pepper: protects against hash-file theft, not against a stolen unlocked disk".
3. Never in: snapshots (excluded), backups (excluded), journal, argv, environment, initramfs, dmesg, crash dumps (`LimitCORE=0`, `fs.suid_dumpable=0`).

**Recovery.** (a) the pepper is also printed once at enable time as a 55-character base32 recovery code (32 key bytes + 2 check bytes, so a typo is detected) (the user may skip: then losing the TPM + disk = reset passwords via chroot, see b). (b) *break-glass*: whoever can unlock LUKS (passphrase/recovery key) is root already: `sunshine-secure recover` from the live ISO/chroot either re-imports the recovery code or resets chosen accounts to a new password. The design does **not** add a bypass for anyone who cannot unlock the disk. (c) pepper rotation: new version v+1, accounts re-hashed on next login, v kept until all listed accounts moved (`rotate`, `doctor` shows stragglers).
Mainboard/TPM replacement with PCR policy: unseal fails → fail closed → enter recovery code (`sunshine-secure recover --code`) → re-seal.

### 3.2 Double encryption

```
LAYER 1  disk                                  LAYER 2  user data / secrets
passphrase ─argon2id(≥1 GiB, ~2 s)─▶ keyslot 0   login password ─(PAM, real password as AUTHTOK)─▶
TPM2 (+PIN) / FIDO2 (cryptenroll) ─▶ keyslot 1     │ per-user random 256-bit vault key VK (getrandom, at account creation)
recovery key ─▶ keyslot 2 (printed/offline)        │ wrapped by KEK = argon2id(real password, per-user salt, ~0.5 s)
        │                                          │ wrapped blob in /var/lib/sunshine-vault/<uid>.wrap (and, with systemd-homed/fscrypt, the home key)
        ▼ master key (512-bit aes-xts-plain64)     ▼ unwrapped into the kernel keyring (session) at login, dropped at logout/lock
        encrypts the whole root fs (incl. the shadow)   encrypts: fscrypt policy on ~/.ssh ~/.gnupg ~/.local/share/keyrings ~/.config/sunshine*, wallet DB
```

Independence is the point: Layer 2 keys derive from **the user's login secret**, never from the LUKS master key or the TPM release. Compromise of the
LUKS passphrase or of a TPM-released key (T3 at boot-time, a cold unlock by someone who got the passphrase) does **not** decrypt the vault of a user
who is logged out; compromise of the user's password does not decrypt the disk. They are *not* independent against a keylogger that records both, or
against malware as the logged-in user (T8). Re-keying: password change re-wraps VK with the new KEK (VK unchanged, so no bulk re-encrypt), vault key
rotation re-encrypts the vault; LUKS: add new keyslot, test, remove old (`cryptsetup luksAddKey`/`luksKillSlot`), header backup to offline media
(`cryptsetup luksHeaderBackup`, protected by the same secrets - kept off the disk).

Implementation choice for Layer 2, in order of effort: (1) **encrypted secrets vault** (a small wrap/unwrap library + a libsecret/KWallet
back-end unlocked by PAM with the real password; covers A3 key files and A4/A5 credentials, the realistic win); (2) fscrypt on selected
directories or whole `~` (kernel-native, needs ext4/f2fs/btrfs-6.x support: checked by `doctor`); (3) systemd-homed (LUKS home per user) offered
as the "max" choice but not forced, because it changes the account model that the installer, SDDM and snapshots assume.

LUKS2 parameters (cryptsetup 2.7): `--type luks2 --cipher aes-xts-plain64 --key-size 512 --hash sha256 --pbkdf argon2id --pbkdf-memory 1048576 --pbkdf-parallel 4 --iter-time 2000`
(max profile; standard: memory 524288 / iter-time 1000 so a 4 GiB laptop still opens; cryptsetup caps memory by free RAM). Optional authenticated
integrity (`--integrity hmac-sha256`) is **off** by default: it halves write speed and is still "experimental" in the cryptsetup docs; it is
offered in max. Findings that block it today: the installer is configured with `luks1` because GRUB opens LUKS1 only, and LUKS1 uses PBKDF2 (no
memory hardness): standard profile therefore moves to **separate unencrypted `/boot` (or ESP+UKI) + LUKS2 root**, which also enables TPM2/FIDO2
enrolment (cryptenroll needs LUKS2). That is an installer change with a boot risk; it is staged separately and gated on a VM install test and on the owner's decision (section 8).

### 3.3 Lockdown of the surrounding system (each item has a `sunshine-secure doctor` check)

* `/etc/shadow`, `/etc/gshadow`, `/etc/sunshine/secure` root-only; `shadow-` and `.pacsave/.pacnew` copies follow; `doctor` finds world/group-readable copies (rescue copies, `/var/backups`).
* snapshots: `sunshine-snapshot`/snapper exclude `/etc/sunshine/secure`, `/var/lib/sunshine-vault`, `/etc/shadow-` copies (shadow itself stays, it is useless without pepper). Secrets in snapshots would defeat the pepper.
* no hashes/secrets in logs: `doctor` greps the last journal boot for `$y$`; `Storage`/coredump `ProcessSizeMax=0` for the helper; helper sets `PR_SET_DUMPABLE 0`.
* swap/hibernate: encrypted swap or swap file inside the LUKS volume (resume via the encrypted device); zswap/zram keep keys only in RAM; `doctor` fails if an unencrypted swap exists.
* kernel: `kernel.dmesg_restrict=1`, `kernel.kptr_restrict=2`, `kernel.yama.ptrace_scope=1` (2 in max), `kernel.unprivileged_bpf_disabled=1`, `fs.protected_{hardlinks,symlinks,fifos,regular}`, `lockdown=integrity` (confidentiality in max, breaks hibernate+some tools), `kexec_load_disabled=1` (max), `module.sig_enforce` is not set (DKMS users).
* login rate limiting: `pam_faillock` already `deny=10 unlock_time=300` (migration 0002, weaker than default 3 on purpose: usability); add `fail_interval`, root excluded from locking, and `pam_faildelay` of 2-4 s; exponential backoff in the helper is **planned, not implemented** (2^n s, cap 15 min, kept in `/run`, per-user), so the keyboard-attack on the lock screen is slowed independent of faillock.
* sudo: `timestamp_timeout=5`, `timestamp_type=tty` (default `tty`), `use_pty`, `passwd_tries=3`, `Defaults !visiblepw`.
* ssh server (when installed): drop-in `99-sunshine.conf`: `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin no`, modern KEX (mlkem768x25519-sha256, sntrup761x25519, curve25519), `ssh-ed25519`/`rsa-sha2-512`; `sunshine-crypto` (existing) already owns the PQ-profile; reuse it, do not duplicate.
* password quality: length-first (NIST SP 800-63B: min 8 with MFA / 15 for single-factor in the 2025 rev. 4 draft, up to >= 64 allowed, no composition rules, no periodic rotation, check against a blocklist of breached/common passwords); `pam_pwquality` `minlen=12 minclass=0 dictcheck=1 enforce_for_root`, blocklist file shipped; zxcvbn-class estimate in the installer/`sunshine-secure passwd` UI with a meter (no network lookups; k-anonymity HIBP lookup is opt-in only).
* lock screen: one PAM service `sunshine-lock` shared by all lockers (hyprlock, kscreenlocker, swaylock) so peppering/backoff apply uniformly.
* `sunshine-selfheal` / `sunshine-care fix`: **never** reads, restores or rewrites secret material; its manifest ignores `/etc/sunshine/secure`, `/etc/shadow`, `/etc/pam.d/*sunshine*` content; it may restore the *package-owned* PAM drop-in only, and does so through `sunshine-secure apply-pam` (verifies the stack, never leaves an authless stack).
* installer (Calamares + text installer): options "Disk encryption" (existing) + "Strong passwords (pepper)" + "Encrypted secrets vault" with en/uk/es/fr text; profile selector **standard** (default; budget: <= +0.6 s per login on the reference T480, <= +5 s to unlock LUKS, <= 0 s boot-time cost without TPM) and **maximum** (+1 s login, 2 GiB-class unlock, TPM+PIN, lockdown=confidentiality hint, ptrace 2, kexec off).

## 4. Comparison with other systems

"Default" = what a stock installation does; "best" = what an expert can configure with supported tools.

| system | login hash at rest | disk | home/user secrets | pepper / HW-bound secret | recovery |
|---|---|---|---|---|---|
| Debian/Fedora/Arch **default** | yescrypt `$y$j9T$` (Debian 11+, Fedora 35+, Arch) ≈ few ms/guess; salt only | none unless chosen; LUKS2 argon2id via installer (Fedora/Debian offer); Arch: manual | plaintext when unlocked | none | root chroot |
| same, **best** | yescrypt higher cost | LUKS2 argon2id + systemd-cryptenroll TPM2+PIN (manual) | fscrypt/gocryptfs/homed manually | TPM only for LUKS key, not for hashes | manual |
| Ubuntu 25.10+ | yescrypt; TPM-FDE preview (snap/`ubuntu-pro`) | LUKS2 + TPM-backed FDE (experimental) | none | TPM-sealed LUKS key | recovery key |
| **systemd-homed** | per-user hash in JSON identity (`$6$`/yescrypt), signed | LUKS2 or fscrypt per home, key from password, FIDO2/PKCS#11 supported | **yes (per-user keys, locked at suspend)** | FIDO2 hmac-secret | recovery key |
| **Qubes** | as Fedora | LUKS (default LUKS1/2 argon2id), domain isolation | VM isolation, split-gpg | none | n/a |
| **Tails** | amnesia; persistent storage LUKS2 argon2id | RAM-only live | encrypted persistent volume | none | none by design |
| **Kicksecure/Whonix** | as Debian | as Debian, hardened kernel params, `hardened_malloc` | none | none | n/a |
| ChromeOS | hashes not on disk: Cryptohome key from password + TPM (**TPM-bound KDF**), per-user ext4/fscrypt | verified boot | per-user encrypted vault | **yes: password KDF output bound to TPM/Cr50** | account reset |
| Android | not applicable: keystore/Weaver, secure element rate-limits guesses | FBE per user | CE/DE storage | **hardware-bound KDF + retry counter in secure element** | account |
| macOS | PBKDF2-HMAC-SHA512 + hardware UID entanglement (Secure Enclave); FileVault XTS | per-volume key hierarchy | Keychain | **yes, UID key** | recovery key/iCloud |
| Windows | NTLM/MS-account hashes + Hello (TPM); BitLocker TPM+PIN | AES-XTS | DPAPI | TPM | recovery key |

Conclusions that the doc will stand behind: (1) against T2 (shadow-only theft) a 0.5-1 s yescrypt plus a TPM/keyring-held pepper is **stronger than
every Linux distro default or documented best configuration, none of which has a pepper**; ChromeOS/Android/macOS reach the same property with
hardware-bound KDFs. (2) For T1/T4/T5 SunshineOS is **at par with a well-configured Debian/Fedora/Arch** (LUKS2 argon2id + TPM2+PIN + signed UKI) and
**below** ChromeOS/Android/macOS (secure element rate limiting, verified boot of the OS image, Secure Enclave). (3) Layer 2 is comparable to
systemd-homed, with the difference that it works with the existing account/SDDM model. We do **not** claim to beat Qubes (isolation) or Tails (amnesia).

Sources (read from the project specifications and manual pages; cited by name so they can be checked): OWASP Password Storage Cheat Sheet (peppering, Argon2id parameter table); NIST SP 800-63B (Digital Identity Guidelines: Authentication; rev. 4); RFC 9106 *Argon2 Memory-Hard Function* (section 4 parameter choice); RFC 2104 (HMAC); libxcrypt `crypt(5)` (yescrypt, `$y$` format, cost parameter), yescrypt reference by Solar Designer; `pam_unix(8)`, `unix_chkpwd(8)`, `pam_faillock(8)`, `pam_pwquality(8)`, `pam.conf(5)` (control flags); `cryptsetup(8)` (LUKS2, `--pbkdf`, `--iter-time`), the cryptsetup FAQ and LUKS2 on-disk format spec; `systemd-cryptenroll(1)`, `systemd-creds(1)`, `homed.conf`/`homectl(1)`; `keyrings(7)`, `add_key(2)`; TCG PC Client PFP (PCR usage, PCR 7 and PCR 11 per systemd's UAPI group PCR registry); fscrypt kernel documentation (`Documentation/filesystems/fscrypt.rst`); kernel lockdown (`kernel_lockdown(7)`); Android Keystore/Weaver and ChromeOS cryptohome design docs; Apple Platform Security Guide. I did not fetch these live in this session; parameters were stated from the sources above as known and must be re-checked by the reviewer against current versions before the numbers are frozen (the doc says so in each place where a number appears).

## 5. Test list driven by the threat model

Each threat has a test or a documented non-goal (`test/test_secure_*.py`, `pkgs/sunshine-base/secure/tests`).

| threat | test |
|---|---|
| T2 | a prehash/shadow pair verifies only with the right pepper; wrong pepper, truncated pepper, empty pepper, other version all fail; known-answer vectors for HMAC-SHA-256 (RFC 4231); two users with the same password get different shadow strings; password with NUL/UTF-8/very long input works |
| downgrade | listed account never accepts an unpeppered hash (module returns AUTH_ERR when pepper missing); `ignore` only for unlisted users; `accounts` file with trailing garbage fails closed |
| T6/T7 | helper refuses other users unless real uid 0; reads password only from fd 0; no password in argv/env/log (strace-free check: scan helper source for forbidden calls + run under `ltrace`-free harness that inspects `/proc/<pid>/cmdline`); constant-time compare function tested with a timing test (statistical, relaxed) |
| memory | `explicit_bzero` used for every secret buffer (static check) and valgrind/ASAN clean on the unit binary; `PR_SET_DUMPABLE=0` |
| T9 | snapshot exclusion list contains every secret path; `doctor` flags a world-readable `shadow-` copy |
| T11 | recover: code round-trip (base32 ↔ pepper), wrong code rejected, rotation moves all accounts, interrupted rotation leaves both versions usable |
| migration | `migrate` creates a restore point first, refuses on partial upgrade/pending reboot/no snapshot, is idempotent, and `--undo` restores the previous PAM stack and shadow |
| PAM stack | the generated stack never leaves `auth` without a terminating `required`/`[default=die]`; applied twice = same file |
| T8, T10, T4, T5 | **documented non-goals** (section 7) |

## 6. Staging

1. this document (PR 1, for owner review);
2. C helper + PAM module, `sunshine-secure` CLI (`status|enable|rotate|recover|doctor|migrate`), care checks, vault, tests (PR 2);
3. installer options + LUKS2 profile helper + cryptenroll helper (PR 3, needs VM install test and the decision below);
4. independent review findings fixed or documented in the PR.

## 7. What is NOT achieved

* Not "unbreakable". A strong password with LUKS2 argon2id is the real boundary of T1. A weak password is only slowed.
* A keylogger, a malicious bootloader/evil maid on a system without Secure Boot + TPM PCR policy + PIN, cold boot/DMA attacks on a running or sleeping laptop, malware running as the logged-in user, a compromised root: none is stopped.
* The pepper protects the **hash file only**. Anyone who can read the pepper (root on a running system, someone who can make the TPM unseal) can test guesses against a stolen shadow.
* TPM sealing is only as good as the PCR policy and the PIN; PCR 7-only policies are bypassable by someone who can boot a signed-by-Microsoft vulnerable loader (known class of shim/bootloader attacks).
* Software-only pepper (no TPM) is a speed bump against T2 when the backup and the disk are separated, nothing against disk theft after unlock.
* Authenticated disk integrity, verified boot of `/usr`, and a secure element are not provided.
* Layer 2 does not protect data of a logged-in user, and does not protect from the owner's own keylogger.

## 8. Owner decisions (recorded 2026-12-30)

1. **LUKS1 + encrypted /boot -> LUKS2 + separate /boot**: yes, as the *recommended encrypted layout*, offered not forced. GRUB 2.14's LUKS2/argon2id
   support is mixed in practice (signed Ubuntu GRUB lacks the module; Manjaro and Arch reports of argon2id keys failing), so the preferred pattern is an
   unencrypted separate `/boot` protected by Secure Boot + a signed UKI, with a LUKS2 argon2id root unlocked by TPM2 (`systemd-cryptenroll`, PCR 7 +
   PIN). Those research notes come from search results and memory, not from tests on this project.
2. **Pepper**: **prompted** (corrected from "default on"). The protected choice may be the prompt default; declining leaves stock yescrypt.
3. **Vault**: shipped (package `sunshine-secure`), off until a user runs `sunshine-secure vault init`.
4. **Pepper unavailable**: fail closed, the recovery code is the way back. Applies **only after the user opted in**.
5. **Recovery-code acknowledgement**: mandatory **inside the opt-in flow** (installer page and `enable`); not applicable when the user declines.

Open after this round: whether the page should open on the protected choice (currently basic, until the VM gate has run); the LUKS2 + separate `/boot`
partitioning page (see 9.6: not implemented).

## 9. Implementation status (PR 2, package `sunshine-secure` 0.1.0-1)

Delivered as a separate architecture-specific package because it contains C binaries (`sunshine-base` is `arch=any`); `sunshine-base` lists it in `optdepends` (pkgrel 109). Nothing changes on a system until `sudo sunshine-secure enable`.

| item | state |
|---|---|
| `pam_sunshine_pepper.so` + setuid `sunshine-pepper-chkpwd` (C, `-Wall -Wextra -Wpedantic -Werror`, gcc and clang, FORTIFY 3, RELRO/now, PIE, `explicit_bzero`, `mlock`, `PR_SET_DUMPABLE 0`, no argv/env secrets, `CRYPTO_memcmp`) | done |
| pepper versions, rotation (account moves at next login), recovery code (base32, 52 chars), migration of unpeppered hashes at next login (`pending`) | done |
| PAM stack editor `apply-pam` (idempotent, reversible, refuses an unexpected layout or a missing module) | done |
| `sunshine-secure status/enable/migrate/rotate/recover/tune/doctor/apply-pam/vault` | done (en/uk/es/fr for the user-facing strings) |
| per-user vault (Argon2id 64 MiB t=3 p=4 + AES-256-GCM, items bound to user and name, KDF bounds checked) | done as a library + CLI; **not yet wired to PAM auto-unlock, libsecret/KWallet or fscrypt** |
| Care check `secure-doctor` (read-only, no fix registered; selfheal must be told to ignore `/etc/sunshine/secure`: the selfheal manifest format is outside this repository) | check file shipped; health GUI card and selfheal ignore entry **not done** |
| TPM2 sealing of the pepper (`systemd-creds`), swtpm tests | **not done**: pepper is a root-only 0400 file (or kernel keyring when loaded); `sunshine-secure doctor` does not yet say "software-only" |
| exponential backoff in the helper, `pam_pwquality` rules, sudo/ssh drop-ins, sysctl set, snapshot exclusions, swap check | **not done** (listed in 3.3 as design) |
| installer options, LUKS2 profile helper, systemd-cryptenroll helper, LUKS1 -> LUKS2 + separate /boot | **not done**: decision 1 in section 8 first |
| `migrate` restore point | calls `sunshine-snapshot create` when installed; refuses on `db.lck` or `/run/reboot-required` (a Debian convention: weak on Arch). `enable` does **not** run these checks yet; `--undo` does **not** exist |

Measured on the development host (load about 12, so only an upper bound): one yescrypt hash costs 70 ms at cost 5 (the distro default `$y$j9T$`), 409 ms at cost 8 (the standard-profile default of the package), 1.5 s at cost 10, 2.8 s at cost 11. `sunshine-secure tune` picks the first cost >= the target on the machine it runs on (root only).

Known limits found while building it: the helper is a new setuid-root program and therefore new attack surface (about 400 lines of C in two files; the only untrusted input is the password; everything else is root-owned files); a user listed as `pending` is verified against the plain hash until the first login migrates it; `chpasswd`/`usermod -p` write plain hashes behind the module and `doctor` does not yet detect that.

### 9.1 Independent review (separate senior reviewer, given only this document and the code)

Verdict of the reviewer on the first PR 2 revision: *do not enable on a real machine*. Disposition (F-numbers are the reviewer's):

| id | finding | status |
|---|---|---|
| F1 critical | caller with SIGCHLD ignored: `waitpid` fails, status 0 read as "verified" = auth bypass for any account | **fixed** (SIGCHLD reset to default around the fork, success only if `waitpid == pid` and exit 0; regression tests in the unit suite and in the real-PAM container) |
| F2 | caller can kill/limit/stop the setuid helper: stale temp file locks pending users out, held lock freezes logins | **fixed**: `setresuid(0,0,0)`, limits reset, SIGXFSZ ignored, stale temp unlinked, lock with 5 s timeout, failed rewrite never fails a correct login |
| F3 | torn state (shadow vs `accounts`) locks the user out | **fixed** for migration and rotation (verifier tries the other state and repairs); `enable()` still writes `accounts` without the helper's lock: **open** |
| F4 | no `lckpwdf`, stale read before commit (can revert a password change) | **fixed** (hash first, `lckpwdf` + private lock, shadow hash re-read and compared; commit skipped on mismatch); no race-timing test, only a source-level assertion |
| F5 | migration leaves the plain hash in `/etc/shadow-`, snapshots, backups | **documented, open**: the pepper only protects passwords set after enabling; `migrate` should prompt a password change and rewrite `shadow-` |
| F6 | vault KEK has no pepper: a vault backup is an offline oracle for the login password | **documented, open** (enabling the vault cancels the T2 claim for that password until a device secret is mixed into the KEK) |
| F7 | recovery: wrong version, no check, code in argv | **fixed**: check bytes, version chosen from what accounts ask for, never overwrites, code via fd or terminal |
| F8 | removing the module locks out peppered users | **mitigated**: `apply-pam --remove` refuses while accounts are peppered; the module line stays with `module_unknown=ignore`; no `disable` flow yet: **open** |
| F9 | root cannot reset a peppered password | **fixed** (real uid 0 skips the old-password check); a reset while the pepper is missing is still impossible: **open** (`reset USER` command) |
| F10 | inserted lines break `pam_systemd_home` jump counts | **fixed**: every numeric jump crossing an insertion is bumped and the original line is remembered for exact removal; tested |
| F11 | unloadable module/helper locks out everybody | **fixed**: `module_unknown=ignore open_err=ignore` on the auth and password lines; module still links libcrypto (moving the pre-hash into the helper only: open) |
| F12 | su/polkit authenticating another user denied by the helper | **fixed** in the module (privileged caller becomes real root like pam_unix); **not tested with the installed setuid binary**; direct `pam_unix` users in `/etc/pam.d` not inventoried: **open** |
| F13 | pepper looked up in the caller's keyring | **fixed**: keyring path removed until the TPM/keyring design exists |
| F14 | snapshot exclusion of `accounts` makes rollback a lockout | **mitigated** by F3 (verifier tolerates version skew); exclusion list still to be implemented |
| F15 | weak new passwords for peppered users | **partly fixed** (module refuses < 8 characters); pwquality integration open |
| F16 | login resets password aging | **fixed** (`lastchg` untouched) |
| F17 | shadow rewrite drops comments, no `ferror` check | **partly fixed** (`ferror`); comments/ACL/dir-fsync open |
| F18 | recovery code lost if PAM edit fails | **fixed** (dry run first, code printed before the edit) |
| F19 | `enable` skips `migrate` checks | **open** |
| F20 | OLDAUTHTOK not restored; first `passwd` after rotation fails | **open** |
| F21 | pipe without CLOEXEC; helper waits for EOF; closed stdin read as empty | **fixed** |
| F22 | no rate limit / memory per call | **open** (documented as non-goal until backoff exists) |
| F23-F25, F31 | stale `.new` files, `system-auth` fsync, vault name `..`, helper fd cleanup | **fixed** |
| F26-F30 | vault dir not created, replay of old item versions, doctor unprivileged, timing reveals peppered accounts, old pepper retirement | **open / documented** |

Not tested by anyone yet: the **installed setuid binary** with a real `sudo`, `polkit`, `su`, a screen locker and `passwd` as user, each with SIGCHLD ignored, in a VM. That test is required before the owner enables this on a real system.

### 9.2 Round 2 (after the review): lifecycle, backoff, vault binding, real-binary gate

| item | state |
|---|---|
| `sunshine-secure disable` (accounts get a plain hash again at their next login; PAM lines stay until all are done, `apply-pam --remove` refuses before) | done, tested |
| `sunshine-secure reset USER` (root sets a new password the plain way, account re-listed as `pending`; works when the pepper is lost) | done, tested |
| `enable`/`migrate` share one preflight (pacman lock, reboot pending, missing modules of the running kernel, restore point on `migrate`) | done; `--undo` still does not exist (use `disable`) |
| exponential backoff in the checker: 3 free tries, then 1, 2, 4 ... s up to 300 s per account, counted only for wrong passwords (not for errors), cleared by success, **never for uid 0 accounts**; a blocked call answers "wrong" without hashing | done, tested (host unit + container). Like faillock it can be used to delay a victim's login for up to 300 s; the stock `pam_faillock` already allows that |
| vault bound to the pepper: KEK = HKDF(Argon2id(password) \|\| device secret), the secret is `HMAC(pepper_vN, "sunshine-vault-v1" \0 user)` released by the checker only after it verified the password of a peppered account; wrap version 2, version flip refused; `vault bind` migrates a v1 vault | done, tested; the vault now derives from the pepper version recorded in `pepper.d/vault-version` (never retire that version; the recovery code restores it) |
| `/etc/shadow-` scrub (`sunshine-secure scrub`), doctor warns about a stale old hash | done; copies in older snapshots and backups remain until the password is changed (the doctor says so) |
| snapshots: how others do it: openSUSE/snapper keep `/var/lib/*` out of root rollbacks with nested subvolumes (a snapshot of `/` never contains a nested subvolume); Debian/Fedora keep `shadow-` root-only and rely on backup exclusions | the nested-subvolume idea (`--isolate-snapshots`) was **removed**: booting an old root snapshot would show an empty directory and lock everybody out (reviewer N9). A separate top-level subvolume mounted from fstab is the open design; ext4 has no snapshots of `/` |
| selfheal | selfheal only repairs files that a package manifest names; the package owns the (empty, 0700) directory and no file below it, so it never touches pepper, shadow or vault material (test asserts the PKGBUILD installs no key files) |
| health card | the Care check `secure-doctor` is what the health window shows; no separate GUI card code written |
| fuzz/sanitizers/timing/`/proc` | 150 randomised runs of the checker under ASAN+UBSAN (random accounts files, shadow lines, keys, passwords up to 9000 bytes, odd argv): no sanitizer report, exit codes only 0-3; median-of-9 timing of the compare, first vs last byte differing: 119.7 ns vs 118.8 ns (limit in the test 25 %); password not in `/proc/PID/cmdline` or `ps`, and `environ` is unreadable (`PR_SET_DUMPABLE 0`) |
| real-binary gate (`tests/gate_container.sh`, Arch container, installed setuid helper, real `sudo`, `su`, `passwd`, `sshd` with `UsePAM yes`, a user-run locker-style PAM check, SIGCHLD ignored, backoff, rotate, recover-style removal, reset, disable, byte-identical restore of `system-auth`) | 39 checks, all pass |
| VM gate (`tests/vm_gate.sh`: pkexec/polkit, display manager, locker, reboot) | **prepared, not run** |

Found by the gate: Arch's `/etc/pam.d/su` and `su-l` call `pam_unix` directly, so peppered users could not be reached with `su` (the reviewer's "direct pam_unix users" point). `apply-pam` now inserts the pepper line into them too, plus a `pam_permit` after `pam_unix`, because Linux-PAM answers "Permission denied" when a jump leaves a stack without a verdict. `doctor` lists every other service that calls `pam_unix` directly (`chsh`, `chfn`, ... are not covered yet).

### 9.3 Round 3: second independent review (fresh reviewer, 25 findings N1-N25)

Reviewer verdict: *still do not enable on a real machine*. No way was found for a non-root process to log in without the password on stock Arch files, or to get another user's vault secret. Disposition:

| id | finding | status |
|---|---|---|
| N1 | `disable` then `apply-pam --remove` (also `pacman -R`) locked users out: guard only looked at digit states | **fixed** (refuses for every state except `pending`), test |
| N2 | `unpepper` commit lacked lckpwdf/re-check; torn disable = permanent lockout | **fixed** (same `commit()`; torn state repaired), test |
| N3 | a stopped helper (Ctrl-Z) held the backoff lock and froze another user's logins | **fixed**: lock never held across hashing, bounded wait, all signals blocked in the checker |
| N4 | forced/expired password change for peppered users failed (root skip applied to PAM_CHANGE_EXPIRED_AUTHTOK) | **fixed in code** (flag honoured); not exercised with a real `chage -d 0` ssh login: **open test** |
| N5 | bound vault unreadable after passwd, after disable, after recover | **partly**: `recover` writes `vault-version`, `disable` refuses while v2 vaults exist, `vault unbind` added; the flow "password changed, then rewrap" (checker refuses the old password) is **open** |
| N6 | `_bump` edited `deny=10`, `minlen=12`, `rounds=11` | **fixed** (control field only), test |
| N7 | `su` edit with `sufficient pam_unix` could turn failure into success | **fixed** (only `required`/`requisite`, else refuse), test |
| N8 | version skew in the other direction (rolled-back shadow) | **fixed** (any installed version is tried and the account state repaired), test |
| N9 | nested-subvolume isolation harmful | **removed** |
| N10 | helper missing or a broken line of another user locked everybody out | **fixed** (exit 127 maps to ignore; other users' broken lines skipped), test |
| N11 | backoff on the wall clock | **fixed** (CLOCK_BOOTTIME, future timestamp = expired), test |
| N12 | preset `ITIMER_REAL` could kill the checker before it counted | **fixed** (count first, timers cleared), test |
| N13, N14 | password changed while a prompt is open / first `passwd` after rotate or disable | **open** |
| N15 | `enable` after `disable` kept `unpepper` | **fixed**, test |
| N16, N23, N25 | `reset`/`scrub`/torn-state repairs write without the helper lock | **open** |
| N17 | `recover` with the wrong version's code accepted | **open** (version/fingerprint inside the code) |
| N18 | jump landing exactly on `pam_unix` skipped the pepper line | **fixed** (insertions before the target are not counted) |
| N19 | a right password typed during backoff counted by faillock | **fixed** (exit 4 -> `PAM_MAXTRIES`, control `maxtries=die`) |
| N20-N22, N24 | `vault init` for a pending account, `doctor` noise on `.sunshine-orig`, services calling `pam_unix` directly (`vlock`, `chsh`, `chfn`, cups, samba), other rlimits | **open / documented** |

Tests now: 75 unit tests (host, gcc+clang builds), 150 randomised ASAN+UBSAN runs, 39 real-binary container checks (`gate_container.sh`: all pass after these fixes). The VM gate (`vm_gate.sh`: pkexec, display manager, locker, reboot) has **not** been run.

### 9.4 Round 4: closing 9.3 items, polkit, services that call pam_unix directly

| item | state |
|---|---|
| forced password change (`chage -d 0`) of a peppered user over a real `sshd` (root-run, `PAM_CHANGE_EXPIRED_AUTHTOK`) | **tested, passes** in the container gate |
| first `passwd` right after `rotate` / right after `disable` (the old-password check rotates or un-peppers the account) | **fixed** (the account state is read after the check and the pre-hash computed with the version that is then current); both **tested, pass** |
| password changed while the new-password prompt is open (N13) | **fixed**: the state is re-read after the prompt |
| recovery code of the wrong version (N17) | **fixed**: the version is inside the code (version[2], key[32], 2 check bytes: 58 characters); a code is never imported under another version, never overwrites |
| locks (N16, N23, N25) | **fixed**: every Python writer takes the checker's `.lock` (bounded 5 s wait) and, on a real root, the shadow-utils lock; the checker's torn-state repairs take the lock too; `reset` restores the previous entry when `passwd` fails and re-reads before writing |
| vault: rewrap after a password change (N5) | **fixed**: the device secret is fetched with the new password (the checker accepts only that) and used to open the wrap of the old one; tested through the CLI |
| polkit | `pkexec` through the setuid `polkit-agent-helper-1` with a running `polkitd` on a dbus system bus (container, no systemd): right password accepted, wrong refused, for a peppered account |
| display manager login, a real screen locker, reboot persistence | **not run**: the VM gate needs host load < 8 and it stayed at 9-10 |

Services that call `pam_unix` directly (not through `system-auth`) cannot reach a peppered account, because their `pam_unix` compares the raw password with the hash of the pre-hash. Handling, in order of preference: (1) `apply-pam` inserts the pepper line (plus a `pam_permit` after `pam_unix`, because Linux-PAM answers "Permission denied" when a jump leaves a stack without a verdict) into `su`, `su-l`, `chsh`, `chfn` and `vlock` when their `auth` line is `required`/`requisite pam_unix.so`; `su`/`su-l` refuse the whole edit when it differs, the others are skipped; (2) `sunshine-secure doctor` names every other file in `/etc/pam.d` that calls `pam_unix` directly (cups, samba, ...) so the owner can either switch it to `auth include system-auth` or leave it: a peppered user then cannot authenticate through it, and nothing else is weakened (it fails closed, never open). Fedora ships such services through `system-auth`/`password-auth` includes, and systemd-homed uses its own PAM module in front of `pam_unix` with the same jump pattern, which is why the jump-count adjustment exists. (Stated from memory of those distributions, not re-checked in this session.)


### 9.5 Round 5: third review (diff e915e46d..a7379d67)

No authentication bypass and no lock-order deadlock were found. Findings and disposition:

| id | finding | disposition |
|---|---|---|
| H1 | root `passwd` on a pending/unlisted account, user logs in during the prompt: both passwords refused | **fixed**: the module asks for the new password first and decides after; the checker accepts the right password against a plain hash in a listed account and stores it peppered again (this also covers `usermod -p`). Cost: a rolled-back shadow with an old plain hash accepts the old password once (the F5 backup caveat, nothing new) |
| H2 | `reset` left the account unlisted on Ctrl-C, missing `passwd`, lock timeout, or non-zero rc after a changed hash | **fixed**: SIGINT ignored in the parent, the decision comes from comparing the shadow hash before/after, second lock waits 40 s, a repair command is printed if even that fails; tested (missing passwd, changed hash + rc 1) |
| H3 | `enable` after lost keys numbers a new pepper v1 and the real code (v1) is then refused | **fixed**: numbering is above every version named anywhere (key files, `current`, accounts, `vault-version`); recover is idempotent for the same key and gives a precise message for a different key |
| H4 | `reset` with the current key missing locked the user out | **fixed**: `migrate()` verifies the plain hash first and logs in even when the pepper cannot be loaded (account stays pending); torn-state repair tries every installed version; doctor fails when `current` has no key |
| M1 | torn-state repair did not re-check under the lock | **fixed**: shadow hash and account state are compared under the lock |
| M2 | pepper files written without a lock | **fixed**: number selection and exclusive create (`link`) under `.lock` |
| M3 | gate "after rotate/disable" checks were vacuous (accounts empty) | **fixed**: gate re-enables alice after the lost keys and asserts the accounts file before/after each step |
| L1 | helper/passwd env overrides live on a real root | **fixed**: honoured only when the root is not `/` (gate puts a `passwd` wrapper first in PATH instead) |
| L3 | doctor/`_simple` regex missed bracketed controls | **fixed** for the regexes; `_simple` still does not adjust jumps of other lines (L4, fail closed) |
| L2, L4, L5, L7 | old 55-character codes rejected; no jump adjustment in `_simple`; rewrap before the password change refused; OLDAUTHTOK stays the pre-hash | **open, documented** (no build ever shipped, so no old codes exist; the others fail closed) |
| L6 | key not wiped on prehash failure | **fixed** |

Tests: 85 unit tests, container gate (real sudo/su/passwd/sshd/pkexec) re-run after these fixes: 54 checks, ALL-GATE-OK. The display-manager/locker/reboot VM gate was **not run**: host load stayed above the 8 limit.

### 9.6 Round 6: everything prompted (owner order 2026-12-30)

| item | state |
|---|---|
| `sunshine-secure enable` is opt-in | **done, tested**: asks (default no); no terminal and no `--yes` refuses; declining exits 0 and changes nothing (unit tests + container gate: no pepper dir, `system-auth` byte-identical) |
| acknowledgement before anything is written | **done, tested**: a new code is shown, its last 4 characters must be typed back; wrong answer exits 3 with nothing written; `--yes` without a terminal refuses unless a code is passed with `--recovery-code-fd` |
| `gen-code` / `--recovery-code-fd` | **done, tested**: the installer shows a code made by `gen-code` (written nowhere), the install job imports exactly that key |
| Calamares "Protection" page (`pkgs/calamares/sunshinesecure`) | **written and logic-tested** (offscreen Qt test of the page: opens on basic, pepper without a code keeps Next disabled, no file for basic, 0600 file only after acknowledgement). **Not built inside Calamares and not run in an install**: the Calamares module list lives in the external `calamares-sunshine` repository and needs a tag; no ISO or VM was built |
| install job `sunshine-secure-setup` | **done, tested** with a stand-in for `chroot`: no code file = nothing; a failure never fails the installation and leaves basic protection |
| i18n | page and CLI strings in `share/i18n/{uk,es,fr}.tsv` (the page reads the same catalogue) |
| LUKS2 + separate /boot as an installer choice | **NOT implemented**. Calamares reads `luksGeneration` from `partition.conf` at start-up and creates the encrypted layout itself; another page cannot change it, and GRUB cannot unlock Calamares' default argon2id keyslots. It needs a patch to the partition module (separate `/boot`, LUKS2) plus the UKI/TPM2 enrolment step; planned, untested, owner to schedule |
| TPM2-sealed pepper | not implemented (unchanged) |
| VM gate (display manager, locker, reboot) | **not run** (host load 20+, two guests running) |

Tests after round 6: 92 unit tests (the ASAN/UBSAN fuzz included: it ran as part of the suite on the merged tree and passed), real-binary container gate
(now 61 checks: opt-in, decline, wrong acknowledgement, gen-code/import, plus everything of 9.4/9.5), the offscreen Qt test of the page and the
install-job test. One load-sensitive timing assertion in the backoff test (a 1 s window) now skips instead of failing when the host is too loaded to
start the next call within it. `PKGBUILD` runs `clean` and `all` as two `make` calls: with `-j` in `MAKEFLAGS` the single `clean all` call raced and
produced an empty package. `tests/vm_gate.sh LIVE.iso` is the one-command guest gate (takes the VM lock, checks load/RAM/disk, boots one 3 GB guest
from an existing live ISO plus a tree; it was **not run**: load stayed above 17 and two guests were already running).
