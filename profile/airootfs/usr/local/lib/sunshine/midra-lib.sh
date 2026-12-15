#!/usr/bin/env bash
# Midra (Gentoo) installer helpers, sourced by sunshine-midra-preflight / sunshine-midra-install. Every function is testable on a fake root.
# Trust anchor: the pinned fingerprints shipped on the ISO. Nothing downloaded is used before gpg verified it against them.
MIDRA_SHARE=${MIDRA_SHARE:-/usr/share/sunshine/midra}
MIDRA_MIRRORS=${MIDRA_MIRRORS:-"https://distfiles.gentoo.org https://gentoo.osuosl.org https://mirror.leaseweb.com/gentoo"}
MIDRA_VARIANT=${MIDRA_VARIANT:-systemd}   # systemd: same init as every other Sun (units of NetworkManager, SDDM, the Sunshine timers); plain stage3, the desktop profile is chosen later
MIDRA_MIN_FREE_MIB=${MIDRA_MIN_FREE_MIB:-14336}   # stage3 + binary Plasma + tree + kernel; a source build needs more and is refused here

midra_die() { echo "Midra: $*" >&2; return 1; }

# midra_gpg_home DIR : keyring with ONLY the pinned release keys (any other key in the shipped file is dropped)
midra_gpg_home() {
  local home=$1 fpr
  install -d -m700 "$home"
  GNUPGHOME=$home gpg -q --batch --import "$MIDRA_SHARE/gentoo-release.gpg" 2>/dev/null || midra_die "cannot import the pinned Gentoo release keys" || return 1
  for fpr in $(GNUPGHOME=$home gpg --batch --with-colons --list-keys 2>/dev/null | awk -F: '$1=="pub"{p=1;next} p&&$1=="fpr"{print $10;p=0}'); do
    grep -qix "$fpr" "$MIDRA_SHARE/gentoo-release-fingerprints" || GNUPGHOME=$home gpg -q --batch --yes --delete-keys "$fpr" 2>/dev/null
  done
}

# midra_verify GNUPGHOME FILE [SIGFILE] : succeeds only for a good signature by a pinned key (clearsigned FILE, or detached SIGFILE)
midra_verify() {
  local home=$1 file=$2 sig=${3:-} st fpr prim
  if [ -n "$sig" ]; then st=$(GNUPGHOME=$home gpg --batch --status-fd 1 --verify "$sig" "$file" 2>/dev/null) || return 1
  else st=$(GNUPGHOME=$home gpg --batch --status-fd 1 --verify "$file" 2>/dev/null) || return 1; fi
  grep -q '^\[GNUPG:\] GOODSIG' <<<"$st" || return 1
  read -r _ _ fpr _ _ _ _ _ _ prim <<<"$(grep '^\[GNUPG:\] VALIDSIG' <<<"$st" | head -1)"
  [ -n "$fpr" ] || return 1
  grep -qix -e "$fpr" -e "${prim:-x}" "$MIDRA_SHARE/gentoo-release-fingerprints"
}

# midra_fetch URL OUT : resumable, retried
midra_fetch() { curl -fL --silent --show-error --retry 3 --retry-delay 2 --connect-timeout 15 --max-time "${MIDRA_FETCH_MAX:-3600}" -C - -o "$2" "$1"; }

# midra_pick_stage3 WORKDIR : prints "MIRROR PATH" of the newest verified stage3; tries the mirrors in order
midra_pick_stage3() {
  local work=$1 m idx rel
  install -d "$work"
  midra_gpg_home "$work/gnupg" || return 1
  for m in $MIDRA_MIRRORS; do
    rm -f "$work/latest.txt"
    midra_fetch "$m/releases/amd64/autobuilds/latest-stage3-amd64-$MIDRA_VARIANT.txt" "$work/latest.txt" 2>/dev/null || { echo "Midra: mirror $m is not answering" >&2; continue; }
    midra_verify "$work/gnupg" "$work/latest.txt" || { echo "Midra: the stage3 index from $m has no valid Gentoo signature; refusing it" >&2; continue; }
    rel=$(awk '/^[0-9TZ]+\/stage3-amd64-'"$MIDRA_VARIANT"'-[0-9TZ]+\.tar\.xz /{print $1; exit}' "$work/latest.txt")
    [ -n "$rel" ] || { echo "Midra: no $MIDRA_VARIANT stage3 in the index of $m" >&2; continue; }
    echo "$m $rel"; return 0
  done
  midra_die "no Gentoo mirror gave a verified stage3 index"
}

# midra_get_stage3 WORKDIR : downloads and verifies; prints the tarball path. Bad signature = file deleted, error.
midra_get_stage3() {
  local work=$1 pick m rel out
  pick=$(midra_pick_stage3 "$work") || return 1
  m=${pick% *}; rel=${pick#* }; out=$work/$(basename "$rel")
  for m in $m $(printf '%s\n' $MIDRA_MIRRORS | grep -vx "$m"); do
    midra_fetch "$m/releases/amd64/autobuilds/$rel" "$out" && midra_fetch "$m/releases/amd64/autobuilds/$rel.asc" "$out.asc" || { echo "Midra: download from $m failed, trying the next mirror" >&2; continue; }
    if midra_verify "$work/gnupg" "$out" "$out.asc"; then echo "$out"; return 0; fi
    echo "Midra: signature of $(basename "$out") is BAD (from $m); deleting it" >&2; rm -f "$out" "$out.asc"
  done
  midra_die "no mirror delivered a stage3 with a valid signature"
}

# midra_free_mib DIR
midra_free_mib() { df -Pm "$1" | awk 'NR==2{print $4}'; }

# midra_cpu_flags [cpuinfo] : CPU_FLAGS_X86 value, only flags Gentoo knows
midra_cpu_flags() {
  local info=${1:-/proc/cpuinfo} f out=
  local have=" $(awk -F: '/^flags/{print $2; exit}' "$info") "
  for f in aes avx avx2 avx512_bf16 avx512_bitalg avx512_vbmi2 avx512_vnni avx512_vpopcntdq avx512bw avx512cd avx512dq avx512f avx512ifma avx512vbmi avx512vl bmi1 bmi2 f16c fma3 mmx mmxext pclmul popcnt rdrand sha sse sse2 sse3 sse4_1 sse4_2 sse4a ssse3 vpclmulqdq; do
    case $f in
      bmi1) k=bmi1 ;; fma3) k=fma ;; sse3) k=pni ;; sse4_1) k=sse4_1 ;; pclmul) k=pclmulqdq ;; mmxext) k=mmxext ;;
      avx512_bf16) k=avx512_bf16 ;; avx512_vbmi2) k=avx512_vbmi2 ;; avx512_vnni) k=avx512_vnni ;; avx512_bitalg) k=avx512_bitalg ;; avx512_vpopcntdq) k=avx512_vpopcntdq ;; *) k=$f ;;
    esac
    [[ $have == *" $k "* ]] && out+="$f "
  done
  echo "${out% }"
}

# midra_makeopts [cores] [mem_mib] : -jN where N = min(cores, RAM/2 GiB) (a C++ compile needs about 2 GiB), at least 1
midra_makeopts() {
  local c=${1:-$(nproc)} m=${2:-$(awk '/^MemTotal/{print int($2/1024)}' /proc/meminfo)} j
  j=$(( m / 2048 )); [ "$j" -gt "$c" ] && j=$c; [ "$j" -lt 1 ] && j=1
  echo "-j$j"
}

# midra_time_note : the honest numbers shown in the installer
midra_time_note() {
  echo "Midra downloads a Gentoo stage3 (about 300 MB) and then installs KDE Plasma from Gentoo's binary host: about 40 to 90 minutes on a typical connection, 8 to 10 GB of downloads. Packages the binary host does not carry are compiled here; a full source build of Plasma would take 1 to 3 days on a laptop."
}
