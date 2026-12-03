#!/usr/bin/env bash
# Full SunshineOS build, start to finish, with automatic fixes for the problems hit so far.
#   1. preflight (docker access, repo clone, permissions)
#   2. builder image
#   3. AUR packages -> src/repo   (skips ones already built, retries, auto-resolves dead deps)
#   4. ISO via src/build.sh       (retries, fixes ownership)
# Usage: ./build-all.sh [--clean]     --clean forces rebuilding the image and AUR packages
set -uo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
SRC=$ROOT/src
export SUNSHINE_CACHE=${SUNSHINE_CACHE:-$ROOT/cache}
LOGDIR=$ROOT/logs
# a root-owned logs/ (left by an earlier sudo run) is reclaimed through docker
mkdir -p "$LOGDIR" 2>/dev/null; [ -w "$LOGDIR" ] || RECLAIM_LOGS=1
AUR_PKGS=(illogical-impulse-bibata-modern-classic-bin illogical-impulse-microtex-git illogical-impulse-quickshell-git)
MAX_TRIES=3
ISO_TRIES=5   # extra rounds: each round can uncover another batch of AUR-only packages

# Dependencies that no longer exist upstream -> replacement (space separated, empty = drop it).
declare -A DEAD_DEP=(
  [qt6-avif-image-plugin]="kimageformats libavif"
)

log()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m!! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31mXX %s\033[0m\n' "$*"; exit 1; }

[ "${1:-}" = --clean ] && CLEAN=1 || CLEAN=0

# Containers write as root/uid 1000; hand everything back to the current user.
fix_owner() {
  docker run --rm -v "$SRC:/w" -v "$SUNSHINE_CACHE:/c" -v "$ROOT:/r" sunshineos-builder \
    bash -c "for d in /w/repo /w/aur /w/out /w/build /c /r/logs; do [ -e \$d ] && chown -R $(id -u):$(id -g) \$d; done; chmod -R a+rwX /c/pacman 2>/dev/null; true" >/dev/null 2>&1
}

# ---------- 1. preflight ----------
if [ "${RECLAIM_LOGS:-0}" = 1 ] && docker info >/dev/null 2>&1; then
  docker run --rm -v "$ROOT:/r" alpine chown -R "$(id -u):$(id -g)" /r/logs 2>/dev/null \
    || docker run --rm -v "$ROOT:/r" sunshineos-builder chown -R "$(id -u):$(id -g)" /r/logs
fi
log "Preflight"
command -v docker >/dev/null || die "docker not installed"
if ! docker info >/dev/null 2>&1; then
  die "Cannot talk to docker. Add yourself to the docker group (sudo usermod -aG docker $USER) and log out/in, or start the daemon."
fi
if [ ! -d "$SRC/.git" ]; then
  git clone https://github.com/tak0dan/SunshineOS.git "$SRC" || die "clone failed"
fi
mkdir -p "$SUNSHINE_CACHE/pacman" "$SUNSHINE_CACHE/aur-src" "$SRC"/{repo,aur,out,build}
chmod -R a+rwX "$SUNSHINE_CACHE/pacman" 2>/dev/null
df -BG --output=avail "$ROOT" | tail -1 | awk '{ if ($1+0 < 15) print "!! only " $1 " free, the build wants ~15G+" }'

# ---------- 2. builder image ----------
log "Builder image"
if [ $CLEAN = 1 ] || ! docker image inspect sunshineos-builder >/dev/null 2>&1; then
  for t in $(seq $MAX_TRIES); do
    docker build -t sunshineos-builder "$SRC" >"$LOGDIR/image.log" 2>&1 && break
    warn "image build failed (try $t/$MAX_TRIES), retrying"; sleep 10
    [ $t = $MAX_TRIES ] && { tail -20 "$LOGDIR/image.log"; die "image build failed"; }
  done
else
  echo "image present, skipping (use --clean to rebuild)"
fi

# ---------- 3. AUR packages ----------
# Apply a dead-dependency replacement to every local PKGBUILD. Returns 0 if something was changed.
resolve_dead_deps() {
  local logf=$1 changed=1 dep repl f
  for dep in $(grep -oP 'target not found: \K\S+' "$logf" | sort -u); do
    if [[ -v DEAD_DEP[$dep] ]]; then
      repl=${DEAD_DEP[$dep]}
      for f in "$SRC"/pkgs/*/PKGBUILD; do
        if grep -qE "^\s*['\"]?$dep['\"]?\s*$" "$f"; then
          sed -i -E "s/^(\s*)['\"]?$dep['\"]?\s*$/\1${repl// /\\n\\1}/" "$f"
          warn "replaced dead dependency $dep -> '${repl:-<dropped>}' in ${f#$SRC/}"
          changed=0
        fi
      done
    else
      warn "missing dependency '$dep' has no known replacement; add it to DEAD_DEP in this script"
    fi
  done
  return $changed
}

built() { ls "$SRC/repo" 2>/dev/null | grep -qE "^$1-[^-]+-[0-9]+-(any|x86_64)\.pkg\.tar\.zst$"; }

log "AUR packages"
[ $CLEAN = 1 ] && rm -f "$SRC"/repo/*.pkg.tar.zst
fix_owner
for p in "${AUR_PKGS[@]}"; do
  if built "$p"; then echo "$p already built, skipping"; continue; fi
  for t in $(seq $MAX_TRIES); do
    log "$p (try $t/$ISO_TRIES)"
    ( cd "$SRC" && ./build-aur.sh "$p" ) >"$LOGDIR/aur-$p.log" 2>&1
    fix_owner
    built "$p" && break
    # --- resolvers ---
    grep -q "Permission denied" "$LOGDIR/aur-$p.log" && warn "permission problem in cache; ownership/modes fixed"
    resolve_dead_deps "$LOGDIR/aur-$p.log" && warn "retrying with patched PKGBUILD"
    if grep -qiE "Could not resolve host|timed out|failed retrieving|Connection reset|error: 50[23]" "$LOGDIR/aur-$p.log"; then warn "network trouble, waiting 20 s"; sleep 20; fi
    [ $t = $MAX_TRIES ] && { tail -25 "$LOGDIR/aur-$p.log"; die "$p failed after $MAX_TRIES tries (log: $LOGDIR/aur-$p.log)"; }
  done
done
for p in "${AUR_PKGS[@]}"; do built "$p" || die "$p missing from repo/"; done
# Resolver: stale lock / missing or outdated database -> regenerate from the packages present.
regen_db() {
  docker run --rm -v "$SRC/repo:/repo" sunshineos-builder bash -c \
    'cd /repo && rm -f sunshine.db* sunshine.files* && repo-add -q sunshine.db.tar.gz $(ls *.pkg.tar.zst | grep -v -- "-debug-")' >"$LOGDIR/repo-db.log" 2>&1
  fix_owner
  [ -f "$SRC/repo/sunshine.db.tar.gz" ] || { cat "$LOGDIR/repo-db.log"; die "repo database could not be created"; }
}
log "Repo database"; regen_db

# Resolver: a package the ISO profile needs that is not in the official repos -> build it from the AUR.
build_missing_from_aur() {
  local missing=$1 p got=1
  for p in $missing; do
    built "$p" && continue
    log "building $p from the AUR (needed by the ISO profile)"
    ( cd "$SRC" && ./build-aur.sh "$p" ) >"$LOGDIR/aur-$p.log" 2>&1
    fix_owner
    if built "$p"; then got=0
    else
      resolve_dead_deps "$LOGDIR/aur-$p.log" && ( cd "$SRC" && ./build-aur.sh "$p" ) >>"$LOGDIR/aur-$p.log" 2>&1 && fix_owner
      built "$p" && got=0 || warn "$p could not be built (see $LOGDIR/aur-$p.log); it may not exist in the AUR any more"
    fi
  done
  regen_db
  return $got
}

# ---------- 4. ISO ----------
log "ISO build (long; log: $LOGDIR/iso.log)"
rm -f "$SRC"/out/*.iso
for t in $(seq $ISO_TRIES); do
  ( cd "$SRC" && ./build.sh ) 2>&1 | tee "$LOGDIR/iso.log" | grep -E '^\[|Done|ERROR|error|FAILED|prefetch' | tail -n 3
  fix_owner
  ls "$SRC"/out/*.iso >/dev/null 2>&1 && break
  warn "ISO build did not produce an image (try $t/$ISO_TRIES)"
  missing=$(grep -ohE "target not found: [^ )]+" "$LOGDIR/iso.log" | awk '{print $NF}' | sort -u | tr '\n' ' ')
  if [ -n "$missing" ]; then
    warn "packages not in the official repos: $missing"
    build_missing_from_aur "$missing" || die "none of the missing packages could be built; remove or replace them in profile/packages.x86_64"
    continue
  fi
  grep -q "No space left" "$LOGDIR/iso.log" && die "out of disk space"
  [ $t = $ISO_TRIES ] && { tail -30 "$LOGDIR/iso.log"; die "ISO build failed (see $LOGDIR/iso.log)"; }
  warn "retrying (package downloads are cached, so it resumes)"; sleep 15
done

ls "$SRC"/out/*.iso >/dev/null 2>&1 || die "no ISO produced after $ISO_TRIES rounds (see $LOGDIR/iso.log)"
log "Done"
ls -lh "$SRC"/out/*.iso
( cd "$SRC/out" && sha256sum ./*.iso | tee SHA256SUMS )
