# Transition for systems that trust the old signing key

**Owner decision:** `scripts/publish-transition.sh` in `sunshineos-repo`.

## What

- A keyring package signed by the old key from the owner's desktop so old installs trust the new key; throwaway-key container test exists.

## State

The current 2026-D signer is in the build keyring and signs the published `repo-2026d` channel. The release includes the existing signed key statement and trust history. Updating an old installation that trusts only the revoked key through the new `sunshine-update` recovery flow is still unverified in a VM.

## Done when

Old installs update to the new channel.

[← task hub](README.md)
