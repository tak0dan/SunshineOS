#!/usr/bin/env bash
# update-lib.sh: the update engine's building blocks, sourced by sunshine-update-run. Every function is small, has a documented
# return code, and reads its paths from UL_* variables so a test can point it at a scratch directory.
# Clean-room: written from pacman's documented behaviour; no code from other update tools.
# License: GPL-3.0-or-later
#
# Fallback ladders (each step is tried only when the one before failed or did not verify):
#   ul_sync      pacman -Sy -> rank mirrors -> last mirror list that worked -> rotate the list -> built-in fallback list
#   ul_keyring   refresh archlinux-keyring -> re-populate -> reinstall it from the cache -> the copy in /usr/share/pacman/keyrings
#   ul_verify_boot  mkinitcpio -> reinstall the kernel package from the cache -> sunshine-boot-rebuild -> grub-mkconfig
# Returns: 0 done, 1 failed after the whole ladder, 2 the user/policy must decide (never silently skipped).

[ -r /usr/lib/sunshine/bootstrap.sh ] && . /usr/lib/sunshine/bootstrap.sh 2>/dev/null   # self-repair of the libraries (AUTOMATION); optional
UL_STATE=${UL_STATE:-/var/lib/sunshine/care}   # update.state, journal/<run>.jsonl, mirrorlist.good (FRAMEWORK-SPEC sec 8, 9)
UL_LOGDIR=${UL_LOGDIR:-$UL_STATE/journal}
UL_CONF=${UL_CONF:-/etc/sunshine/update.conf}
UL_HOLD_FILE=${UL_HOLD_FILE:-/etc/sunshine/update-hold.conf}
UL_PACMAN_LOG=${UL_PACMAN_LOG:-/var/log/pacman.log}
UL_MIRRORLIST=${UL_MIRRORLIST:-/etc/pacman.d/mirrorlist}
UL_FALLBACK_MIRRORS=${UL_FALLBACK_MIRRORS:-/usr/share/sunshine/mirrorlist.fallback}
UL_BOOT=${UL_BOOT:-/boot}
UL_MODDIR=${UL_MODDIR:-/usr/lib/modules}
UL_CACHE=${UL_CACHE:-/var/cache/pacman/pkg}
UL_RUN_ID=${UL_RUN_ID:-$(cat /proc/sys/kernel/random/uuid 2>/dev/null || date +%s-$$)}

declare -f loc >/dev/null 2>&1 || loc() { printf '%s' "$*"; }
ul_say() { if declare -f say >/dev/null 2>&1; then say "$*"; else echo "* $*"; fi; }
ul_bad() { if declare -f bad >/dev/null 2>&1; then bad "$*"; else echo "x $*" >&2; fi; }
ul_ok()  { if declare -f ok  >/dev/null 2>&1; then ok  "$*"; else echo "+ $*"; fi; }

# ul_conf KEY DEFAULT: one value from update.conf (key=value lines; # comments)
ul_conf() {   # /etc/sunshine/care.conf [update] first, update.conf as the fallback (FRAMEWORK-SPEC sec 14)
  local v= care=${UL_CARE_CONF:-/etc/sunshine/care.conf}
  [ -r "$care" ] && v=$(awk -v k="$1" '/^[[:space:]]*\[/{s=($0 ~ /^[[:space:]]*\[update\]/); next} s && $0 !~ /^[[:space:]]*#/ {split($0,a,"="); gsub(/[[:space:]]/,"",a[1]); if (a[1]==k) {v=substr($0,index($0,"=")+1); sub(/[[:space:]]*#.*/,"",v); gsub(/^[[:space:]]+|[[:space:]]+$/,"",v); r=v}} END{print r}' "$care")
  [ -n "$v" ] || { [ -r "$UL_CONF" ] && v=$(sed -n "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*\([^#]*[^#[:space:]]\).*/\1/p" "$UL_CONF" | tail -1); }
  printf '%s' "${v:-$2}"
}

# --- the updater updates itself first (called by sunshine-update-run right after the database sync) ---
# ul_self_update_off: 0 = do not update the updater now (switched off by self_update=0 in care.conf/update.conf, the one restart already
# happened, or this is the live/rescue system).
ul_self_update_off() {
  [ -z "${SUNSHINE_UPDATE_REEXECED:-}" ] || return 0
  case $(ul_conf self_update 1) in 0|no|off|false) return 0;; esac
  [ -z "${SUNSHINE_IN_RESCUE:-}" ] && [ ! -d /run/archiso ] || return 0
  return 1
}
# ul_self_update_newer: prints "OLD NEW" and returns 0 when the repositories (never the AUR) hold a newer sunshine-update than the installed one.
ul_self_update_newer() {
  local old new
  old=$(pacman -Q sunshine-update 2>/dev/null | awk '{print $2}'); [ -n "$old" ] || return 1
  new=$(pacman -Si sunshine-update 2>/dev/null | awk -F': *' '$1 ~ /^Version/ {print $2; exit}'); [ -n "$new" ] || return 1
  [ "$(vercmp "$new" "$old" 2>/dev/null)" = 1 ] || return 1
  printf '%s %s' "$old" "$new"
}
ul_self_update_line() { ul_say "sunshine-update $1 -> $2: $(loc "updating itself first, then continuing")"; }
# ul_self_update_report: the dry-run/--check modes only say that a newer updater exists; nothing is synced or installed.
ul_self_update_report() {
  ul_self_update_off && return 0
  local n; n=$(ul_self_update_newer) || return 0
  printf 'sunshine-update %s -> %s: %s\n' "${n% *}" "${n#* }" "$(loc "a newer sunshine-update is available")" >&2
}

# --- journal: the event stream of FRAMEWORK-SPEC sec 7.2/8, one JSON line per event, one file per run ---
# ul_journal STAGE STATE [DETAIL] [SECONDS]. STAGE is one of: preflight trust mirrors news snapshot download install migrations foreign verify
# restart-check health (any other name is written as is). STATE: running succeeded failed skipped verified unverified manual rolled-back.
# A duration over 24 h is written as null (the "34228s" bug class).
ul_journal() {
  local f="$UL_LOGDIR/$UL_RUN_ID.jsonl"
  mkdir -p "$UL_LOGDIR" 2>/dev/null || return 0
  python3 -c '
import json,sys,time,os
f,run,stage,state,detail,secs=sys.argv[1:7]
try: seq=sum(1 for _ in open(f))+1
except OSError: seq=1
d=int(secs) if secs.isdigit() and int(secs)<=86400 else None
r={"schema":1,"ts":time.strftime("%Y-%m-%dT%H:%M:%S%z"),"run":run,"seq":seq,"type":"update.stage","stage":stage,"state":state,"duration_s":d}
if detail: r["detail"]=detail
print(json.dumps(r,ensure_ascii=False))' "$f" "$UL_RUN_ID" "$1" "$2" "${3:-}" "${4:-}" >> "$f" 2>/dev/null || true
}
# the fixed stage a human-readable step belongs to
ul_stage_of() {
  case $1 in
    *"Checks"*|*"Health check before"*|*"Known fixes"*|*"Services still"*|"Sunshine OS update"|*"Checking for updates"*) echo preflight ;;
    *"Signing keys"*|*"Sunshine tools"*|*"keyring"*|*"Keyring"*|*"trusting"*) echo trust ;;
    *"mirror"*|*"Mirror"*|*"repositories"*) echo mirrors ;;
    *"Arch Linux news"*|*"news"*) echo news ;;
    *"Updating system packages"*|*"updater itself"*|*"offline bundle"*) echo install ;;
    *"migrations"*|*"Drivers"*|*"Declarative"*) echo migrations ;;
    *"Flatpak"*|*"AUR"*|*"own sources"*|*"Apps you chose"*|*"Tidying"*) echo foreign ;;
    *"Health check"*) echo health ;;
    *) echo "${UL_LAST_STAGE:-preflight}" ;;
  esac
}

# --- resume: update.state (JSON) says which stage a run reached; a run that did not reach "done" was interrupted ---
ul_state_set() {   # ul_state_set STAGE [PACKAGES...]
  local stage=$1; shift
  mkdir -p "$UL_STATE" 2>/dev/null || return 0
  python3 -c '
import json,sys,time
run,stage,*pk=sys.argv[1:]
print(json.dumps({"schema":1,"run":run,"stage":stage,"packages":pk,"txn":None,"ts":int(time.time())}))' "$UL_RUN_ID" "$stage" "$@" > "$UL_STATE/update.state.new" 2>/dev/null \
    && mv -f "$UL_STATE/update.state.new" "$UL_STATE/update.state"
  return 0
}
# 0 = the last run was interrupted (prints the stage it reached)
ul_interrupted() {
  [ -s "$UL_STATE/update.state" ] || return 1
  python3 -c '
import json,sys
d=json.load(open(sys.argv[1]))
if d.get("stage")=="done" or d.get("run")==sys.argv[2]: sys.exit(1)
print(d.get("stage",""))' "$UL_STATE/update.state" "$UL_RUN_ID" 2>/dev/null
}
# Packages of the last pacman transaction that began and never completed (power cut, killed terminal): one per line.
ul_unfinished_pkgs() {
  [ -r "$UL_PACMAN_LOG" ] || return 0
  awk '/\[ALPM\] transaction started/{open=1; n=0; delete p; next}
       /\[ALPM\] transaction completed/{open=0; next}
       open && /\[ALPM\] (upgraded|installed|reinstalled) /{ split($0,a," "); p[++n]=a[4] }
       END{ if(open) for(i=1;i<=n;i++) print p[i] }' "$UL_PACMAN_LOG" | sort -u
}
# 0 = the pacman log ends inside a transaction (started without completed), even if no package was recorded yet
ul_txn_open() {
  [ -r "$UL_PACMAN_LOG" ] || return 1
  [ "$(awk '/\[ALPM\] transaction started/{o=1} /\[ALPM\] transaction completed/{o=0} END{print o+0}' "$UL_PACMAN_LOG")" = 1 ]
}
# Reinstall what an interrupted transaction left half-done (from the cache first, then the mirrors); 0 = nothing to do or repaired
ul_resume() {
  local st pk f
  st=$(ul_interrupted) || return 0
  ul_say "$(loc "The last update was interrupted (at: $st); finishing it first")"
  ul_journal install running "resume after: $st"
  ul_wait_lock 0 || { ul_bad "$(loc "A package manager still holds the lock; try again when it is done.")"; return 1; }
  for f in "$UL_CACHE"/*.part "$UL_CACHE"/download-*; do [ -e "$f" ] && rm -rf "$f" && ul_journal install running "removed partial download ${f##*/}"; done
  mapfile -t pk < <( { ul_unfinished_pkgs; python3 -c 'import json,sys; print("\n".join((lambda d: d.get("packages") or d.get("pkgs") or [])(json.load(open(sys.argv[1])))))' "$UL_STATE/update.state" 2>/dev/null; } | awk 'NF' | sort -u)
  if [ "${#pk[@]}" -gt 0 ]; then
    ul_bad "$(loc "Packages left half-installed:") ${pk[*]}"
    # the cache first (already downloaded and signed), then the mirrors
    pacman -S --noconfirm --needed "${pk[@]}" </dev/null >/dev/null 2>&1 || pacman -S --noconfirm "${pk[@]}" </dev/null >/dev/null 2>&1 \
      || pacman -Sy --noconfirm "${pk[@]}" </dev/null >/dev/null 2>&1 || { ul_journal install failed "resume: ${pk[*]}"; return 1; }
  fi
  pacman -Dk >/dev/null 2>&1 || ul_journal install failed "pacman -Dk reports database problems"
  ul_state_set done
  ul_journal install succeeded "resume: ${pk[*]}"; return 0
}

# --- lock: wait for another package manager to finish (a store, PackageKit, a second terminal) before anyone is asked to kill it ---
ul_lock_holders() { find /proc/[0-9]*/fd -lname "${UL_LOCK:-/var/lib/pacman/db.lck}" 2>/dev/null | sed -n 's#^/proc/\([0-9]*\)/.*#\1#p' | sort -un; }
# ul_wait_lock [SECONDS]: 0 = the lock is free (a leftover file is removed), 1 = still held after the wait
ul_wait_lock() {
  local lock=${UL_LOCK:-/var/lib/pacman/db.lck} max=${1:-$(ul_conf lock_wait 120)} n=0 who
  [ -e "$lock" ] || return 0
  while [ -n "$(ul_lock_holders)" ]; do
    if [ "$n" -eq 0 ]; then
      who=$(for p in $(ul_lock_holders); do printf '%s(%s) ' "$(cat /proc/$p/comm 2>/dev/null)" "$p"; done)
      ul_say "$(loc "Another package manager is working: waiting for it to finish (up to ${max}s)")"; ul_journal preflight running "lock held by ${who% }, waiting up to ${max}s"
    fi
    [ "$n" -lt "$max" ] || { ul_journal preflight failed "lock still held after ${max}s"; return 1; }
    sleep "${UL_POLL:-2}"; n=$((n + ${UL_POLL:-2}))
  done
  rm -f "$lock"; ul_journal preflight succeeded "stale db.lck removed (no process holds it)"; return 0
}

# --- held packages: names in update-hold.conf (and pacman's IgnorePkg) are never updated by this tool ---
ul_held() { [ -r "$UL_HOLD_FILE" ] && sed 's/#.*//' "$UL_HOLD_FILE" | awk 'NF{print $1}' | sort -u; }
# prints "--ignore a,b" or nothing
ul_hold_args() { local l; l=$(ul_held | paste -sd,); [ -z "$l" ] || printf '%s\n%s\n' --ignore "$l"; }
ul_hold() {   # hold|unhold PKG
  local act=$1 pkg=$2
  case $pkg in ''|*[!A-Za-z0-9@._+-]*) ul_bad "bad package name: $pkg"; return 1;; esac
  mkdir -p "${UL_HOLD_FILE%/*}"; touch "$UL_HOLD_FILE"
  if [ "$act" = hold ]; then ul_held | grep -qx "$pkg" || echo "$pkg" >> "$UL_HOLD_FILE"
  else sed -i "/^[[:space:]]*$(printf '%s' "$pkg" | sed 's/[.+]/\\&/g')[[:space:]]*\(#.*\)\{0,1\}$/d" "$UL_HOLD_FILE"; fi
}
# held packages that have an update waiting (stdin: "name old -> new" lines of checkupdates): said at the end, never forgotten
ul_held_report() { local h; h=$(ul_held); [ -n "$h" ] || return 0; awk 'NR==FNR{h[$1]=1; next} ($1 in h){print "  • "$0}' <(echo "$h") -; }

# --- mirrors: a failed sync tries the next source instead of ending the update ---
ul_save_mirrors() { [ -s "$UL_MIRRORLIST" ] && mkdir -p "$UL_STATE" && cp -f "$UL_MIRRORLIST" "$UL_STATE/mirrorlist.good" 2>/dev/null; return 0; }
# the first active Server line goes last: a dead first mirror no longer decides the run
ul_rotate_mirrors() {
  python3 - "$UL_MIRRORLIST" <<'PY' || return 1
import sys
p=sys.argv[1]; L=open(p).read().split("\n")
i=[k for k,l in enumerate(L) if l.startswith("Server")]
if len(i)<2: sys.exit(1)
first=L.pop(i[0]); L.insert(i[-1],first)
open(p,"w").write("\n".join(L))
PY
}
# ul_sync [EXTRA PACMAN OPTIONS]: refresh the package databases, down a ladder. 0 = databases are fresh.
ul_sync() {
  local step
  for step in plain rank lastgood rotate fallback; do
    case $step in
      plain)    ;;
      rank)     ul_say "$(loc "Mirror problem: ranking the mirrors again")"
                command -v sunshine-mirrors >/dev/null && sunshine-mirrors refresh all --now >/dev/null 2>&1 ;;
      lastgood) [ -s "$UL_STATE/mirrorlist.good" ] || continue
                ul_say "$(loc "Using the last mirror list that worked")"; cp -f "$UL_STATE/mirrorlist.good" "$UL_MIRRORLIST" ;;
      rotate)   ul_rotate_mirrors || continue; ul_say "$(loc "Trying the next mirror")" ;;
      fallback) [ -s "$UL_FALLBACK_MIRRORS" ] || continue
                ul_say "$(loc "Using the built-in mirror list")"; cp -f "$UL_FALLBACK_MIRRORS" "$UL_MIRRORLIST" ;;
    esac
    pacman -Sy --noconfirm "$@" </dev/null >/dev/null 2>&1; local rc=$?
    if [ "$rc" = 0 ]; then
      ul_save_mirrors; ul_journal mirrors succeeded "$step"; return 0
    fi
    if [ "$rc" -ge 128 ]; then ul_journal mirrors failed "interrupted ($rc, $step)"; return "$rc"; fi
    ul_journal mirrors failed "$step"
  done
  ul_try_fix update.mirrors && return 0
  return 1
}

# --- keyring: refresh the signing keys before anything is verified ---
ul_keyring() {
  local pkg
  pacman -S --noconfirm --needed archlinux-keyring </dev/null >/dev/null 2>&1 && { ul_journal trust succeeded keyring-refresh; return 0; }
  ul_bad "$(loc "The keyring could not be refreshed: re-populating the keys")"
  if pacman-key --populate >/dev/null 2>&1 && pacman -Q archlinux-keyring >/dev/null 2>&1; then
    # the populate worked: a refresh that still fails is the network's fault, not the keys'
    ul_journal trust succeeded keyring-populate; return 0
  fi
  pkg=$(ls -t "$UL_CACHE"/archlinux-keyring-*.pkg.tar.* 2>/dev/null | grep -v '\.sig$' | head -1)
  if [ -n "$pkg" ] && pacman -U --noconfirm "$pkg" </dev/null >/dev/null 2>&1 && pacman-key --populate >/dev/null 2>&1; then
    ul_journal trust succeeded keyring-cache; return 0
  fi
  if [ -d /usr/share/pacman/keyrings ] && pacman-key --init >/dev/null 2>&1 && pacman-key --populate >/dev/null 2>&1; then
    ul_journal trust succeeded keyring-reinit; return 0
  fi
  ul_try_fix update.keyring && { ul_journal trust succeeded keyring-care; return 0; }
  ul_journal trust failed keyring; return 1
}

# --- partial upgrades: -Sy followed by anything but a full upgrade is the way Arch systems break ---
# ul_partial_check: 0 = the package state is complete, 1 = the databases are newer than the last full upgrade AND packages are pending
ul_partial_check() {
  [ -r "$UL_PACMAN_LOG" ] || return 0
  local sy su
  sy=$(grep -n 'synchronizing package lists' "$UL_PACMAN_LOG" | tail -1 | cut -d: -f1)
  su=$(grep -nE 'starting full system upgrade|update finished' "$UL_PACMAN_LOG" | tail -1 | cut -d: -f1)
  [ -n "$sy" ] && [ "${su:-0}" -lt "$sy" ] || return 0
  [ -z "$(pacman -Qu 2>/dev/null | grep -v '\[ignored\]$')" ]   # pending packages after a bare database refresh: the partial state
}
# ul_guard_pacman_args ARGS...: refuse a -Sy without -u (it would create the partial state); 0 = fine, 2 = refused
ul_guard_pacman_args() {
  local a sy="" u=""
  for a in "$@"; do
    case $a in --refresh) sy=1;; --sysupgrade) u=1;; --*) ;; -*S*y*) sy=1; case $a in *u*) u=1;; esac;; -*S*u*) u=1;; esac
  done
  [ -z "$sy" ] || [ -n "$u" ] || { ul_bad "$(loc "Refusing -Sy without -u: a database refresh followed by a single install is a partial upgrade.")"; return 2; }
}

# --- Arch news: 0 = nothing that needs action, 1 = a recent item asks for manual action (its title is printed) ---
# ul_news_blocking [FEEDFILE]: uses the file when given (offline use and tests), else the live feed; no feed = not blocking.
ul_news_blocking() {
  local feed
  if [ -n "${1:-}" ]; then feed=$(cat "$1"); else feed=$(curl -fsS --max-time 8 https://archlinux.org/feeds/news/ 2>/dev/null) || return 0; fi
  local t; t=$(printf '%s' "$feed" | python3 -c '
import sys,re,datetime,email.utils
x=sys.stdin.read()
for it in re.findall(r"<item>(.*?)</item>",x,re.S)[:4]:
    t=re.search(r"<title>(.*?)</title>",it,re.S); d=re.search(r"<pubDate>(.*?)</pubDate>",it,re.S); b=re.search(r"<description>(.*?)</description>",it,re.S)
    if not (t and d): continue
    dt=email.utils.parsedate_to_datetime(d.group(1)); dt=dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc); age=(datetime.datetime.now(datetime.timezone.utc)-dt).days
    if age<=21 and re.search(r"intervention|manual|requires? (manual|action)|before (you )?upgrad",t.group(1)+(b.group(1) if b else ""),re.I): print(t.group(1))' 2>/dev/null)
  [ -z "$t" ] || { printf '%s\n' "$t"; return 1; }
}

# --- kernel and initramfs: after the packages, every installed kernel must have an image and an initramfs that match ---
# ul_boot_problems: one line per problem "pkgbase<TAB>what"; empty = all fine
ul_kernel_owned() {
  [ -f "$1/vmlinuz" ] && pacman -Qqo "$1/vmlinuz" >/dev/null 2>&1
}
ul_boot_problems() {
  local d base ver
  for d in "$UL_MODDIR"/*/; do
    [ -f "$d/pkgbase" ] || continue
    # kernel-modules-hook keeps an unowned copy of the running kernel until the next boot.
    # It is a fallback for the currently running session, not an installed kernel to repair.
    ul_kernel_owned "${d%/}" || continue
    base=$(cat "$d/pkgbase"); ver=$(basename "$d")
    [ -s "$UL_BOOT/vmlinuz-$base" ] || { printf '%s\tkernel image missing\n' "$base"; continue; }
    [ -s "$UL_BOOT/initramfs-$base.img" ] || { printf '%s\tinitramfs missing\n' "$base"; continue; }
    [ "$(stat -c %s "$UL_BOOT/initramfs-$base.img")" -gt "${UL_MIN_INITRAMFS:-1048576}" ] || { printf '%s\tinitramfs too small\n' "$base"; continue; }
    [ "$UL_BOOT/initramfs-$base.img" -nt "$d/pkgbase" ] || [ ! "$d/pkgbase" -nt "$UL_BOOT/initramfs-$base.img" ] || { printf '%s\tinitramfs older than its modules\n' "$base"; continue; }
    if command -v lsinitcpio >/dev/null && [ -z "${UL_NO_LSINITCPIO:-}" ]; then
      lsinitcpio "$UL_BOOT/initramfs-$base.img" 2>/dev/null | grep -q "lib/modules/$ver" || [ -z "$ver" ] || printf '%s\tinitramfs holds no modules for %s\n' "$base" "$ver"
    fi
  done
}
# ul_verify_boot: check and repair down the ladder. 0 = good, 1 = still broken (the manual commands are printed)
ul_verify_boot() {
  local probs base rc=0 step ok
  # a container or chroot has no boot loader of its own: its kernel files are not this system's to repair
  if [ -z "${UL_FORCE_BOOT_CHECK:-}" ] && { [ -e /.dockerenv ] || [ -e /run/.containerenv ] || systemd-detect-virt --container --quiet 2>/dev/null; }; then
    ul_journal verify skipped "container"; return 0
  fi
  probs=$(ul_boot_problems); [ -z "$probs" ] && { ul_journal verify succeeded boot-files; return 0; }
  while IFS=$'\t' read -r base _; do
    [ -n "$base" ] || continue
    ul_bad "$(loc "Boot files of kernel '$base' are incomplete: repairing")"
    ok=
    for step in mkinitcpio reinstall rebuildtool; do
      case $step in
        mkinitcpio)  command -v mkinitcpio >/dev/null && mkinitcpio -p "$base" >/dev/null 2>&1 ;;
        reinstall)   pacman -S --noconfirm "$base" </dev/null >/dev/null 2>&1 ;;
        rebuildtool) command -v sunshine-boot-rebuild >/dev/null && sunshine-boot-rebuild >/dev/null 2>&1 ;;
      esac
      if ! ul_boot_problems | grep -q "^$base	"; then ok=$step; break; fi
    done
    if [ -n "$ok" ]; then ul_ok "$(loc "Repaired with: $ok")"; ul_journal verify verified "$base:$ok"
    else rc=1; ul_journal verify failed "$base"
      printf '  %s\n    sudo mkinitcpio -p %s\n    sudo pacman -S %s\n    sudo grub-mkconfig -o /boot/grub/grub.cfg\n' \
        "$(loc "Could not repair it automatically. Do not restart yet. Try, in this order:")" "$base" "$base"
    fi
  done <<< "$probs"
  [ "$rc" = 0 ] && command -v grub-mkconfig >/dev/null && [ -f "$UL_BOOT/grub/grub.cfg" ] && [ -z "${UL_NO_GRUB:-}" ] && grub-mkconfig -o "$UL_BOOT/grub/grub.cfg" >/dev/null 2>&1
  return "$rc"
}

# --- reboot and service restarts (needrestart-style) ---
# ul_reboot_reasons: one reason per line; empty = no restart needed
ul_reboot_reasons() {
  local run=${UL_UNAME:-$(uname -r)}
  [ -d "$UL_MODDIR/$run" ] || echo "the running kernel ($run) was replaced by an update"
  local v
  # a newer installed kernel of the same package than the one that runs
  for v in "$UL_MODDIR"/*/; do v=$(basename "$v"); [ "$v" = "$run" ] && continue
    [ -f "$UL_MODDIR/$v/pkgbase" ] && ul_kernel_owned "$UL_MODDIR/$v" && [ -f "$UL_MODDIR/$run/pkgbase" ] && [ "$(cat "$UL_MODDIR/$v/pkgbase")" = "$(cat "$UL_MODDIR/$run/pkgbase")" ] \
      && [ "$(printf '%s\n%s\n' "$run" "$v" | sort -V | tail -1)" = "$v" ] && echo "a newer kernel ($v) is installed"
  done
  [ ! -s "${UL_REBOOT_MARK:-/var/lib/sunshine/reboot-recommended}" ] || echo "an updated package asks for a restart (sunshine-reboot-recommended)"
  return 0
}
# services running deleted libraries; sunshine-services knows which are safe to restart. Fallback: scan /proc ourselves.
ul_stale_units() {
  if command -v sunshine-services >/dev/null; then sunshine-services list 2>/dev/null; return; fi
  local m u
  for m in /proc/[0-9]*/maps; do
    grep -qE ' [^ ]+\.so[^ ]* \(deleted\)' "$m" 2>/dev/null || continue
    u=$(sed -n 's#.*/\([^/]*\.service\)$#\1#p' "${m%maps}cgroup" 2>/dev/null | head -1); [ -n "$u" ] && echo "$u"
  done | sort -u
}

# --- conflicts: say what is wrong in words and give the exact commands, for the common cases ---
# ul_explain_conflict LOGTEXT: prints hints; 0 if it recognised something
ul_explain_conflict() {
  local log=$1 hit=1 p
  if grep -q 'are in conflict' <<< "$log"; then hit=0
    sed -nE 's/^:: ([^ ]+) and ([^ ]+) are in conflict.*/  \1 and \2 cannot both be installed. If you want \2: sudo pacman -Rdd \1 \&\& sudo pacman -S \2/p' <<< "$log"; fi
  if grep -q 'breaks dependency' <<< "$log"; then hit=0
    while IFS= read -r p; do
      [ -n "$p" ] || continue
      if pacman -Qmq 2>/dev/null | grep -qx "$p"; then echo "  $p is an AUR/foreign package: rebuild it against the new library (paru -S $p) or hold it back: sunshine-update --hold $p"
      else echo "  $p needs a version the update would remove: wait for the repository to catch up, or sunshine-update --hold $p"; fi
    done < <(sed -nE "s/.*required by ([^ ]+)\$/\1/p" <<< "$log" | sort -u)
  fi
  if grep -q 'exists in filesystem' <<< "$log"; then hit=0
    echo "  A file exists that no package owns. See which: pacman -Qo <file>. If it is safe to overwrite: sudo pacman -Syu --overwrite '<file>'"; fi
  if grep -qE 'unable to satisfy dependency' <<< "$log"; then hit=0
    echo "  A dependency is missing in the enabled repositories. Check the repository list: sunshine-repo order"; fi
  return "$hit"
}

# --- orphans, AUR and foreign packages: listed with reasons; removal only when asked, and after a restore point ---
ul_orphans() { pacman -Qdtq 2>/dev/null; }
ul_foreign() {   # foreign packages (not in any sync database), with a hint when a repository carries them now
  local p; for p in $(pacman -Qmq 2>/dev/null); do
    if pacman -Si "$p" >/dev/null 2>&1; then echo "$p	now in a repository: switch with pacman -S $p"; else echo "$p	AUR or local build"; fi
  done
}

# --- offline bundle: download everything on a machine with internet; apply on one without ---
# ul_bundle_create DIR: fills DIR/pkg, DIR/db and DIR/SHA256SUMS (the packages stay signed; the target machine verifies them again)
ul_bundle_create() {
  local d=$1 tmp; [ -n "$d" ] || { ul_bad "usage: --bundle-create DIR"; return 1; }
  mkdir -p "$d/pkg" "$d/db" || return 1
  tmp=$(mktemp -d); mkdir -p "$tmp/db"; cp -a /var/lib/pacman/local "$tmp/db/" || { rm -rf "$tmp"; return 1; }
  pacman --dbpath "$tmp/db" -Syuw --noconfirm --cachedir "$d/pkg" </dev/null || { rm -rf "$tmp"; ul_bad "$(loc "The download failed")"; return 1; }
  cp -f "$tmp"/db/sync/*.db "$d/db/" && rm -rf "$tmp"
  ( cd "$d" && find pkg db -type f ! -name '*.part' -exec sha256sum {} + > SHA256SUMS ) && ul_ok "$(loc "Bundle ready:") $d"
}
# ul_bundle_apply DIR: verify the checksums, install the databases, run the full upgrade from the bundle only (no network)
ul_bundle_apply() {
  local d=$1
  [ -s "$d/SHA256SUMS" ] || { ul_bad "$(loc "Not a bundle: SHA256SUMS is missing")"; return 1; }
  ( cd "$d" && sha256sum --quiet -c SHA256SUMS ) || { ul_bad "$(loc "The bundle is damaged or was changed: nothing was installed")"; return 1; }
  mkdir -p /var/lib/pacman/sync && cp -f "$d"/db/*.db /var/lib/pacman/sync/ || return 1
  pacman -Su --noconfirm --cachedir "$d/pkg" --cachedir "$UL_CACHE" </dev/null
}

# --- unattended: a safe policy. ul_unattended_gate: 0 = go, 2 = deferred (the reason is printed and journaled) ---
# Never unattended: news that asks for action, battery, low space, a kernel-update on a system with no restore point, held back pairs.
ul_unattended_gate() {
  local why=
  [ "$(ul_conf unattended off)" = on ] || [ -n "${UL_FORCE_UNATTENDED:-}" ] || why="unattended updates are switched off (update.conf: unattended=on)"
  if [ -z "$why" ]; then
    local t; t=$(ul_news_blocking) || why="Arch news asks for manual action: $t"
  fi
  if [ -z "$why" ] && [ -z "${UL_NO_POWER:-}" ]; then
    local ac; for ac in /sys/class/power_supply/*/online; do [ -r "$ac" ] && [ "$(cat "$ac")" = 1 ] && { ac=ok; break; }; ac=; done
    [ "$ac" = ok ] || ! ls /sys/class/power_supply/BAT*/status >/dev/null 2>&1 || why="on battery power"
  fi
  if [ -z "$why" ] && command -v sunshine-snapshot >/dev/null && ! sunshine-snapshot check >/dev/null 2>&1 && [ "$(ul_conf unattended_needs_restore_point yes)" = yes ]; then
    why="no restore point is possible on this system (set unattended_needs_restore_point=no to allow)"
  fi
  if [ -z "$why" ] && [ "$(df --output=avail -BM / | tail -1 | tr -dc 0-9)" -lt "$(ul_conf unattended_min_free_mb 2048)" ]; then why="less than $(ul_conf unattended_min_free_mb 2048) MB free on /"; fi
  [ -z "$why" ] && return 0
  ul_say "$(loc "Unattended update deferred:") $why"; ul_journal preflight skipped "policy: $why"; return 2
}

# ul_try_fix FIX_ID: ask the care engine to run the fix ladder when it exists (FRAMEWORK-SPEC sec 9); 0 = it fixed and verified, 1 = unavailable or failed
ul_try_fix() { command -v sunshine-care >/dev/null && sunshine-care fix --id "$1" --yes >/dev/null 2>&1; }
