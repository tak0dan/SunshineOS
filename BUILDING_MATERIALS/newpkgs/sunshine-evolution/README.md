# sunshine-evolution

The Sunshine Evolution Engine: a target-state transformation and reconciliation system that brings an Arch-based installation (pure Arch or
any earlier Sunshine OS) to the current Sunshine OS target. It asks what the machine *is*, never which release it came from. The design is
in [`reports/DESIGN_Migration.md`](reports/DESIGN_Migration.md); how the code covers it is in
[`engine/docs/SPEC_ALIGNMENT.md`](engine/docs/SPEC_ALIGNMENT.md). The history of the prototype is in
`tak0dan/SunshineOS_Development-Testing` (directory `evolution-engine`, branch `development`).

```
sunshine-evolve --check --unverified    # look only
sunshine-evolve --plan  --unverified    # review a plan (cannot be applied)
sunshine-evolve --apply --trust-index INDEX.json --trust-policy POLICY.json --trust-keyring KEYRING.gpg
sunshine-evolve --verify | --repair | --history | --health | --rescue
```

New in 1.0:
* `--unverified` for the read-only modes (the default stays fail-closed; `--apply` and `--repair` always need verified trust);
* a system with no desktop gets the base only (`desktop = "none"`), instead of stopping to ask (design section 15);
* after a successful real apply, Core records `system.toml` and `capabilities.toml` from validation of the machine, not from the plan.

The Stage A Rust bootstrap (`engine/bootstrap-rust`) is packaged by `sunshine-update` in the SunshineOS repository.
Tests (offline, fixtures): `tests/run.sh`.
