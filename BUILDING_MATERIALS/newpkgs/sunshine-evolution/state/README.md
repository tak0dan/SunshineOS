# sunshine-state: signed target-state updates

A release describes what a current Sunshine OS looks like. The client observes the machine, changes only what differs, verifies every
change, and only then records the release as installed. Releases are cumulative (with tombstones for what was retired), so a system of any
age reaches the newest one in one step. A release is **data**: there is no field that holds a command or a script.

```
sunshine-state check | apply | resume | rollback | status | conflicts | resolved PATH | history
sunshine-state-release build SPEC.json TREE OUT  &&  sunshine-state-release sign OUT --key FINGERPRINT
```

## Order of one update
1. Fetch `target.json`, `target.json.sig`; check signature, channel, serial, expiry, key rotation. Fetch `payload/<sha256>` and check them.
2. Resolve one full `pacman -Su` plus the required packages against a private copy of the sync databases.
3. Preflight (read-only): lock, restore-point boot, `sunshine-preflight`, space on `/`, `/boot` and the ESP, unexpected package conflicts,
   old packages in the cache, a dry run of every file change and config edit.
4. Download every package. Nothing has changed up to here.
5. Restore point: `sunshine-snapshot` if it works, plus a checked copy of `/boot` and the ESP.
6. Packages, retired packages, directories, files, retired files, config edits, units. Each: `prepared` (undo data on disk) -> `applying`
   -> `verified` in an fsynced journal.
7. Commit: all postconditions are observed again, then ledger, trust state, `installed.json`.

A failed or unverifiable step rolls the whole update back (`--no-auto-rollback` keeps it paused). After a power loss, `resume` finishes it or
`rollback` undoes it; neither needs the network. A step found in `applying` is run again, never believed. An interrupted pacman run is
repeated without `--needed` so that its hooks run again; only exact paths of the planned packages that no package owns may be overwritten.

## Ownership classes
| class | behaviour |
|---|---|
| `distro` | brought to the release; a locally edited copy is saved in `state/saved/<update>/` |
| `managed` | three-way merge; on a clash (or a merge that no longer parses) your file stays and the new defaults go to `PATH.sunshine-new` |
| `seed-once` | written once; later changes and deletion are respected |
| `user` | never written; `/etc/sunshine/state/user-paths` (one path per line) makes any path yours |

Config steps (`set_key`, `replace_line`, `mkdir`, `unit`) act once per definition, so your later choice stays. `replace_line` that finds
neither the old nor the new line **fails** (`"optional": true` reports it as skipped).

## Sources and mirrors
Without `--source` the client tries, in order: the last source that installed a release (`/var/lib/sunshine/state/last-good`), every line of
`/etc/sunshine/state/source`, then `SUNSHINE_STATE_URL` in `/usr/share/sunshine/channels.conf` (plain `NAME=value` lines, never evaluated).
Only `https://`, `file://` and absolute directories are accepted. The first one whose release verifies (signature, channel, serial floor, expiry)
is used; a dead, tampered, stale or wrong-channel mirror is skipped and named in the error when none works. `choose(..., prefer_newest=True)` takes
the highest serial instead.

## Trust and key rotation
Without its own `trust.json`, the root of trust is the `sunshine-keyring` package: the fingerprints in `/usr/share/repo-keys/sunshine.pins` and
`/etc/repo-keys/sunshine.pins`, with the public keys in `/usr/share/pacman/keyrings/sunshine-*.gpg`. The release channels `repo-2026` and `tools-2026` use the
same key, so a pacman database and a target state are judged by one list.
`/usr/share/sunshine-state/trust.json` (`{"channel": "stable", "accepted": ["FINGERPRINT"]}`) and `*.asc` next to it seed the trust.
Rotate in three releases: (1) signed by the old key, `accepted` = old+new, `keys.files` ships the new public key; (2) signed by the new key
(signing with both is fine); (3) `accepted` = new, `revoked` = old. The serial floor and revocations survive a rollback.
Releases expire (60 days by default): publish a new serial before that, even when nothing changed.

## Release description
```json
{"channel": "stable", "serial": 12, "release": "2026.12",
 "keys": {"accepted": ["..."], "revoked": []},
 "packages": {"required": ["sunshine-base"], "default": ["zen-browser"],
              "tombstones": [{"name": "old-pkg", "replaced_by": "new-pkg"}]},
 "files": [{"path": "/etc/sunshine/x.conf", "class": "managed", "source": "x.conf", "validator": "ini", "known": ["sha256 of older defaults"]}],
 "file_tombstones": [{"path": "/etc/sunshine/old", "known": ["sha256"]}],
 "steps": [{"id": "2026-12-timer", "type": "unit", "name": "x.timer", "enabled": true}],
 "limits": {"root_free_mb": 2048, "boot_free_mb": 200, "esp_free_mb": 50}}
```
`known` lists the digests of what earlier Sunshine versions shipped: this is how a system installed before the ledger existed is adopted.

## Limits (not built)
* No production key or release channel is published; the package ships no trust seed.
* Restoring the whole file-system snapshot is manual (Snapper / Timeshift / boot menu).
* Package undo needs the old packages in the cache. A pacman database damaged mid-write needs the snapshot.
* No automatic resume at boot; `sunshine-state-notice.service` only reports.
* No staged rollout, A/B slots, per-user (home) migrations, or secure-boot signing.
* Secrets in `/home` are never touched; the boot copy does not cover a bootloader written to the MBR gap (BIOS systems).

Tests: `tests/run.sh` (fake pacman and systemd, real gpg with throw-away keys, a killed process at every crash point).
