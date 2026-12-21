#!/usr/bin/env bash
# Adds the BlackArch repository by hand (no strap script). The key is fetched by its fingerprint and checked to belong to BlackArch before it is trusted.
# args: id user home   (runs as root)
ID=$1; U=$2; H=$3
FPR=4345771566D76038C7FEB43863EC0ADBEA87E4E3
PACMAN_CONF=${PACMAN_CONF:-/etc/pacman.conf}
PACMAN_GNUPG_HOME=${PACMAN_GNUPG_HOME:-/etc/pacman.d/gnupg}
grep -q '^\[blackarch\]' "$PACMAN_CONF" && exit 0
pacman-key --recv-keys "$FPR" --keyserver keyserver.ubuntu.com || exit 1
actual=$(gpg --homedir "$PACMAN_GNUPG_HOME" --batch --with-colons --fingerprint --list-keys "$FPR" 2>/dev/null |
    awk -F: '$1 == "fpr" { print toupper($10); exit }')
[[ $actual == "$FPR" ]] || { echo "BlackArch key fingerprint mismatch (expected $FPR, got ${actual:-none})"; pacman-key --delete "$FPR" 2>/dev/null; exit 1; }
pacman-key --lsign-key "$FPR" || { echo "could not locally trust BlackArch key $FPR"; exit 1; }
printf '\n[blackarch]\nServer = https://ftp.halifax.rwth-aachen.de/blackarch/$repo/os/$arch\n' >> "$PACMAN_CONF"
pacman -Sy --noconfirm || exit 1
