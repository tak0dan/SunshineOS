#!/usr/bin/env bash
# Swap one element of Sunshine OS for another without touching a tracked file.
# Reads components.toml (the elements, tracked) and components.local.toml (your choices, git-ignored) at the checkout root.
#   tools/apply-components.sh list                          the effective components; overridden ones are marked
#   tools/apply-components.sh apply [--refresh]             lay the overrides down (idempotent); --refresh fetches git sources again
#   tools/apply-components.sh status                        what is applied, and whether laid files were changed since
#   tools/apply-components.sh reset ID|all                  forget an override (or all) and put everything back
#   tools/apply-components.sh set ID SOURCE [--exclusive]   write the choice into components.local.toml (then run apply)
#   tools/apply-components.sh unset ID|all                  remove the choice from components.local.toml only
#   tools/apply-components.sh path ID                       print the effective source path of a component (override or default)
# SOURCE is a directory (a file for kind "file"; relative paths are relative to the checkout) or  git+URL#REF  (shallow clone into
# cache/components/, REF is a tag, branch or commit).
# Run it after tools/sync-overlay.sh, and again after tools/stage-base.sh (that one writes the *-src.tar.zst of sunshine-base and
# sunshine-update, which a package override receives from the default folder).
# Kinds: tree = rsync over the target directory inside profile/ (run it after tools/sync-overlay.sh and after the skel copy),
#        file = one file copied to its target, package = copied to build/pkgs-override/ID (build-aur.sh prefers it over pkgs/ID).
# `exclusive = true` (trees): the files of the default tree are removed from the target first, only the override stays.
# Everything is undone with `reset`: files that were overwritten or removed are kept in build/components/ and put back, unless you
# changed them meanwhile (those are left and reported). Validation happens before anything changes; a bad entry changes nothing.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
STATE=$ROOT/build/components
OVR=$ROOT/build/pkgs-override
CACHE=$ROOT/cache/components
die() { echo "apply-components: $*" >&2; exit 1; }

read -r -d '' PYCODE <<'PY' || true
import json, os, re, sys, tomllib
root, cmd = sys.argv[1], sys.argv[2]
ID = re.compile(r'^[a-z0-9][a-z0-9._-]{0,62}$')
REF = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$')
URL = re.compile(r'^(https|ssh|git|file)://[A-Za-z0-9._~:/@%+-]{1,300}$')
def fail(m): print("apply-components: " + m, file=sys.stderr); sys.exit(1)
def load(name, required):
    p = os.path.join(root, name)
    if not os.path.exists(p):
        if required: fail(name + " not found")
        return []
    try:
        with open(p, "rb") as f: d = tomllib.load(f)
    except Exception as e: fail(f"{name}: {e}")
    c = d.get("component", [])
    if not isinstance(c, list): fail(name + ": component must be a list of [[component]] tables")
    return c
def rel_ok(p):
    return isinstance(p, str) and p and not p.startswith("/") and ".." not in p.split("/") and not re.search(r"[\x00-\x1f]", p)
def check_source(s, who):
    if not isinstance(s, str) or not s or re.search(r"[\x00-\x1f]", s) or s.startswith("-"): fail(f"{who}: bad source")
    if s.startswith("git+"):
        url, _, ref = s[4:].partition("#")
        if not URL.match(url) or url.startswith("-"): fail(f"{who}: bad git URL (https, ssh, git or file URLs only)")
        if not ref: fail(f"{who}: a git source needs a pinned ref: git+URL#REF")
        if not REF.match(ref) or ".." in ref or ref.endswith(".lock"): fail(f"{who}: bad ref '{ref}' (letters, digits, . _ - / only)")
    elif ".." in s.replace("\\", "/").split("/"): fail(f"{who}: '..' is not allowed in a source path")
def effective():
    comps, seen = [], {}
    for c in load("components.toml", True):
        i = c.get("id")
        if not isinstance(i, str) or not ID.match(i): fail(f"components.toml: bad id {i!r}")
        if i in seen: fail(f"components.toml: duplicate id {i}")
        k = c.get("kind")
        if k not in ("tree", "file", "package"): fail(f"{i}: kind must be tree, file or package")
        if not rel_ok(c.get("default")): fail(f"{i}: bad default path")
        t = c.get("target")
        if k != "package":
            if not rel_ok(t): fail(f"{i}: a {k} needs a relative target")
            n = os.path.normpath(t)
            if not n.startswith("profile/"): fail(f"{i}: target {t} is outside profile/")
        c = dict(c); c["_src"] = None; c["_excl"] = False; seen[i] = c; comps.append(c)
    mine = set()
    for e in load("components.local.toml", False):
        i = e.get("id")
        if i not in seen: fail(f"components.local.toml: unknown id {i!r} (see: tools/apply-components.sh list)")
        if i in mine: fail(f"components.local.toml: {i} appears twice")
        mine.add(i)
        check_source(e.get("source"), i)
        x = e.get("exclusive", False)
        if not isinstance(x, bool): fail(f"{i}: exclusive must be true or false")
        if x and seen[i]["kind"] != "tree": fail(f"{i}: exclusive is for trees only")
        seen[i]["_src"], seen[i]["_excl"] = e["source"], x
    return comps
def clean(s): return re.sub(r"[\t\r\n]", " ", str(s)) or "-"
if cmd == "table":
    for c in effective():
        print("\t".join([c["id"], c["kind"], clean(c["default"]), clean(c.get("target", "-")), clean(c["_src"] or "-"), "1" if c["_excl"] else "0", clean(c.get("description", "-"))]))
elif cmd == "set":
    i, src, x = sys.argv[3], sys.argv[4], sys.argv[5] == "1"
    comps = {c["id"]: c for c in effective()}
    if i not in comps: fail(f"unknown id {i} (see: tools/apply-components.sh list)")
    check_source(src, i)
    if x and comps[i]["kind"] != "tree": fail(f"{i}: exclusive is for trees only")
    ents = [e for e in load("components.local.toml", False) if e.get("id") != i]
    ents.append({"id": i, "source": src, **({"exclusive": True} if x else {})})
    out = "# Local choices (git-ignored). Written by tools/apply-components.sh; see components.toml for the ids.\n"
    for e in ents:
        out += "\n[[component]]\nid = " + json.dumps(e["id"]) + "\nsource = " + json.dumps(e["source"]) + "\n" + ("exclusive = true\n" if e.get("exclusive") else "")
    open(os.path.join(root, "components.local.toml"), "w").write(out)
elif cmd == "unset":
    i = sys.argv[3]
    comps = {c["id"] for c in effective()}
    if i != "all" and i not in comps: fail(f"unknown id {i}")
    ents = [] if i == "all" else [e for e in load("components.local.toml", False) if e.get("id") != i]
    p = os.path.join(root, "components.local.toml")
    if not ents:
        if os.path.exists(p): os.unlink(p)
    else:
        out = "# Local choices (git-ignored). Written by tools/apply-components.sh; see components.toml for the ids.\n"
        for e in ents:
            out += "\n[[component]]\nid = " + json.dumps(e["id"]) + "\nsource = " + json.dumps(e["source"]) + "\n" + ("exclusive = true\n" if e.get("exclusive") else "")
        open(p, "w").write(out)
PY
py() { python3 -I -c "$PYCODE" "$ROOT" "$@"; }

sig() { if [ -L "$1" ]; then printf 'L:%s' "$(readlink "$1")" | sha256sum | cut -d' ' -f1; else sha256sum < "$1" | cut -d' ' -f1; fi; }
list_rels() { (cd "$1" && find . -name .git -prune -o \( -type f -o -type l \) -print0 | sort -z | sed -z 's|^\./||'); }
# empty directories left behind by removed files, up to (not including) the base
prune_up() { local d=$1 base=$2; while [ "$d" != "$base" ] && [ "$d" != "/" ] && rmdir "$d" 2>/dev/null; do d=$(dirname "$d"); done; }

# put back what a state directory recorded
undo_dir() {
  local S=$1 kind T sg r cur
  [ -f "$S/kind" ] || { rm -rf "$S"; return 0; }
  kind=$(<"$S/kind"); T=$(<"$S/target")
  if [ "$kind" = package ]; then rm -rf "$T"; rm -rf "$S"; return 0; fi
  if [ -f "$S/removed.list" ]; then
    while IFS= read -r r; do
      [ -n "$r" ] || continue
      if [ ! -e "$T/$r" ] && [ ! -L "$T/$r" ] && { [ -e "$S/backup/$r" ] || [ -L "$S/backup/$r" ]; }; then
        mkdir -p "$T/$(dirname "$r")"; cp -a "$S/backup/$r" "$T/$r"
      fi
    done < "$S/removed.list"
  fi
  if [ -f "$S/laid.list" ]; then
    while IFS=$'\t' read -r sg r; do
      [ -n "$r" ] || continue
      cur=$T/$r
      if [ -e "$cur" ] || [ -L "$cur" ]; then
        if [ "$(sig "$cur")" != "$sg" ]; then
          # already the original again (tools/sync-overlay.sh laid the default over it): nothing to restore
          if [ -e "$S/backup/$r" ] || [ -L "$S/backup/$r" ]; then [ "$(sig "$cur")" = "$(sig "$S/backup/$r")" ] && continue; fi
          echo "  kept $cur (changed since apply)" >&2; continue
        fi
        rm -f "$cur"
      fi
      if [ -e "$S/backup/$r" ] || [ -L "$S/backup/$r" ]; then mkdir -p "$T/$(dirname "$r")"; cp -a "$S/backup/$r" "$cur"
      else prune_up "$(dirname "$cur")" "$T"; fi
    done < "$S/laid.list"
  fi
  rm -rf "$S"
}
undo_all() { local d; [ -d "$STATE" ] || return 0; for d in $(ls -d "$STATE"/*/ 2>/dev/null | sort -r); do undo_dir "${d%/}"; done; }

# directory of a source: a local path or a pinned git clone
resolve_source() { # id source refresh
  local id=$1 s=$2 refresh=$3 url ref key d tmp
  if [[ $s == git+* ]]; then
    url=${s#git+}; ref=${url#*#}; url=${url%%#*}
    key=$(printf '%s#%s' "$url" "$ref" | sha256sum | cut -c1-12); d=$CACHE/$id-$key
    if [ "$refresh" = 1 ] || [ ! -d "$d/.git" ]; then
      command -v git >/dev/null || die "git is required for git sources"
      mkdir -p "$CACHE"; tmp=$(mktemp -d "$CACHE/.tmp.XXXXXX")
      { git -C "$tmp" init -q && git -C "$tmp" remote add origin "$url" && git -C "$tmp" fetch -q --depth 1 origin "$ref" && git -C "$tmp" checkout -q FETCH_HEAD; } \
        || { rm -rf "$tmp"; die "$id: cannot fetch $url at $ref"; }
      rm -rf "$d"; mv "$tmp" "$d"
    fi
    printf '%s\n' "$d"
  else
    s=${s/#\~\//$HOME/}
    [[ $s == /* ]] || s=$ROOT/$s
    realpath -m -- "$s"
  fi
}

# validated rows: id kind default target source excl desc  (one array per field)
load_rows() {
  local line; ids=(); kinds=(); defs=(); tgts=(); srcs=(); excls=(); descs=()
  while IFS=$'\t' read -r -a f; do
    ids+=("${f[0]}"); kinds+=("${f[1]}"); defs+=("${f[2]}"); tgts+=("${f[3]}"); srcs+=("${f[4]}"); excls+=("${f[5]}"); descs+=("${f[6]:-}")
  done < <(py table) || exit 1
  [ ${#ids[@]} -gt 0 ] || die "no components"
}

cmd_list() {
  load_rows; local i mark
  printf '%-22s %-8s %-46s %s\n' ID KIND DEFAULT "OVERRIDE"
  for i in "${!ids[@]}"; do
    mark=-; [ "${srcs[$i]}" = - ] || { mark="* ${srcs[$i]}"; [ "${excls[$i]}" = 1 ] && mark+=" (exclusive)"; }
    printf '%-22s %-8s %-46s %s\n' "${ids[$i]}" "${kinds[$i]}" "${defs[$i]}" "$mark"
    [ "${kinds[$i]}" = package ] || printf '%-22s %-8s -> %s\n' "" "" "${tgts[$i]}"
  done
  echo; echo "* = overridden by components.local.toml (tools/apply-components.sh apply puts it in place)"
}

cmd_apply() {
  local refresh=0 a; for a in "$@"; do case $a in --refresh) refresh=1 ;; *) die "unknown option $a" ;; esac; done
  load_rows
  local n=${#ids[@]} i dirs=() tdir=() RT
  RT=$(realpath -m "$ROOT/profile")
  # 1. validate everything and fetch the git sources; nothing has changed yet
  for i in "${!ids[@]}"; do
    dirs[$i]=; tdir[$i]=
    local k=${kinds[$i]} d=${defs[$i]} t=${tgts[$i]}
    if [ "$k" != package ]; then
      local rt; rt=$(realpath -m "$ROOT/$t")
      [[ $rt == "$RT"/* ]] || die "${ids[$i]}: target $t resolves outside profile/"
      tdir[$i]=$rt
      [ "${srcs[$i]}" = - ] && continue
      [ -e "$ROOT/$d" ] || die "${ids[$i]}: default $d does not exist"
    fi
    [ "${srcs[$i]}" = - ] && continue
    local s; s=$(resolve_source "${ids[$i]}" "${srcs[$i]}" "$refresh")
    case $k in
      tree) [ -d "$s" ] || die "${ids[$i]}: $s is not a directory" ;;
      file) [ -f "$s" ] || die "${ids[$i]}: $s is not a file" ;;
      package) [ -f "$s/PKGBUILD" ] || die "${ids[$i]}: $s has no PKGBUILD" ;;
    esac
    if [ "$k" != package ]; then
      local r; while IFS= read -r -d '' r; do
        [[ $r == *$'\n'* || $r == *$'\t'* ]] && die "${ids[$i]}: file name with a tab or newline in $s"
      done < <(list_rels "$s")
    fi
    dirs[$i]=$s
  done
  # 2. put everything back, then lay down the overrides in the order of components.toml
  undo_all
  local seq=0 applied=0
  for i in "${!ids[@]}"; do
    [ "${srcs[$i]}" = - ] && continue
    seq=$((seq + 1)); local id=${ids[$i]} k=${kinds[$i]} src=${dirs[$i]} S
    S=$STATE/$(printf '%02d' "$seq")-$id; mkdir -p "$S"
    if [ "$k" = package ]; then
      mkdir -p "$OVR/$id"; echo package > "$S/kind"; echo "$OVR/$id" > "$S/target"
      rsync -a --delete --exclude=.git --exclude=/src --exclude=/pkg --exclude='*.pkg.tar.*' "$src/" "$OVR/$id/"
      # the *-src.tar.zst files are generated from the checkout by tools/stage-base.sh into the DEFAULT folder: the newest ones win
      for f in "$ROOT/${defs[$i]}"/*-src.tar.zst; do [ -f "$f" ] && cp -f "$f" "$OVR/$id/"; done
      echo "  $id: package source $src -> build/pkgs-override/$id"
    else
      local T=${tdir[$i]} base rels=() r def=() declare_excl=${excls[$i]}
      echo "$k" > "$S/kind"; mkdir -p "$S/backup"; : > "$S/laid.list"; : > "$S/removed.list"
      if [ "$k" = file ]; then T=$(dirname "${tdir[$i]}"); rels=("$(basename "${tdir[$i]}")"); base=$(dirname "$src")
        mkdir -p "$T"; echo "$T" > "$S/target"
        # the source may have any name: copy it under the target's name
        local stage; stage=$(mktemp -d); cp -a "$src" "$stage/${rels[0]}"; base=$stage
      else
        echo "$T" > "$S/target"; mkdir -p "$T"; base=$src
        mapfile -d '' -t rels < <(list_rels "$src")
        [ "$declare_excl" = 1 ] && mapfile -d '' -t def < <(list_rels "$ROOT/${defs[$i]}")
      fi
      for r in "${rels[@]}"; do
        if [ -d "$T/$r" ] && [ ! -L "$T/$r" ]; then undo_dir "$S"; die "$id: $T/$r is a directory, the override has a file there"; fi
        if [ -e "$T/$r" ] || [ -L "$T/$r" ]; then mkdir -p "$S/backup/$(dirname "$r")"; cp -a "$T/$r" "$S/backup/$r"; fi
      done
      if [ "$declare_excl" = 1 ]; then
        declare -A inov=(); for r in "${rels[@]}"; do inov[$r]=1; done
        for r in ${def[@]+"${def[@]}"}; do
          [ -z "${inov[$r]:-}" ] || continue
          if [ -e "$T/$r" ] || [ -L "$T/$r" ]; then
            [ -e "$S/backup/$r" ] || { mkdir -p "$S/backup/$(dirname "$r")"; cp -a "$T/$r" "$S/backup/$r"; }
            rm -f "$T/$r"; printf '%s\n' "$r" >> "$S/removed.list"; prune_up "$(dirname "$T/$r")" "$T"
          fi
        done
        unset inov
      fi
      if [ ${#rels[@]} -gt 0 ]; then
        printf '%s\0' "${rels[@]}" | rsync -a --from0 --files-from=- "$base/" "$T/"
        for r in "${rels[@]}"; do printf '%s\t%s\n' "$(sig "$T/$r")" "$r" >> "$S/laid.list"; done
      fi
      [ "$k" = file ] && rm -rf "$base"
      echo "  $id: $k $src -> ${tgts[$i]} (${#rels[@]} files$([ "$declare_excl" = 1 ] && echo ", exclusive: $(wc -l < "$S/removed.list") default files removed"))"
    fi
    applied=$((applied + 1))
  done
  [ $applied -gt 0 ] && echo "apply-components: $applied override(s) applied" || echo "apply-components: no overrides (components.local.toml is empty or missing); defaults restored"
}

cmd_status() {
  load_rows; local i S bad r sg any=0
  for i in "${!ids[@]}"; do
    [ "${srcs[$i]}" = - ] && continue; any=1
    S=$(ls -d "$STATE"/*-"${ids[$i]}" 2>/dev/null | head -1 || true)
    if [ -z "$S" ]; then echo "${ids[$i]}: set in components.local.toml, NOT applied (run apply)"; continue; fi
    bad=0
    if [ "${kinds[$i]}" = package ]; then [ -f "$OVR/${ids[$i]}/PKGBUILD" ] || bad=1
    else while IFS=$'\t' read -r sg r; do [ -n "$r" ] || continue
        { [ -e "$(<"$S/target")/$r" ] || [ -L "$(<"$S/target")/$r" ]; } && [ "$(sig "$(<"$S/target")/$r")" = "$sg" ] || bad=$((bad + 1)); done < "$S/laid.list"; fi
    echo "${ids[$i]}: applied from ${srcs[$i]}$([ "$bad" = 0 ] && echo ' (in place)' || echo " ($bad laid file(s) missing or changed since; run apply)")"
  done
  local active=" "; for i in "${!ids[@]}"; do [ "${srcs[$i]}" = - ] || active+="${ids[$i]} "; done
  for S in $(ls -d "$STATE"/*/ 2>/dev/null); do
    S=${S%/}; r=${S##*/}; r=${r#*-}
    [[ $active == *" $r "* ]] || { echo "$r: applied but not overridden any more (run apply or reset)"; any=1; }
  done
  [ $any = 1 ] || echo "no overrides: every component is the default"
}

cmd_reset() {
  [ $# -eq 1 ] || die "usage: reset ID|all"
  py unset "$1" || exit 1
  cmd_apply
}

cmd_path() {
  [ $# -eq 1 ] || die "usage: path ID"
  load_rows; local i
  for i in "${!ids[@]}"; do
    [ "${ids[$i]}" = "$1" ] || continue
    if [ "${srcs[$i]}" = - ]; then realpath -m "$ROOT/${defs[$i]}"; else resolve_source "$1" "${srcs[$i]}" 0; fi
    return 0
  done
  die "unknown id $1"
}

cmd_set() {
  [ $# -ge 2 ] || die "usage: set ID SOURCE [--exclusive]"
  local id=$1 src=$2 x=0; shift 2
  for a in "$@"; do case $a in --exclusive) x=1 ;; *) die "unknown option $a" ;; esac; done
  py set "$id" "$src" "$x" && echo "components.local.toml: $id -> $src$([ $x = 1 ] && echo ' (exclusive)'). Run: tools/apply-components.sh apply"
}

case "${1:-}" in
  list) shift; cmd_list "$@" ;;
  apply) shift; cmd_apply "$@" ;;
  status) shift; cmd_status "$@" ;;
  reset) shift; cmd_reset "$@" ;;
  set) shift; cmd_set "$@" ;;
  unset) shift; [ $# -eq 1 ] || die "usage: unset ID|all"; py unset "$1" ;;
  path) shift; cmd_path "$@" ;;
  -h|--help|"") sed -n '2,/^set -euo/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; [ -n "${1:-}" ] || exit 2 ;;
  *) die "unknown command '$1' (try --help)" ;;
esac
