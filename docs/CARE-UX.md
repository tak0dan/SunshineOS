# Sunshine Care: what the person sees

Presentation layer of the framework (`docs/FRAMEWORK-SPEC.md` section 7). The engine (`sunshine-care <verb>`) prints JSON or NDJSON events; the library
`care_ui.py` (`overlay/system/usr/local/lib/sunshine/`) turns them into words. `sunshine-care-show` does the same for any stream:

```
sunshine-care fix --events | sunshine-care-show        # live timeline, then the summary
sunshine-care-show result.json --report                 # report without personal data
sunshine-health --json | sunshine-care-show --health    # reduced mode when the engine is missing (says so)
```

## The first-aid timeline (every issue)
| Question | Where it comes from | Shown as |
|---|---|---|
| What is wrong | `checks[].name`, severity | `! name` (warning), `✘ name` (high/critical or failed), `↺ fixed: name` |
| Why it matters | `why` / `cause` | `Why it matters:` |
| What was seen | `evidence[]` (max 3) | `Seen:` |
| What I tried | `fixes[].ladder[]` | numbered rungs, each with its own result and error |
| What worked | state `verified` / `succeeded` | `✔ 2. Reinstall the kernel - worked and checked (4.2s)` |
| What you do by hand | `fixes[].manual[]` | `What you can do yourself:` with `$ exact command` |

Rung states are exactly the spec vocabulary; skipped rungs say why (`needs your confirmation`, `does not apply here`, `not needed`).
An `unverified` rung is shown as failed: it ran, but the problem is still there. Nothing is redrawn; each line is final, so logs and `ssh` stay readable.

## Words
- **Restart the computer** only when `reboot.needed`; **log out and back in** for `restart.logout`; **restart them** for services. Never "reboot required" or "re-login".
- Producers send `text_key` (`care.<area>.<id>`) plus `args`; the library translates the key, else the English `text`, else shows the key.
- All strings are in `overlay/system/usr/share/sunshine/i18n/{uk,es,fr}.tsv` (glossary: restore point, keyring, mirror, rollback as in `l10n/GLOSSARY.md`);
  `test/test_i18n_coverage.py` fails when one is missing.

## Report
`care_ui.report` removes the home path, user and host names, emails, IPv4 addresses, MACs, UUIDs and serial numbers before anything is shown or copied.
Not covered: IPv6 addresses and free text a person typed; read it before posting.

## Screenshots
`docs/img/care/fix-en.png`, `fix-uk.png` from `docs/care-samples/fix.json` (`tools/ansi-shot.py`). Look and spacing belong to the visual team (`docs/tools-style.md`).
