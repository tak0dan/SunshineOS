#!/usr/bin/env bash
# Runs INSIDE the builder container (build.sh calls it when PROFILES is set; /profile and /work are ready, /out is the output).
# Builds the airootfs (pacstrap, customize, kernel, ...) ONCE, then only squashfs + ISO assembly once per compression profile.
#   PROFILES=standard,compact,performance,alpha   which images (any subset, any order)
#   PARALLEL=2                                    compressions at once (RAM: each mksquashfs -mem 1G; keep <= 2 on a 15 GB host)
#   SQ_PROCS=6                                    mksquashfs threads per compression
#   KEEP_WORK=1                                   keep /work afterwards (default: emptied, it is 15-20 GB)
#   REUSE_WORK=1                                  /work already holds the pacstrap tree of an earlier KEEP_WORK=1 run: no full pass, every
#                                                 listed profile is derived from it (one profile per run keeps the disk use low); earlier ISOs in OUT stay
# Output: /out/profiles/sunshineos-<version>-<profile>-x86_64.iso (one volume label each) and /out/profiles/profiles.tsv (level, seconds, bytes).
# The first listed profile with the lowest level does the full pass in /work; the others get a derived work dir: a copy of /work without the
# airootfs tree (bind mount of the original) with the ISO/boot-loader stages reset, so mkarchiso skips everything that is shared.
set -uo pipefail
declare -A LVL=([standard]=15 [compact]=22 [performance]=11 [alpha]=1)
declare -A LBL=([standard]="" [compact]=_C [performance]=_P [alpha]=_A)
W=${WORK:-/work}; PROF=${PROFILE_SRC:-/profile}; OUTROOT=${OUTROOT:-/out}   # overridable for host-side tests
BIND=${BIND_CMD:-mount --bind}; UNBIND=${UNBIND_CMD:-umount}
PROFILES=${PROFILES:-standard,compact,performance,alpha}; PARALLEL=${PARALLEL:-2}; SQ_PROCS=${SQ_PROCS:-6}
IFS=, read -ra WANT <<<"$PROFILES"
for p in "${WANT[@]}"; do [[ -v LVL[$p] ]] || { echo "unknown profile '$p' (standard, compact, performance, alpha)"; exit 2; }; done
OUT=$OUTROOT/profiles; mkdir -p "$OUT"; [ -n "${REUSE_WORK:-}" ] || rm -f "$OUT"/*.iso "$OUT"/profiles.tsv
stamp=${ISO_STAMP:-$(date +%Y%m)}; ver=${ISO_VERSION:-$(date +%Y.%m.%d)}   # a later run of the same release can pin both
log() { printf '\n\033[1;36m[profiles] %s\033[0m\n' "$*"; }

# a profile directory that is /profile with its own profiledef.sh (symlinks: the payload is not copied)
profile_dir() { # name -> dir
  local p=$1 d=$PROF-$1 f
  rm -rf "$d"; mkdir "$d"
  for f in $PROF/* $PROF/.[!.]*; do [ -e "$f" ] && [ "${f##*/}" != profiledef.sh ] && ln -s "$f" "$d/"; done
  sed "s|^airootfs_image_tool_options=.*|airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '${LVL[$p]}' '-b' '1M' '-processors' '$SQ_PROCS' '-mem' '1G')|" $PROF/profiledef.sh >"$d/profiledef.sh"
  echo "$d"
}
profile_value() { # key default -> value from profiledef.sh
  local key=$1 def=$2
  # profiledef.sh assigns into mkarchiso's associative file_permissions array; declare it before sourcing outside mkarchiso.
  bash -c 'declare -A file_permissions; source "$1" >/dev/null 2>&1; printf "%s" "${!2:-$3}"' _ "$PROF/profiledef.sh" "$key" "$def" 2>/dev/null
}
iso_name=$(profile_value iso_name sunshineos)
install_dir=$(profile_value install_dir arch)
iso_version=$(profile_value iso_version "$ver")
finish() { # name workdir outdir secs
  local p=$1 w=$2 o=$3 s=$4 iso dst
  iso=$(ls "$o"/*.iso 2>/dev/null | head -1); [ -n "$iso" ] || { echo "no ISO for $p"; return 1; }
  dst=$OUT/sunshineos-$ver-$p-x86_64.iso; mv "$iso" "$dst"
  unsquashfs -s "$w/iso/arch/x86_64/airootfs.sfs" 2>/dev/null | grep -iE 'compression|compressor' | sed "s/^/  [$p] /"
  printf '%s\t%s\t%s\t%s\t%s\n' "$p" "${LVL[$p]}" "$s" "$(stat -c %s "$dst")" "SUNSHINE_$stamp${LBL[$p]}" >>"$OUT/profiles.tsv"
  log "$p (zstd ${LVL[$p]}): $(numfmt --to=iec "$(stat -c %s "$dst")") in ${s}s -> ${dst##*/}"
}
mk() { # name workdir outdir
  mkdir -p "$3"; nice -n 10 mkarchiso -v -w "$2" -o "$3" -L "SUNSHINE_$stamp${LBL[$1]}" "$(profile_dir "$1")"
}
update_shared_version() { # keep the one shared airootfs tree current (mkarchiso _make_version writes these in place)
  local root=$W/x86_64/airootfs osr
  printf '%s\n' "$iso_version" >"$root/version"
  for osr in "$root/etc/os-release" "$root/usr/lib/os-release"; do
    if [ -f "$osr" ] && [ ! -L "$osr" ]; then
      sed -i -- '/^IMAGE_ID=/d;/^IMAGE_VERSION=/d' "$osr"
      printf 'IMAGE_ID=%s\nIMAGE_VERSION=%s\n' "$iso_name" "$iso_version" >>"$osr"
      break
    fi
  done
  mkdir -p "$root/usr/lib"
  touch -m -d "@${SOURCE_DATE_EPOCH:-$(date +%s)}" -- "$root/usr/lib/clock-epoch"
}

# base = cheapest profile requested: the full pass
base=${WANT[0]}; for p in "${WANT[@]}"; do [ "${LVL[$p]}" -lt "${LVL[$base]}" ] && base=$p; done
[ -n "${REUSE_WORK:-}" ] || log "full pass with $base (zstd ${LVL[$base]}): pacstrap + customize + image"
if [ -z "${REUSE_WORK:-}" ]; then
  t0=$SECONDS; mk "$base" "$W" $W-out-$base || { echo "full pass failed"; exit 1; }
  finish "$base" "$W" $W-out-$base $((SECONDS - t0)) || exit 1
  rm -rf "$W-out-$base" "$W/iso"   # the finished image is in OUT; derived passes build their own iso tree
else
  [ -d "$W/x86_64/airootfs" ] || { echo "REUSE_WORK: $W has no pacstrap tree (run once with KEEP_WORK=1 first)"; exit 1; }
  update_shared_version
  base=
fi

derive() { # name: own work dir, same airootfs
  local p=$1 w=$W-d-$1 t0=$SECONDS
  rm -rf "$w"; mkdir -p "$w/x86_64/airootfs"
  tar -C "$W" --exclude=./x86_64/airootfs --exclude=./iso -cf - . | tar -C "$w" -xf -
  rm -f "$w"/{base._make_pkglist,base._make_boot_on_iso9660,base._mkairootfs_squashfs,base._prepare_airootfs_image} \
        "$w"/base._make_bootmode_* "$w"/base._make_common_* "$w"/iso.* "$w"/build.* "$w"/efiboot.img
  rm -rf "$w/efiboot"
  $BIND "$W/x86_64/airootfs" "$w/x86_64/airootfs" || return 1
  # mkarchiso's _make_version writes /version, os-release and clock-epoch into the shared airootfs; keep its marker and
  # write this profile's ISO-side version file here instead, so parallel derived passes never race on the shared tree.
  mkdir -p "$w/iso/$install_dir"
  printf '%s\n' "$iso_version" >"$w/iso/$install_dir/version"
  mk "$p" "$w" "$W-out-$p"; local rc=$?
  [ $rc = 0 ] && finish "$p" "$w" "$W-out-$p" $((SECONDS - t0)) ; rc=$?
  $UNBIND "$w/x86_64/airootfs"; rm -rf "$w" "$W-out-$p"; return $rc
}
# slowest first so the long compression overlaps the others
order=(); for p in compact standard performance alpha; do for q in "${WANT[@]}"; do [ "$p" = "$q" ] && [ "$p" != "$base" ] && order+=("$p"); done; done
fail=0; running=0
for p in "${order[@]}"; do
  while [ "$running" -ge "$PARALLEL" ]; do wait -n || fail=1; running=$((running - 1)); done
  log "derived pass: $p (zstd ${LVL[$p]}), $((running + 1)) compression(s) running"
  derive "$p" & running=$((running + 1))
done
while [ "$running" -gt 0 ]; do wait -n || fail=1; running=$((running - 1)); done
[ -n "${KEEP_WORK:-}" ] || { rm -rf "$W"/* "$W"/.[!.]*; }
column -t "$OUT/profiles.tsv" 2>/dev/null || cat "$OUT/profiles.tsv"
exit $fail
