# Framework automation: selfheal, bootstrap, hooks (implements FRAMEWORK-SPEC sections 5 and 10)

| piece | where | what |
|---|---|---|
| bootstrap | `/usr/lib/sunshine/bootstrap.sh` | first line of every tool: `sc_need LIB` restores a missing library (selfheal, else the embedded repair from the fallback payload), exit 4 with recovery commands otherwise; `sc_require CMD [pkg]` |
| selfheal | `sunshine-selfheal verify\|repair\|status\|manifest\|refresh-fallback\|manual\|preflight\|auto` | checks files against `/usr/share/sunshine/integrity/*.manifest`; restores from pacman cache, repositories, `framework.tar.zst` (two copies), offline payload; a copy is used only when its sha256 matches |
| manifest | `tools/make-manifest.sh` | made by `tools/stage-base.sh` from the final package tree; `ROOT.sha256` holds the hash of every manifest and of the payload |
| hook runner | `/usr/lib/sunshine/hook-run` | every pacman hook and unit runs through it: timeout, journal, `/run/sunshine/hook-failures`, always exit 0; `--core` ignores the switch (readonly) |
| catalogue | `usr/share/sunshine/automation.d/*.toml` | `tools/gen-automation.py` turns it into hooks and units at build |
| preflight | `usr/share/sunshine/tools.d/<tool>.toml` | commands (with providing package) and files a tool needs: `sunshine-selfheal preflight [--install] [TOOL]` |

Switches: `/etc/sunshine/care.conf`, `[automation]`, `ID = on|off` (`hook-run --list|--enable ID|--disable ID`); `auto_selfheal = off` stops automatic repair.
Journal: `/var/lib/sunshine/care/journal/{hooks,selfheal}.jsonl`. Tests: `python -m pytest test/test_selfheal.py`.
Not here yet: `kernel-keep`, `post-initramfs-verify`, `post-boot-entry`, user units (notify, updates), the Sunshine-channel restore source, `partial-upgrade-guard` abort mode.
