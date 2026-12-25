# shellcheck shell=bash
# Which kernel is which: the version of a kernel package comes from what pacman owns, never from file dates or from "the newest directory".
# A directory under /usr/lib/modules that no package owns, next to one that a package does own (left behind after a downgrade or a removal), is not the kernel.
#   sk_dirs [ROOT]                    lines "VERSION<TAB>PKGBASE": one per kernel package, the newest version pacman owns (else the newest)
#   sk_verify [ROOT]                  lines "PKGBASE<TAB>kernel|initramfs|fallback<TAB>FOUND<TAB>EXPECTED" for every boot file built for another version
#   sk_fix VERSION PKGBASE WHAT [ROOT]  rewrite that file beside the old one (kernel: copy of the owned vmlinuz; initramfs: mkinitcpio), then swap
# ROOT is a fake or mounted root (empty = this system).
sk_dirs() {
  local R=${1:-} d b
  local -A first=() pick=()
  local order=() pm=(pacman); [ -z "$R" ] || pm+=(-r "$R")
  while read -r d; do   # newest version first
    [ -f "$d/vmlinuz" ] || continue
    b=linux; [ -f "$d/pkgbase" ] && b=$(<"$d/pkgbase")
    [ -n "${first[$b]:-}" ] || { first[$b]=${d##*/}; order+=("$b"); }
    [ -z "${pick[$b]:-}" ] && "${pm[@]}" -Qqo "$d/vmlinuz" >/dev/null 2>&1 && pick[$b]=${d##*/}
  done < <(printf '%s\n' "$R"/usr/lib/modules/*/ | sed 's|/$||' | sort -rV)
  # a kernel pacman does not own at all (built by hand, no readable database) keeps its newest version
  for b in "${order[@]}"; do printf '%s\t%s\n' "${pick[$b]:-${first[$b]}}" "$b"; done
}
sk_image_version() { file -b "$1" 2>/dev/null | sed -n 's/.*[ ,]version \([^ ,]*\).*/\1/p'; }
sk_initrd_version() { lsinitcpio -a "$1" 2>/dev/null | sed -n 's/^[=> ]*Kernel: *//p' | head -n1; }
sk_verify() {
  local R=${1:-} v b f w got
  while IFS=$'\t' read -r v b; do
    f=$R/boot/vmlinuz-$b
    if [ -s "$f" ]; then got=$(sk_image_version "$f"); [ -z "$got" ] || [ "$got" = "$v" ] || printf '%s\tkernel\t%s\t%s\n' "$b" "$got" "$v"; fi
    for w in initramfs fallback; do
      f=$R/boot/initramfs-$b.img; [ $w = initramfs ] || f=$R/boot/initramfs-$b-fallback.img
      [ -s "$f" ] && [ -r "$f" ] || continue
      got=$(sk_initrd_version "$f")
      [ -z "$got" ] || [ "$got" = unknown ] || [ "$got" = "$v" ] || printf '%s\t%s\t%s\t%s\n' "$b" "$w" "$got" "$v"
    done
  done < <(sk_dirs "$R")
}
sk_fix() {   # a failure leaves the old file in place
  local v=$1 b=$2 w=$3 R=${4:-} tmp dst
  tmp=$(mktemp "$R/boot/.sk.XXXXXX") || return 1
  case $w in
    kernel) dst=$R/boot/vmlinuz-$b
      cp --sparse=never --reflink=never "$R/usr/lib/modules/$v/vmlinuz" "$tmp" && [ -s "$tmp" ] && cmp -s "$R/usr/lib/modules/$v/vmlinuz" "$tmp" && chmod 644 "$tmp" ;;
    initramfs) dst=$R/boot/initramfs-$b.img; mkinitcpio -k "$v" -g "$tmp" >/dev/null 2>&1 && [ -s "$tmp" ] && chmod 600 "$tmp" ;;
    fallback) dst=$R/boot/initramfs-$b-fallback.img; mkinitcpio -k "$v" -g "$tmp" -S autodetect >/dev/null 2>&1 && [ -s "$tmp" ] && chmod 600 "$tmp" ;;
    *) false ;;
  esac && mv -f "$tmp" "$dst" || { rm -f "$tmp"; return 1; }
}
