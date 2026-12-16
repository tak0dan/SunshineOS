# Sunshine Store and UNI

**Owner decision:** Separate repositories `tak0dan/sunshine-store` and `tak0dan/UNI-pkg-manager` (own TODO there).

## State (checked 2026-12-16)

- Sunshine Store 0.12.16 and UNI 0.8.8 are published on GitHub.
- AUR recipes are current: `sunshine-store-git` 0.12.16.r3 and `uni-pkg-git` 0.8.8.r79; the Store recipe requires UNI 0.8.8 or newer.
- Sunshine repository release `repo-2026d` contains both packages. README and Store site version labels now match.
- Real Windows 10/11 installer, Microsoft Store source, and non-ASCII Start menu checks remain open; see each project's TODO.

## What

- Remaining store plan: mobile interface (default only on Android), touchpad gestures, UniGetUI-class features, .exe/.deb/.rpm release assets, one OS-agnostic bootstrap command in the README, UNI logo.
- Investigate the Windows install failure in the `nonascii` stress job (Start menu shortcut assertion) on a real Windows VM.

## State

Store 0.11.2 / UNI 0.7.1 released; 0.8.0/0.12.0 work held.

## Done when

Items shipped with tests; README and site updated.

[← task hub](README.md)
