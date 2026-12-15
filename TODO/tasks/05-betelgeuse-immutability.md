# Betelgeuse: Fedora-level immutability

**Owner decision:** Owner: "work on Betelgeuse's immutability. Go Fedora level of immutability."

## What

- Parity with Fedora Silverblue/Kinoite/Bazzite: read-only root, staged atomic updates applied at reboot, rollback from the boot menu, boot counting with automatic fallback, recorded package layering (like rpm-ostree install), /etc merge, /var and /home persistence, toolbox/distrobox and Flatpak for mutable work, integrity (fs-verity/composefs or checksums), factory reset.
- Research prior art with reusable licences (ostree, bootc, blendOS, Arkdep, ashos, frzr, SteamOS atomupd); earlier research: `program/STEAMOS-ARCHITECTURE.md` (owner machine) and `sunshine-bootguard` in this repo.
- Implementation as a new repo `sunshine-atomic` (CLI status/update/rollback/layer/deploy/reset/check), boot menu entry per deployment, `sunshine-update` goes through it on Betelgeuse, pacman hook that blocks accidental changes and explains layering.
- Definition: `pkgs/sunshine-starmap/flavors/betelgeuse.json`.

## State

Research and design started; nothing merged.

## Done when

In QEMU: staged update, reboot into it, deliberate failed update falls back automatically, layered package survives an update, factory reset works.

[← task hub](README.md)
