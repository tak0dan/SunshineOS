# Resume point (2026-12-01 ~17:10, usage limit reached; continue 18:10)

Done and verified:
- efiboot module reviewed, tests pass, integrated in ~/Projects/sunshine-lazarus (also boot cmdline + kexec/temp-fstab code, unit tests pass; not yet VM-tested)
- T4 root cause reproduced in Docker (image trusted retired key 8253..., pacman saw 0 packages; with 2FEC... 79). Fix + static guard in
  SunshineOS Development_Anesthesia: check it was committed/pushed (git log).
- T5 fix committed locally in ~/sunshineos-build/newpkgs/sunshine-snapshot (36/36 tests). Left: bump PKGBUILD to 0.1.1, publish
  (publish script was lost with /tmp: recreate in ~/sunshineos-build/tools-local), update pkgs/ links in SunshineOS and sunshineos-repo.
  Also call `sunshine-snapshot reconcile` from sunshine-doctor.

Shrimps (told to hand basic work to opencode helpers, write HANDOFF.md and stop):
  lazarus (~/lazarus-shrimps/<name>): diskprobe af8f6278af9181b46, kernelid abd1ead6123834159, fstab af0091a1dc45c785e,
    bootcfg a3b41b03b9801b68d, pkghealth a4b6e83ac47e6a7f7
  ~/shrimp-work/<name>: sddm aeb4f57e444ce4472, splash ad21e3154e671c868, plasma-theme a93d82ef4242bd6a6, keytool a457d516a0f7deecf,
    variants a39d073d32a187fcb, update-research a11c33e5e6c58dbd8
  Check each for HANDOFF.md / helper logs; their helpers' output is untrusted.

Then: lazarus route table + temp-fstab testing + repair runner + initramfs/GRUB entries + QEMU tests; T7 installer (ask owner which
instructions), T9 (confirm "ext4 hyprland dots" = end4; DankLinux shell); ISO sources-step order bug; see BACKLOG.md.
