# Real runs of the newer packages

**Owner decision:** `sunshine-evolution`, `sunshine-unison`, `sunshine-lazarus` (no repo yet), `sunshine4` v2 branch.

## What

- Run the update engine and Unison on an installed system; Lazarus QEMU tests (never real block devices); sunshine4 UI seen running (headless Hyprland test fails with `CBackend::create`).

## State

Unit tests pass; no real runs.

Update 2026-12-18: real runs in an Arch container: sunshine-unison CLI (stack add/move, set, plan, apply, undo, settings), its TUI in a pty and the GUI offscreen for 15 s, and the Evolution Engine on the offline fixtures (--check, --plan, --verify, --history, --health). Not run: unison apply on a real desktop, evolution on an installed system, Lazarus, sunshine4. Packaging policy is now enforced by `test/test_packaging_policy.py`; the one deviation (`sunshine-fastfetch`) is in `research/430-owner-decisions.md`.

## Done when

Each package has a real-run result.

[← task hub](README.md)
