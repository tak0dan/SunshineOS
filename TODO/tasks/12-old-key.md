# Transition for systems that trust the old signing key

**Owner decision:** `scripts/publish-transition.sh` in `sunshineos-repo`.

## What

- A keyring package signed by the old key from the owner's desktop so old installs trust the new key; throwaway-key container test exists.

## State

The current 2026-D signer is in the build keyring and signs the published `repo-2026d` channel. The release includes the existing signed key statement and trust history. Updating an old installation that trusts only the revoked key through the new `sunshine-update` recovery flow is still unverified in a VM.

Update 2026-12-18: the 2026-C to 2026-D recovery (`sunshine-update --repair-current-repo-trust`) was run for real in an Arch container against the published repo-2026d channel with real pacman, pacman-key and gpg: before the repair `pacman -Sy` refuses the database, after it syncs, and a second run changes nothing (`test/old-key-container.sh`). A VM run is still open. The oldest channel (`repo`, key 2FEC...) still needs the owner's key: see `research/430-owner-decisions.md` item 8.

## Done when

Old installs update to the new channel.

[← task hub](README.md)
