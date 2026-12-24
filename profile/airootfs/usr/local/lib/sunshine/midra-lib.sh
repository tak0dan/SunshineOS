#!/usr/bin/env bash
# Midra (Gentoo) installer helpers, sourced by sunshine-midra-preflight / sunshine-midra-install. Every function is testable on a fake root.
# Trust anchor: the pinned fingerprints shipped on the ISO. Nothing downloaded is used before gpg verified it against them.
MIDRA_SHARE=${MIDRA_SHARE:-/usr/share/sunshine/midra}
MIDRA_MIRRORS=${MIDRA_MIRRORS:-"https://distfiles.gentoo.org https://gentoo.osuosl.org https://mirror.leaseweb.com/gentoo"}
MIDRA_VARIANT=${MIDRA_VARIANT:-systemd}   # systemd: same init as every other Sun (units of NetworkManager, SDDM, the Sunshine timers); plain stage3, the desktop profile is chosen later
MIDRA_MIN_FREE_MIB=${MIDRA_MIN_FREE_MIB:-24576}   # size of the root filesystem: stage3 + tree + binary packages + Plasma + room for updates
MIDRA_KEY_URL=${MIDRA_KEY_URL-"https://qa-reports.gentoo.org/output/service-keys.gpg"}

midra_die() { echo "Midra: $*" >&2; return 1; }

# midra_gpg_home DIR : keyring with ONLY the pinned release keys (any other key in the shipped file is dropped)
# Gentoo extends the expiry of its release keys over the years; a refreshed copy is fetched best-effort, the pins stay the trust anchor.
midra_gpg_home() {
  local home=$1 fpr
  install -d -m700 "$home"
  GNUPGHOME=$home gpg -q --batch --import "$MIDRA_SHARE/gentoo-release.gpg" 2>/dev/null || midra_die "cannot import the pinned Gentoo release keys" || return 1
  [ -z "$MIDRA_KEY_URL" ] || curl -fsSL --max-time 20 "$MIDRA_KEY_URL" 2>/dev/null | GNUPGHOME=$home gpg -q --batch --import 2>/dev/null || true
  for fpr in $(GNUPGHOME=$home gpg --batch --with-colons --list-keys 2>/dev/null | awk -F: '$1=="pub"{p=1;next} p&&$1=="fpr"{print $10;p=0}'); do
    grep -qix "$fpr" "$MIDRA_SHARE/gentoo-release-fingerprints" || GNUPGHOME=$home gpg -q --batch --yes --delete-keys "$fpr" 2>/dev/null
  done
}

# midra_pinned_status STATUS_TEXT : a good signature whose signing key or primary key is pinned
midra_pinned_status() {
  local fprs
  grep -q '^\[GNUPG:\] GOODSIG' <<<"$1" || return 1
  fprs=$(awk '$2=="VALIDSIG"{print $3; print $NF; exit}' <<<"$1")
  [ -n "$fprs" ] && grep -qixF "$fprs" "$MIDRA_SHARE/gentoo-release-fingerprints"
}

# midra_verify GNUPGHOME FILE SIGFILE : detached signature by a pinned key
midra_verify() { midra_pinned_status "$(GNUPGHOME=$1 gpg --batch --status-fd 1 --verify "$3" "$2" 2>/dev/null)"; }

# midra_signed_text GNUPGHOME FILE OUT : writes ONLY the signed part of a clearsigned FILE to OUT.
# Never parse FILE itself: gpg accepts unsigned lines around the signed block, and a hostile mirror can add them.
midra_signed_text() {
  local st
  rm -f "$3"
  st=$(GNUPGHOME=$1 gpg --batch --status-fd 1 --output "$3" --decrypt "$2" 2>/dev/null) && midra_pinned_status "$st" || { rm -f "$3"; return 1; }
}

# midra_fetch URL OUT : resumable, retried; a partial file the server cannot resume is downloaded again
midra_fetch() {
  local args=(-fL --silent --show-error --retry 3 --retry-delay 2 --connect-timeout 15 --max-time "${MIDRA_FETCH_MAX:-3600}")
  curl "${args[@]}" -C - -o "$2" "$1" || { rm -f "$2"; curl "${args[@]}" -o "$2" "$1"; }
}

# midra_pick_stage3 WORKDIR : prints "MIRROR PATH" of the newest verified stage3; tries the mirrors in order.
# Builds older than the floor shipped on the ISO are refused, so a mirror cannot replay an old signed index.
midra_pick_stage3() {
  local work=$1 m rel floor
  floor=$(head -n1 "$MIDRA_SHARE/stage3-floor" 2>/dev/null || true)
  install -d "$work"
  midra_gpg_home "$work/gnupg" || return 1
  for m in $MIDRA_MIRRORS; do
    rm -f "$work/latest.txt"
    midra_fetch "$m/releases/amd64/autobuilds/latest-stage3-amd64-$MIDRA_VARIANT.txt" "$work/latest.txt" 2>/dev/null || { echo "Midra: mirror $m is not answering" >&2; continue; }
    midra_signed_text "$work/gnupg" "$work/latest.txt" "$work/latest.signed" || { echo "Midra: the stage3 index from $m has no valid Gentoo signature; refusing it" >&2; continue; }
    rel=$(awk '/^[0-9TZ]+\/stage3-amd64-'"$MIDRA_VARIANT"'-[0-9TZ]+\.tar\.xz /{print $1; exit}' "$work/latest.signed")
    [ -n "$rel" ] || { echo "Midra: no $MIDRA_VARIANT stage3 in the index of $m" >&2; continue; }
    [[ ! ${rel%%T*} < ${floor:-0} ]] || { echo "Midra: $m offers a stage3 older than this installer ($rel); refusing it" >&2; continue; }
    echo "$m $rel"; return 0
  done
  midra_die "no Gentoo mirror gave a verified stage3 index"
}

# midra_digest_ok GNUPGHOME DIGESTS FILE : the signed DIGESTS names this very file name with this SHA512 (the .asc alone does not bind the name)
midra_digest_ok() {
  local want
  midra_signed_text "$1" "$2" "$2.signed" || return 1
  want=$(awk -v n="${3##*/}" '/^# /{sec=$2} sec=="SHA512" && length($1)==128 && $2==n {print $1; exit}' "$2.signed")   # the file also lists BLAKE2B hashes of the same length: only the SHA512 section counts
  [ -n "$want" ] && [ "$(sha512sum < "$3" | cut -d' ' -f1)" = "$want" ]
}

# midra_get_stage3 WORKDIR : downloads and verifies; prints the tarball path. Bad signature or digest = file deleted, error.
midra_get_stage3() {
  local work=$1 pick m rel out url
  pick=$(midra_pick_stage3 "$work") || return 1
  m=${pick% *}; rel=${pick#* }; out=$work/$(basename "$rel")
  for m in $m $(printf '%s\n' $MIDRA_MIRRORS | grep -vx "$m"); do
    url=$m/releases/amd64/autobuilds/$rel
    rm -f "$out.asc" "$out.DIGESTS"
    midra_fetch "$url" "$out" && midra_fetch "$url.asc" "$out.asc" && midra_fetch "$url.DIGESTS" "$out.DIGESTS" || { echo "Midra: download from $m failed, trying the next mirror" >&2; continue; }
    if midra_verify "$work/gnupg" "$out" "$out.asc" && midra_digest_ok "$work/gnupg" "$out.DIGESTS" "$out"; then echo "$out"; return 0; fi
    echo "Midra: signature or digest of $(basename "$out") is BAD (from $m); deleting it" >&2; rm -f "$out" "$out.asc" "$out.DIGESTS"
  done
  midra_die "no mirror delivered a stage3 with a valid signature"
}

# midra_free_mib DIR / midra_size_mib DIR
midra_free_mib() { df -Pm "$1" | awk 'NR==2{print $4}'; }
midra_size_mib() { df -Pm "$1" | awk 'NR==2{print $2}'; }

# Remove a temporary target tree without crossing any mounted child. Btrfs
# subvolumes can share st_dev, so find -xdev is not a mount boundary here.
# Return 2 when a mount or preserved path remains below this directory.
midra_clear_target() {
  local dir=$1 keep=$2 root=${3:-$1} path rc preserve=0
  [ "$dir" != / ] && [ -d "$dir" ] && command -v mountpoint >/dev/null || return 1
  for path in "$dir"/.[!.]* "$dir"/..?* "$dir"/*; do
    [ -e "$path" ] || [ -L "$path" ] || continue
    case "$path" in
      "$keep"|"$keep/"*|"$root/swap"|"$root/swap/"*|"$root/swapfile") preserve=1; continue ;;
    esac
    if mountpoint -q "$path"; then
      preserve=1
    elif [ -d "$path" ] && [ ! -L "$path" ]; then
      if midra_clear_target "$path" "$keep" "$root"; then
        rmdir -- "$path" || return 1
      else
        rc=$?
        [ "$rc" -eq 2 ] || return "$rc"
        preserve=1
      fi
    else
      rm -f -- "$path" || return 1
    fi
  done
  [ "$preserve" -eq 1 ] && return 2
  return 0
}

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
  echo "Midra downloads a Gentoo stage3 (about 300 MB) and then installs KDE Plasma from Gentoo's binary host: measured on a 4-core PC, about 3 GB of downloads and 30 to 60 minutes (about 9 GB on disk), plus a handful of small packages and GRUB built from source. Anything the binary host does not carry is refused when it would take hours; a full source build of Plasma would take 1 to 3 days on a laptop."
}
