# Finish testing the features shipped untested in 1.9

**Owner decision:** From the 1.9 release notes (`docs/RELEASE-NOTES-1.9.md`).

## What

- Swap of 2x RAM, no swap, encrypted installation, the graphical installer's swap page, a disk too small for the default swap.
- `sunshine-bootguard`: real automatic rollback after a failed update.
- Boot menu on real firmware and Ventoy; NVIDIA/AMD/hybrid hardware with `sunshine-hwdetect`; hibernation on real hardware (VirtualBox's graphics driver could not suspend).
- Upgrading real old installations; the converge path on a plain Arch system.

## State

Default install, boot menu, repair mode, safe graphics and hibernation with resume were tried in a VM.

Update 2026-12-18 (sweep 430): no ISO exists on this machine (no `out/fast`, `out/fast-prev` or release part files), so the VM items could not be tried; see `research/430-todo-sweep.md`. Container checks passed for the converge path on plain Arch up to the base package (key trust, repo, system upgrade); the 2.4 GB base install did not finish in 15 minutes.

## Done when

Each item verified or defects filed.

[← task hub](README.md)
