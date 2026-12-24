# Minimal Arch system for the fault-injection harness (no kernel, no network at test time; packages come from a local file:// repo)
FROM archlinux:latest
RUN pacman -Sy --noconfirm --needed python sudo rsync gnupg curl diffutils findutils tar util-linux procps-ng psmisc kmod >/dev/null 2>&1 \
 && pacman -Scc --noconfirm >/dev/null 2>&1; rm -rf /var/cache/pacman/pkg/* /var/lib/pacman/sync/*
