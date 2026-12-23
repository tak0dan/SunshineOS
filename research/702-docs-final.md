# 702 Docs final: README brought in line with measured evidence (2026-12-23)

Files: README.md, README.uk.md, this report.

- Comparative claims: the unmeasured superlatives for Eliz ("the easiest, most welcoming") and Capella ("strong") were removed. No "faster/lighter/better" wording remains. A new section "Measured against other distributions" carries the 695 numbers (desktop in about 24 s vs 90-96 s; idle RAM 1271 MB vs 1045-1330; ISO 3.88 GB vs 2.47-3.90) with n=1 and no variance stated, and lists wins, ties and losses (ISO size, idle RAM vs CachyOS/EndeavourOS, GRUB only, no f2fs/zfs, ext4 shown as default, 11 vs 19 desktops).
- Compression profiles: table of Standard Zstd 15 (about 3.88 GB), Compact Zstd 22 (about 3.68 GB), Performance Zstd 11 (about 3.89 GB), Alpha Zstd 1 (about 4.36 GB) with build times, from tools/release-budget.json. Marked as the unpublished candidate; the published 13.4.8.1.17 sizes were kept and labelled as already published. Nothing is claimed as published.
- Filesystems row now says ext4, btrfs and xfs are offered (695 found xfs understated) and that ext4 was shown first.
- Known limits section: Sol and Priorus stable only, Eirwen/Midra/Temple beta, install matrix coverage (300 planned; RC ISO: 3 installs + 2 refusals; harness-only failures), Hyprland low-RAM not measured, Secure Boot, WSL.
- Stability labels untouched. Old "222 planned cases, two passed" sentence replaced by the 440 figures.

Tests: test/test_readme_facts.py 5 passed.

Unverified: sizes come from release-budget.json, not from the in-progress rebuild's profiles.tsv (not read); 440 matrix numbers are from a file dated 16:00 and may be stale; the RC may have been updated since 695. The Ukrainian text is a translation by the agent and has not been reviewed by a native speaker.
