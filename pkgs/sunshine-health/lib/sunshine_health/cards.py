# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""The confirmation card shown before EVERY repair rung is applied (and written to the log when --yes stands in for the answer).

Six parts, in plain words: 1 the problem, 2 what will be done (the exact commands), 3 the risks, 4 how it is fixed and the fallback rung,
5 how to examine the problem first (read-only commands), 6 how to roll back. The problem, the commands and the fallback come from the check result and
the ladder; the risks, the examine commands and the rollback live HERE, once per check (CARDS), with an optional override per rung ("check/rung").
tests/test_cards.py fails when any check with a repair has no entry, so a new fix cannot ship without its card."""
from .texts import ui

PARTS = ("problem", "does", "risks", "how", "examine", "rollback")
LABELS = {"problem": "1. The problem: ", "does": "2. What will be done: ", "risks": "3. Risks: ", "how": "4. How it is fixed, and the fallback: ",
          "examine": "5. Look at it first (read-only commands): ", "rollback": "6. How to roll back: "}


def C(risks, examine, rollback):
    return {"risks": risks, "examine": examine, "rollback": rollback}


CARDS = {
    "pacman-lock": C("Removes /var/lib/pacman/db.lck. If a package manager really is running, removing its lock can corrupt the package database. Takes a second.",
                     "ps aux | grep -E 'pacman|paru|yay'      # nothing must be running\nls -l /var/lib/pacman/db.lck",
                     "A lock file holds no data; pacman makes a new one when it needs it. Nothing to undo."),
    "pacman-db": C("Moves broken entries of /var/lib/pacman/local aside and reinstalls those packages over their existing files (--overwrite '*'): files of those packages are replaced by the packaged ones. Needs the package cache or the network; can take minutes.",
                   "pacman -Dk      # the package database check\nls /var/lib/pacman/local | head",
                   "The moved entries stay in /var/lib/sunshine/health/db-backup/; move them back with mv to undo. Replaced files cannot be recovered except from a restore point (sunshine-snapshot list)."),
    "pacman-deps": C("Installs or upgrades packages (pacman -Syu / -S). A full upgrade changes many packages, needs the network and can take a long time; a broken upgrade can leave the system not booting, so do not power off.",
                     "pacman -Dk      # missing or broken dependencies\npacman -Qu      # what an upgrade would change",
                     "Boot or roll back to the restore point made first (sunshine-snapshot list); or reinstall older versions from /var/cache/pacman/pkg with pacman -U."),
    "pacman-conf": C("Replaces /etc/pacman.conf by the shipped one; your own edits of that file are lost (the restore tool keeps the old file next to it as pacman.conf.broken when it replaces it). Takes a second.",
                     "pacman-conf --repo-list\ngrep -n '^\\[' /etc/pacman.conf",
                     "Copy the old file back if it was kept: sudo cp /etc/pacman.conf.broken /etc/pacman.conf; otherwise take it from the restore point (sunshine-snapshot list)."),
    "repo-order": C("Rewrites the order of the repository sections in /etc/pacman.conf. A wrong order can make pacman take a package from the wrong repository. Takes a second.",
                    "grep -n '^\\[' /etc/pacman.conf      # the sections in order",
                    "A backup /etc/pacman.conf.pre-repo-order is made: sudo cp /etc/pacman.conf.pre-repo-order /etc/pacman.conf"),
    "sunshine-repo": C("Adds or repairs the [sunshine] section and its signing key in /etc/pacman.conf; you trust the packages of that repository. Needs the network for the key. Takes seconds.",
                       "grep -n -A3 '^\\[sunshine\\]' /etc/pacman.conf\npacman-conf --repo-list",
                       "Edit /etc/pacman.conf and delete the [sunshine] section, or restore the file from the restore point (sunshine-snapshot list)."),
    "family-repos": C("Switches on the extra repositories this Sun names (their key is checked) in /etc/pacman.conf; more repositories mean more packages you trust. Needs the network.",
                      "pacman-conf --repo-list\ncat /var/lib/sunshine/flavor",
                      "Remove the sections it added from /etc/pacman.conf (sunshine-repos lists them) or restore the file from the restore point."),
    "keyring": C("Re-creates or refreshes the package signing keys. While the keyring is half built, installs fail; a wrong key set would make pacman trust the wrong packages (the keys come from the signed keyring package). Can take a minute; may need the network.",
                 "pacman-key --list-keys | head\npacman -Q archlinux-keyring\nsudo pacman -Syy      # 'invalid or corrupted package' shows the problem",
                 "A new keyring is built beside the old one and swapped in only when it works. The old one stays in /etc/pacman.d/gnupg.old when the tool made one; otherwise rebuild with sudo pacman-key --init && sudo pacman-key --populate."),
    "mirrors": C("Replaces the list of download servers /etc/pacman.d/mirrorlist. Needs the network to rank mirrors. A bad list makes updates fail or slow, never harms files already installed.",
                 "head -20 /etc/pacman.d/mirrorlist\ncurl -sI https://geo.mirror.pkgbuild.com | head -1",
                 "The old list is kept: sudo cp /etc/pacman.d/mirrorlist.sunshine-old /etc/pacman.d/mirrorlist (or mirrorlist.bak made by the ranking tool)."),
    "partial-upgrade": C("Runs a full system upgrade (pacman -Syu / -Syyu): changes many packages, needs the network, can take a long time and may need a restart afterwards. Do not power off meanwhile.",
                         "pacman -Qu      # what is out of date\ncat /var/lib/sunshine/partial_upgrade",
                         "Boot or roll back to the restore point made first (sunshine-snapshot list); older package versions can be reinstalled from /var/cache/pacman/pkg with pacman -U."),
    "package-cache": C("Deletes old package files from /var/cache/pacman/pkg. Frees space; you lose the ability to downgrade to the removed versions without downloading them. No data of yours is touched. Takes seconds.",
                       "du -sh /var/cache/pacman/pkg\npaccache -d      # dry run: what would go\nls /var/cache/pacman/pkg | wc -l",
                       "Deleted files cannot be restored, but the packages can be downloaded again (pacman -Sw NAME, or the Arch Linux Archive for old versions)."),
    "changed-files": C("Reinstalls the packages that lost or changed files; their files under /usr are replaced by the packaged ones, so local edits to packaged files outside /etc are lost (/etc files you changed stay as .pacnew). From the cache needs no network; from a mirror it does and takes minutes.",
                       "pacman -Qkk NAME      # which files differ\nsudo sunshine-selfheal verify",
                       "Replaced files cannot be recovered except from a restore point (sunshine-snapshot list); if you edited a packaged file, copy it somewhere first."),
    "pacnew": C("Merges configuration .pacnew files where it is safe (the file is identical or you never edited it) and leaves the others. Takes seconds; a wrongly merged config can change a service's behaviour.",
                "find /etc -name '*.pacnew' -o -name '*.pacsave'\ndiff /etc/FILE /etc/FILE.pacnew",
                "Merged files are backed up by the merge tool next to the original (FILE.sunshine-save) or are in the restore point; copy the backup back to undo."),
    "disk-space": C("Deletes data to free space: cached packages (can be downloaded again), old journal logs (lost for good) and crash dumps (lost for good); the last rung also empties the whole cache of uninstalled packages. Never your files in /home. Takes seconds.",
                    "df -h\nsudo du -xh / --max-depth=2 | sort -h | tail -20\npaccache -d\njournalctl --disk-usage\nls /var/lib/systemd/coredump",
                    "Deleted logs and crash dumps cannot be undone; deleted packages can be downloaded again (pacman -Sw). Nothing else is removed."),
    "journal-size": C("Deletes the oldest system log entries so the journal is smaller; old log lines are lost for good, which can hide the cause of an earlier problem. Takes seconds.",
                      "journalctl --disk-usage\nls -lh /var/log/journal",
                      "Cannot be undone: deleted log entries are gone. Save what you need first: journalctl -b -1 > ~/old-boot.log"),
    "time-sync": C("Turns on network time (and starts the time service). The clock may jump; jobs scheduled by time can run again or be skipped. Needs the network afterwards to stay correct.",
                   "timedatectl status\nsystemctl status systemd-timesyncd",
                   "sudo timedatectl set-ntp false (and sudo systemctl disable --now systemd-timesyncd.service) turns it off again; the clock keeps the time it has."),
    "initramfs": C("Rebuilds or reinstalls the kernel image and initramfs in /boot. A failure half way can leave the computer unable to boot; the tools build new files beside the old ones and swap them in only when complete. Takes about a minute; the package rungs need the cache or the network.",
                   "ls -l /boot /usr/lib/modules\nsudo mkinitcpio -P -n      # dry run if supported\nlsinitcpio /boot/initramfs-linux.img | head",
                   "Choose the older kernel in the boot menu (the fallback entries) or boot the live medium and run sudo sunshine-rescue repair; an older kernel can be reinstalled from /var/cache/pacman/pkg with pacman -U."),
    "bootloader-entries": C("Regenerates the GRUB menu (grub.cfg) or reinstalls the boot loader. If this goes wrong, the computer may not start. Takes seconds to a minute.",
                            "grep -c menuentry /boot/grub/grub.cfg\nls -l /boot/grub/grub.cfg\nefibootmgr -v      # on EFI",
                            "Keep a copy first: sudo cp /boot/grub/grub.cfg /boot/grub/grub.cfg.before. If the machine does not start, boot the live medium and run sudo sunshine-rescue repair."),
    "grub-btrfs": C("Enables a background watcher and regenerates the GRUB menu with the snapshot entries. May install a package (needs the network) and rewrites grub.cfg: a mistake there can stop the boot. Takes seconds.",
                    "systemctl status grub-btrfsd\ngrep -c snapshot /boot/grub/grub.cfg",
                    "sudo systemctl disable --now grub-btrfsd.service, then sudo grub-mkconfig -o /boot/grub/grub.cfg; remove the package with pacman -R grub-btrfs if it was installed."),
    "microcode": C("Installs the CPU microcode package and regenerates the boot menu so it loads early. Needs the network; takes about a minute; a restart is needed for it to apply.",
                   "grep -m1 vendor_id /proc/cpuinfo\npacman -Q intel-ucode amd-ucode",
                   "sudo pacman -R PACKAGE and sudo grub-mkconfig -o /boot/grub/grub.cfg (the CPU then runs the microcode of its firmware)."),
    "restore-points": C("Sets up restore points (snapshots) and makes one; snapshots use disk space that grows as files change. Takes seconds to a minute.",
                        "sunshine-snapshot list\nsnapper list-configs\ndf -h /",
                        "sunshine-snapshot delete ID removes the restore point; the setup can be undone with sunshine-fix reset-snapper (it deletes ALL restore points)."),
    "sun-identity": C("Rewrites /etc/os-release and the other identity files of this Sun. Programs that read them see the new name; nothing else changes. Takes a second; the reinstall rung needs the network.",
                      "cat /etc/os-release\ncat /var/lib/sunshine/flavor\npacman -Qkk sunshine-base",
                      "The identity files belong to sunshine-base; restore them from the restore point or by reinstalling it: sudo pacman -S sunshine-base."),
    "dkms": C("Builds kernel modules for the installed kernels and may regenerate the initramfs; takes minutes and uses CPU. A failed build leaves the module missing (a driver may not load until it works).",
              "dkms status\npacman -Q linux linux-headers",
              "sudo dkms remove MODULE/VERSION --all removes the built modules; the old kernel keeps working."),
    "failed-units": C("Restarts the failed services, or clears their failed mark. A restart briefly interrupts the service and its programs (a running download or session of it ends); a service that fails again shows up again.",
                      "systemctl --failed\nsystemctl status UNIT\njournalctl -u UNIT -b --no-pager | tail -30",
                      "sudo systemctl stop UNIT stops it again; the failed mark itself carries no data. Nothing to restore."),
    "display-manager": C("Enables the login screen (SDDM) so it starts at boot; it may install the package (needs the network). On the next boot you get the graphical login. Takes seconds.",
                         "systemctl status display-manager\nsystemctl is-enabled sddm\nls /usr/lib/systemd/system/sddm.service",
                         "sudo systemctl disable sddm.service (and sudo pacman -R sddm if it was installed)."),
    "network": C("Restarts the network service or the DNS resolver: your connection drops for a few seconds, SSH and downloads over it may break.",
                 "nmcli general status\nresolvectl status\nping -c2 1.1.1.1",
                 "Nothing to undo: the service starts again with the same settings. If the connection does not return: sudo systemctl restart NetworkManager."),
    "fstab": C("Edits /etc/fstab: adds nofail to lines whose device is missing, or switches those lines off. A wrong edit can stop the computer from booting normally or leave a disk unmounted. Takes a second.",
               "cat /etc/fstab\nlsblk -f\nsudo findmnt --verify",
               "A backup is kept: sudo cp -a /etc/fstab.sunshine-save /etc/fstab"),
    "readonly-root": C("Remounts / as writable (mount -o remount,rw /). The kernel made it read-only because of an error, so writing again can spread damage; back up important files first. Takes a second.",
                       "findmnt -no OPTIONS /\ndmesg | grep -iE 'error|remount|readonly' | tail\nsudo journalctl -k -b | grep -i ext4",
                       "sudo mount -o remount,ro / makes it read-only again (it will refuse while files are open for writing); a reboot also resets it."),
    "gpu-driver": C("Installs a graphics driver (needs the network, can take minutes) and may need a restart; a wrong or failing driver can leave the screen black until you choose the old setup at boot.",
                    "lspci -k | grep -A3 -E 'VGA|3D'\npacman -Qs 'nvidia|mesa|xf86-video'",
                    "Remove the installed driver package (sudo pacman -R PACKAGE) or roll back to the restore point (sunshine-snapshot list); from a black screen use a text console (Ctrl+Alt+F3)."),
    "nvidia": C("Installs the NVIDIA driver or rebuilds its kernel modules; takes minutes, may need the network, and a restart afterwards. A failing driver can leave the screen black.",
                "nvidia-smi\ndkms status\nlspci -k | grep -A3 NVIDIA\njournalctl -b | grep -i nvidia | tail",
                "sudo pacman -R the nvidia packages and sudo mkinitcpio -P, or roll back to the restore point; from a black screen use a text console (Ctrl+Alt+F3)."),
    "restart-needed": C("Restarts services that still run an old library: they stop for a moment and programs depending on them (a desktop component, a download) may restart or end. Unsaved work in the desktop can be lost; login, session and bus services are never restarted, they need a computer restart.",
                        "sudo sunshine-health explain restart-needed\nneedrestart -r l      # when installed\nsystemctl status UNIT",
                        "Nothing to undo; a service that does not come back: sudo systemctl start UNIT. Save your work before saying yes."),
    "reboot-pending": C("Restarts the computer: every open program closes and unsaved work is LOST. Takes about a minute.",
                        "uname -r; ls /usr/lib/modules\ncat /var/lib/sunshine/reboot-recommended",
                        "A restart cannot be undone, but nothing on disk changes; you can decline and restart later at a good moment."),
    "running-kernel": C("Restarts the computer into the installed kernel: every open program closes and unsaved work is LOST. Takes about a minute.",
                        "uname -r; ls /usr/lib/modules\npacman -Q linux",
                        "A restart cannot be undone; the older kernel stays in the boot menu if the new one does not work."),
    "fs-btrfs-devstats": C("Starts a repairing scrub: reads the whole filesystem and rewrites bad copies from good ones. Heavy disk load for minutes to hours (it runs in the background); on a failing disk the load can make it worse, so back up first.",
                           "sudo btrfs device stats /\nsudo smartctl -a /dev/DISK\nsudo btrfs scrub status /",
                           "A scrub only rewrites data that has a good copy; it can be stopped with sudo btrfs scrub cancel /. Rewritten blocks cannot be reverted; a restore point (snapshot) does not protect against disk errors."),
    "fs-btrfs-allocation": C("Balance rewrites chunks and needs a little free space to work: with about 1 GiB or less unallocated it can fail with 'No space left on device' (that does no harm, it just stops). It loads the disk for seconds to minutes; the first step (usage 0) only drops completely empty chunks and moves no data.",
                             "sudo btrfs filesystem usage /\nsudo btrfs filesystem df /\nsudo btrfs balance status /",
                             "A balance cannot be undone but it only repacks chunks and loses no data; stop it with sudo btrfs balance cancel /. If it fails for lack of space, free space first (sunshine-fix storage, delete old snapshots) and run it again."),
    "fs-btrfs-scrub": C("Starts a repairing scrub in the background: heavy disk load for minutes to hours; slows the computer meanwhile.",
                        "sudo btrfs scrub status /\nsudo btrfs device stats /",
                        "Stop it with sudo btrfs scrub cancel /; repaired blocks cannot be reverted (they were bad before)."),
    "fs-btrfs-qgroup": C("Rebuilds the quota accounting of the filesystem (btrfs quota rescan): disk load for a while, quota numbers are off until it finishes. Changes no files.",
                         "sudo btrfs qgroup show /\nsudo btrfs quota rescan -s /",
                         "Nothing to undo; the rescan only recomputes numbers. Stop quotas altogether with sudo btrfs quota disable /."),
    "fs-btrfs-timers": C("Enables the periodic maintenance timers (scrub, balance, trim): they run later in the background and use the disk when they run. Takes a second now.",
                         "systemctl list-timers | grep -i btrfs\nsystemctl status btrfs-scrub.timer",
                         "sudo systemctl disable --now TIMER.timer for each timer it enabled."),
    "fs-fragmentation": C("Defragments large files (btrfs defragment / e4defrag): heavy disk load, can take a long time; on Btrfs defragmenting breaks sharing with snapshots and can use much more space (a full disk can run out). Back up important data first.",
                          "sudo filefrag FILE\nsudo btrfs filesystem usage /\nsudo btrfs subvolume list /",
                          "Cannot be undone: extents stay rewritten. A restore point taken before keeps the old data in the snapshot (it then holds both copies)."),
    "fs-ext-state": C("Forces a filesystem check at the next boot (tune2fs): the next start takes longer; the check fixes errors by itself and the old schedule is put back afterwards. Checking a damaged filesystem can discard damaged files.",
                      "sudo dumpe2fs -h /dev/DISK | grep -iE 'state|mount count|checked'\nsudo journalctl -k -b | grep -i ext4",
                      "sudo tune2fs -c OLDMAX /dev/DISK restores the schedule (the old value is in /var/lib/sunshine/health/fsck-scheduled.json); files an fsck discards go to lost+found."),
    "fs-ext-fragmentation": C("Defragments directories with e4defrag: disk load, can take a long time; a power cut during it is safe on ext4 but the load slows the computer.",
                              "sudo e4defrag -c /DIR\nsudo filefrag FILE",
                              "Cannot be undone; the data stays intact, only its layout on disk changes."),
    "fs-xfs": C("Reorganises an XFS filesystem online (xfs_fsr) on rotational disks: disk load for a while (it stops at its own time limit); data is not changed.",
                "sudo xfs_db -r -c frag /dev/DISK\nsudo xfs_info /",
                "Cannot be undone; only the layout changes. Stop it with Ctrl+C."),
    "fs-vfat-dirty": C("Unmounts the FAT boot partition, repairs it with fsck.vfat and mounts it again. While unmounted the boot files are not visible; files the repair cannot place may be dropped. Back up /boot or the EFI folder first.",
                       "findmnt /boot/efi /efi /boot\nsudo fsck.vfat -n /dev/DISK      # -n = read-only check",
                       "A repair cannot be undone; back up first: sudo cp -a /boot/efi /root/efi-backup. If the machine does not start afterwards, boot the live medium and run sudo sunshine-rescue repair."),
    "fs-offline-check": C("Checks and repairs an UNMOUNTED filesystem (e2fsck / xfs_repair / fsck.vfat; btrfs check --repair only as a last resort, which can make things worse). The device must be unmounted: it refuses a mounted one. A repair can discard damaged files; run it from the rescue system.",
                          "sudo e2fsck -n /dev/DISK      # -n = read-only\nsudo btrfs check --readonly /dev/DISK\nsudo xfs_repair -n /dev/DISK",
                          "A repair cannot be undone. Back up first (sudo ddrescue /dev/DISK image.img, or btrfs restore); files an fsck discards go to lost+found."),
    "fs-trim": C("Enables the weekly fstrim timer that tells the SSD which blocks are free; runs in the background once a week. Takes a second now.",
                 "systemctl status fstrim.timer\nlsblk --discard",
                 "sudo systemctl disable --now fstrim.timer"),
}


def meta(check_id, rung_id=""):
    """risks / examine / rollback of one rung: the override of "check/rung" when there is one, else the check's own entry; None when there is none"""
    base = CARDS.get(check_id)
    if base is None:
        return None
    return {**base, **CARDS.get(f"{check_id}/{rung_id}", {})}


def auto_risks(strat):
    """risks that follow from how the rung is built (so no entry has to repeat them)"""
    out = []
    if strat.net:
        out.append("Needs the internet; if the connection drops half way the rung fails and the next one is tried.")
    return out


def build(ch, r, strat, steps, rungs, restore_point=None):
    """the six parts of the card as a dict of strings"""
    m = meta(ch.id, strat.id) or {"risks": "", "examine": "", "rollback": ""}
    me = rungs.index(strat) if strat in rungs else -1
    later = [s for s in rungs[me + 1:]] if me >= 0 else []
    if later:
        how = f"Rung '{strat.id}': {strat.why}. If it fails or the check still finds the problem, the next rung is tried: " + "; ".join(
            f"{'by hand' if s.manual else s.id}: {s.why}" for s in later[:3]) + ("; ..." if len(later) > 3 else "") + ". The check is run again after the rung."
    else:
        how = f"Rung '{strat.id}': {strat.why}. The check is run again afterwards."
    cmds = "\n".join(f"      {' '.join(map(str, st.argv))}   # {st.why}" for st in steps)
    risks = " ".join([m["risks"]] + auto_risks(strat) + (["A reboot or typed confirmation is asked separately."] if any(st.typed for st in steps) else []))
    rb = m["rollback"]
    if restore_point is True:
        rb += "\nA restore point 'sunshine-health: before repairs' was made before the first repair: sunshine-snapshot list shows it, pick it in the boot menu snapshots or open it with sunshine-snapshot restore."
    elif restore_point is False:
        rb += "\nNo restore point could be made this time."
    return {"problem": f"{ch.id} ({r.severity}): {r.reason}", "does": "\n" + cmds, "risks": risks.strip(), "how": how,
            "examine": "\n" + "\n".join("      " + l for l in m["examine"].splitlines()), "rollback": rb}


def render(card):
    """the card as text lines (labels in the session language)"""
    lines = []
    for k in PARTS:
        v = card[k]
        first, *rest = v.splitlines() or [""]
        lines.append("  " + ui(LABELS[k]) + first)
        lines += ["  " + l if l.startswith("      ") else "      " + l for l in rest]
    return "\n".join(lines)
