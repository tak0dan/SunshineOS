 # Shared look of the Sunshine tools (source it):  . /usr/local/lib/sunshine/ui.sh
 # say / ok / bad / sec           coloured lines (warm wording when cozy=on, night wording from 22:00 to 08:00)
 # t KEY                          the text for KEY in the selected language
 # sun_run "label" command...     runs a command behind a moving graph, then an ok line, or on failure the output and a fix hint
 # sun_wait "label" LOG command...  the graph only, command output in LOG; the caller prints the result line
 # sun_success_anim [message]     the website's logo animation with the message in its name strip
 # Animation needs a terminal; NO_COLOR, TERM=dumb/linux or animation=off give plain text.
 # sun_exec_priv cmd...           re-exec a tool with terminal sudo when started from a terminal, polkit only from a launcher
 # sun_item KIND text...          an indented status line under a section; KIND is ok|bad|warn|info|fixed (the shape sunshine-health-scan reads: "  ✘ text", "  ! text")
 # sun_step N TOTAL title         a section heading with its place in a run:  ☀ title  (2/5)
 # sun_bullet text...             "  • text" (a list under a heading)
 # sun_kv KEY VALUE               "  key  value" with the keys aligned by the caller's width (SUN_KV_W, default 14)
 # sun_table                      reads TSV on stdin (first line = headers), prints an aligned table clipped to the terminal width
 # sun_summary OK WARN FAIL [FIXED]  the closing line of a check: counts with the heading colour, red on failure
 # sun_confirm TEXT [y|n]         one-key question (needs a terminal; no terminal or no answer = the default, n unless told)
 # The colours, glyphs, graph frames and timings come from ui-style.conf (the same file sunshine_ui.py reads); docs/tools-style.md describes the look.
 # SUNSHINE_REDUCE_MOTION=1 (or motion=reduced in tools.conf) keeps colours and glyphs but never animates.
 [ -n "${SUN_UI_LOADED:-}" ] && return 0; SUN_UI_LOADED=1
SUN_CONF_SYS=/etc/sunshine/tools.conf; SUN_CONF_USER=${XDG_CONFIG_HOME:-${SUDO_USER:+$(getent passwd "$SUDO_USER" | cut -d: -f6)/.config}}; SUN_CONF_USER=${SUN_CONF_USER:-${HOME:-/root}/.config}/sunshine/tools.conf
 sun_conf() { local v; for f in "$SUN_CONF_USER" "$SUN_CONF_SYS"; do [ -r "$f" ] && v=$(sed -n "s/^$1=//p" "$f" | tail -1) && [ -n "$v" ] && { printf '%s' "$v"; return; }; done; printf '%s' "$2"; }
 SUN_COZY=$(sun_conf cozy on); SUN_ANIM=$(sun_conf animation on); SUN_MOTION=$(sun_conf motion full); SUN_LANG=$(sun_conf language auto)
 SUN_GRAPH=$(sun_conf graph auto); SUN_NIGHT_MODE=$(sun_conf night auto)
 SUN_FIX_HINT=${SUN_FIX_HINT:-"Check the output above; sunshine-doctor --fix repairs what is safe."}
 # Night: 22:00-08:00 local time, or forced with night=on/off in tools.conf. The site's tools demo has the same switch.
 SUN_NIGHT=0
 case "$SUN_NIGHT_MODE" in
   on) SUN_NIGHT=1 ;;
   off) SUN_NIGHT=0 ;;
   *) h=$(date +%H 2>/dev/null); if [ -n "$h" ] && { [ "$h" -ge 22 ] || [ "$h" -lt 8 ]; }; then SUN_NIGHT=1; fi ;;
 esac
 if [ "$SUN_LANG" = auto ]; then
   SUN_LANG=en; _l=${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}; _l=${_l:0:2}   # a language is a word list <lang>.tsv
   [ -n "$_l" ] && [ "$_l" != en ] && [ -r "${SUNSHINE_I18N:-/usr/share/sunshine/i18n}/$_l.tsv" ] && SUN_LANG=$_l
   grep -qi '^city=.*toulouse' /etc/sunshine/install-location 2>/dev/null && SUN_LANG=uk
 fi
 declare -gA T
 if [ "$SUN_LANG" != en ] && [ -r "${SUNSHINE_I18N:-/usr/share/sunshine/i18n}/$SUN_LANG.tsv" ]; then
   while IFS=$'\t' read -r _k _v; do [ -n "$_k" ] && [ "${_k:0:1}" != '#' ] && T[$_k]=$_v; done < "${SUNSHINE_I18N:-/usr/share/sunshine/i18n}/$SUN_LANG.tsv"
 fi
 # loc "English text": exact match, or a "prefix*" entry (the rest of the text, usually a value, is kept)
 loc() { local s=$* k; [ "$SUN_LANG" = en ] && { printf '%s' "$s"; return; }
   if [ -n "${T[$s]+x}" ]; then printf '%s' "${T[$s]}"; return; fi
   for k in "${!T[@]}"; do [[ $k == *'*' ]] && [[ $s == "${k%\*}"* ]] && { printf '%s%s' "${T[$k]%\*}" "${s#"${k%\*}"}"; return; }; done
   printf '%s' "$s"; }
 t() { local k=$1; [ -n "${T[$k]+x}" ] && printf '%s' "${T[$k]}" || printf '%s' "${2:-$1}"; }
 # the style file sits next to this library; without it the tools print plain text (no colour, ASCII marks) instead of failing
 declare -gA S
 _sun_style=${SUN_UI_STYLE:-${BASH_SOURCE[0]%/*}/ui-style.conf}
 if [ -r "$_sun_style" ]; then
   while IFS== read -r _k _v; do [ -n "$_k" ] && [ "${_k:0:1}" != '#' ] && S[$_k]=$_v; done < "$_sun_style"
 else
   S[glyph.section]='*'; S[plain.section]='*'; S[glyph.ok]=+; S[cozy.ok]=; S[plain.ok]=+; S[cozy.bad]=; S[cozy.bad_night]=; S[glyph.bad]=x; S[glyph.warn]=!; S[glyph.info]=i; S[glyph.fixed]='~'; S[glyph.bullet]=-; S[glyph.ellipsis]='...'
   S[graph.bars]='. o O o'; S[graph.cycle]=14; S[graph.width]=12; S[graph.width_narrow]=6; S[graph.narrow_below]=30; S[timing.frame]=0.09; S[timing.elapsed_after]=5
   S[layout.item_indent]=2; S[layout.table_gap]=2
 fi
 _sgr() { [ -n "${S[color.$1]:-}" ] && printf '\e[%sm' "${S[color.$1]}"; }
 B=$(_sgr bold); Y=$(_sgr title); O=$(_sgr accent); G=$(_sgr ok); R=$(_sgr bad); D=$(_sgr dim); N=$'\e[0m'
 # rose-pine pastel blue + pink for the night logo and the night messages
 PINE=$(_sgr pine); ROSE=$(_sgr rose); IRIS=$(_sgr iris)
 OKC=$G; BADI="${S[glyph.bad]} ${S[cozy.bad]}"; [ "$SUN_NIGHT" = 1 ] && { OKC=$PINE; BADI="${S[glyph.bad]} ${S[cozy.bad_night]}"; }
 # no colour codes into pipes, logs or with NO_COLOR
 if ! [ -t 1 ] || [ -n "${NO_COLOR:-}" ] || [ "${TERM:-}" = dumb ]; then B=; Y=; O=; G=; R=; D=; N=; PINE=; ROSE=; IRIS=; OKC=; fi
 _cozy() { [ "$SUN_COZY" = on ] && printf '%s' "$1" || printf '%s' "$2"; }
 _sun_night_notice() { [ "${_SUN_NOTICED:-0}" = 0 ] || return 0; [ "$SUN_COZY" = on ] && [ "$SUN_NIGHT" = 1 ] || return 0
   _SUN_NOTICED=1; printf '%s%s %s%s\n' "$IRIS" '🌙' "$(t cozy_done_night 'You really should rest now. Take a good care of your health 🌙💤')" "$N"; }
 sun_sec() { _sun_night_notice; printf '\n%s%s %s%s\n' "$Y$B" "$(_cozy "${S[glyph.section]}" "${S[plain.section]}")" "$(loc "$*")" "$N"; }
 sec() { sun_sec "$@"; }
 say() { sec "$@"; }
 ok()  { printf '%s%s %s%s\n' "$OKC" "$(_cozy "${S[glyph.ok]} ${S[cozy.ok]}" "${S[plain.ok]}")" "$(loc "$*")" "$N"; }
 bad() { printf '%s%s %s%s\n' "$R" "$BADI" "$(loc "$*")" "$N"; }
 cozy_done() { [ "$SUN_COZY" = on ] || return 0
   if [ "$SUN_NIGHT" = 1 ]; then printf '%s\n' "$IRIS$(t cozy_done_night 'You really should rest now. Take a good care of your health 🌙💤')$N"
   else printf '%s\n' "$Y$(t cozy_done 'All done. Have a warm cup of tea and enjoy the sunshine ☀️🍵')$N"; fi; }

 # ---- the shared building blocks of a check/report tool (same shapes as sunshine_ui.py) ----
 # sun_item KIND text...: two spaces, the mark, the text. ok/bad/warn/info/fixed; fixed reads "↺ fixed: text".
 sun_item() { local kind=$1 c mark pad msg; shift
   pad=$(printf '%*s' "${S[layout.item_indent]:-2}" '')
   case $kind in ok) c=$OKC mark=${S[glyph.ok]};; bad) c=$R mark=${S[glyph.bad]};; warn) c=$Y mark=${S[glyph.warn]};;
     fixed) c=$G mark="${S[glyph.fixed]} $(loc 'fixed:')";; *) c=$D mark=${S[glyph.info]};; esac
   msg=$(loc "$*"); printf '%s%s%s%s %s\n' "$pad" "$c" "$mark" "$N" "$msg"; }
 sun_step() { local n=$1 total=$2; shift 2; _sun_night_notice; printf '\n%s%s %s%s  %s(%s/%s)%s\n' "$Y$B" "$(_cozy "${S[glyph.section]}" "${S[plain.section]}")" "$(loc "$*")" "$N" "$D" "$n" "$total" "$N"; }
 sun_bullet() { printf '%*s%s %s\n' "${S[layout.item_indent]:-2}" '' "${S[glyph.bullet]}" "$(loc "$*")"; }
 sun_kv() { printf '  %s%-*s%s %s\n' "$D" "${SUN_KV_W:-14}" "$1" "$N" "$2"; }
 # sun_table: TSV on stdin, first line the headers; columns padded to their widest cell, the line clipped to the terminal (never wrapped)
 sun_table() { _sun_size; local gap; gap=$(printf '%*s' "${S[layout.table_gap]:-2}" '')
   awk -F'\t' -v cols="$SUN_COLS" -v gap="$gap" -v pad="$(printf '%*s' "${S[layout.item_indent]:-2}" '')" -v hd="$B" -v nn="$N" -v ell="${S[glyph.ellipsis]:-…}" '
     { for (i=1;i<=NF;i++) { c[NR,i]=$i; if (length($i)>w[i]) w[i]=length($i) } if (NF>m) m=NF; n=NR }
     END { for (r=1;r<=n;r++) { line=""; for (i=1;i<=m;i++) { cell=c[r,i]; line=line sprintf("%-" w[i] "s", cell) (i<m?gap:"") }
         sub(/ +$/,"",line); if (length(pad line)>cols-1) line=substr(line,1,cols-1-length(pad)-length(ell)) ell
         if (r==1) printf "%s%s%s%s\n", pad, hd, line, nn; else print pad line } }'; }
 sun_summary() { local okn=$1 warn=$2 fail=$3 fixed=${4:-0} c=$G msg
   [ "$fail" -gt 0 ] && c=$R
   msg="$okn $(loc ok), $warn $(loc warnings), $fail $(loc problems)"; [ "$fixed" -gt 0 ] && msg+=", $fixed $(loc fixed)"
   printf '\n%s%s%s%s\n' "$c" "$B" "$msg" "$N"; }
 sun_confirm() { local def=${2:-n} a=; [ -t 0 ] && [ -t 1 ] || { [ "$def" = y ]; return; }
   printf '%s [%s] ' "$(loc "$1")" "$([ "$def" = y ] && echo Y/n || echo y/N)"; read -r -n 1 a || a=; echo
   [ -z "$a" ] && a=$def; [ "${a,,}" = y ]; }

 # Privilege elevation: a tool started in a terminal asks for the password IN that terminal (sudo); only a launcher/desktop entry uses polkit.
 sun_is_tty() { [ -t 0 ] && [ -t 1 ]; }
 sun_priv() { [ "$(id -u)" -eq 0 ] && return 0; if sun_is_tty; then printf 'sudo'; else printf 'pkexec'; fi; }
 sun_exec_priv() { if [ "$(id -u)" -eq 0 ]; then exec "$@"; fi
   if sun_is_tty; then exec sudo "$@"; fi
   exec pkexec "$@"; }

 # One frame of the progress graph. Four graphs (bars, wave, equalizer, pulse) cycle in auto mode;
 # graph=bars|wave|eq|pulse in tools.conf picks one. Each graph is a moving window, not a spinner.
 _sun_graph_frame() {
   local i=$1 w=${2:-12} mode=${3:-$SUN_GRAPH} k g=''; local -a h
   if [ "$mode" = auto ] || [ -z "$mode" ]; then mode=$(( (i / ${S[graph.cycle]:-14}) % 4 + 1 )); fi
   case "$mode" in bars|1) mode=bars ;; wave|2) mode=wave ;; eq|3) mode=eq ;; *) mode=pulse ;; esac
   read -ra h <<< "${S[graph.$mode]:-${S[graph.bars]}}"      # the frames are words of the style file; the wave's ~ is kept as a plain word
   for ((k=0; k<w; k++)); do g+=${h[$(( (i + k*3 + (k%4)*2) % ${#h[@]} ))]}; done
   printf '%s' "$g"
 }
 # ---- animations as on the website: a moving graph while a step works, the logo animation after success ----
 _sun_fancy() { [ "$SUN_ANIM" = on ] && [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && [ -z "${SUNSHINE_REDUCE_MOTION:-}" ] && [ "$SUN_MOTION" != reduced ] || return 1
   case ${TERM:-dumb} in dumb|linux) return 1 ;; esac; }          # the Linux console font lacks these characters
 _sun_size() { local s; { s=$(stty size <&3 2>/dev/null) || s=; } 3>&1; SUN_ROWS=${s% *}; SUN_COLS=${s#* }
   [ "${SUN_ROWS:-0}" -gt 0 ] 2>/dev/null || SUN_ROWS=24; [ "${SUN_COLS:-0}" -gt 0 ] 2>/dev/null || SUN_COLS=80; }
 # Cursor hidden between guard and unguard; Ctrl+C, TERM or HUP stop the child, show the cursor and then act as they would have.
 _sun_guard() { local s; _SUN_CHILD=${1:-}; _SUN_SAVED=$(trap -p INT TERM HUP); for s in INT TERM HUP; do trap "_sun_interrupted $s" "$s"; done; printf '\e[?25l'; }
 _sun_unguard() { printf '\e[?25h'; trap - INT TERM HUP; eval "$_SUN_SAVED"; }
 _sun_interrupted() { printf '\r\e[K'; [ -n "$_SUN_CHILD" ] && { kill -TERM "$_SUN_CHILD" 2>/dev/null || true; }; _sun_unguard; kill -s "$1" "$BASHPID"; }

 sun_wait() {            # sun_wait "label" LOG cmd args...   returns the status of cmd
   local label log=$2 pid rc i=0 t0=$SECONDS w secs room shown c=$Y
   label=$(loc "$1"); shift 2
   _sun_fancy || { "$@" >"$log" 2>&1; return; }
   [ "$SUN_NIGHT" = 1 ] && c=$IRIS
   { trap - INT QUIT; "$@"; } >"$log" 2>&1 & pid=$!        # without the trap a background step would ignore Ctrl+C and keep running
   _sun_guard "$pid"
   while kill -0 "$pid" 2>/dev/null; do
     [ $((i % 14)) -eq 0 ] && _sun_size
     w=${S[graph.width]}; [ "$SUN_COLS" -lt "${S[graph.narrow_below]}" ] && w=${S[graph.width_narrow]}
     secs=; [ $((SECONDS - t0)) -ge "${S[timing.elapsed_after]}" ] && secs="  $((SECONDS - t0))s"
     # one line, never wrapped (a wrapped line cannot be redrawn); the last column stays free
     room=$((SUN_COLS - 3 - w - ${#secs})); shown=$label
     if [ "$room" -lt 2 ]; then shown=; elif [ ${#shown} -gt "$room" ]; then shown=${shown:0:room-1}…; fi
     printf '\r%s%s  %s%s%s\e[K' "$c" "$(_sun_graph_frame "$i" "$w")" "$shown" "$secs" "$N"
     i=$((i + 1)); sleep "${S[timing.frame]}"
   done
   wait "$pid" && rc=0 || rc=$?
   printf '\r\e[K'; _sun_unguard
   return "$rc"
 }

 _tool_message() { case ${0##*/} in
   sunshine-update-run) loc "System updated" ;;
   sunshine-upgrade) loc "Upgrade done" ;;
   sunshine-migrate) loc "Migration done" ;;
   sunshine-sanity) loc "Sanity passed" ;;
   sunshine-health) loc "Health checked" ;;
   sunshine-repair) loc "Repair assessed" ;;
   sunshine-rescue) loc "Rescue assessed" ;;
   sunshine-report) loc "Report ready" ;;
   sunshine-restore-visuals) loc "Visuals restored" ;;
   sunshine-fix-pacman) loc "Package manager repaired" ;;
   *) loc "All done" ;;
 esac; }

 # The website's logo animation (its hero), the name strip reading the tool's text. The player (stdlib python, shared with UNI)
 # draws below the earlier output and leaves the cursor under the whole picture, so nothing printed later can land inside it.
 SUN_LOGO_DIR=/usr/share/sunshine/logo-anim      # set here, never taken from the environment: the tools run it as root
 sun_success_anim() {
   [ "$SUN_ANIM" = on ] && [ -t 1 ] || return 0
   local msg=${1:-${SUN_SUCCESS_MSG:-}} c=$Y when=--day
   [ -n "$msg" ] || msg=$(_tool_message)
   msg=$(loc "$msg"); [ "$SUN_NIGHT" = 1 ] && { c=$IRIS; when=--night; }
   _sun_fancy && python3 -I "$SUN_LOGO_DIR/sunshine_anim.py" --success "$msg" "$when" 2>/dev/null && return 0
   printf '%s%s  %s%s\n' "$c" "$(_cozy "${S[glyph.section]}" "${S[plain.section]}")" "$msg" "$N"           # plain terminal, too small, or no python
 }

 sun_run() {            # sun_run "label" cmd args...
   local label=$1 log rc; shift
   log=$(mktemp)
   _sun_fancy || printf '%s ...\n' "$(loc "$label")"
   sun_wait "$label" "$log" "$@" && rc=0 || rc=$?
   if [ "$rc" -eq 0 ]; then ok "$label"
   else bad "$label"; [ -n "$SUN_FIX_HINT" ] && printf '  %s%s%s\n' "$D" "$(loc "$SUN_FIX_HINT")" "$N"; tail -n 20 "$log"; fi
   rm -f "$log"; return "$rc"
 }

 # ---- internet check: several independent methods, so one blocked protocol never means "no internet" (ping alone is dropped by many networks,
 # virtual machines and firewalls). sun_online returns 0 when ANY method works and sets SUN_NET_METHOD to the one that did; on failure SUN_NET_WHY
 # says where it stops (link, route, DNS, HTTP, captive portal) so the message can be specific. sun_online_quick uses only the first method.
 sun_online_quick() { curl -fsI --max-time "${1:-6}" https://archlinux.org >/dev/null 2>&1; }
 sun_online() {
   SUN_NET_METHOD=; SUN_NET_WHY=
   local code body u
   # 1. the main test: an HTTPS request to the package site (works through proxies and everything a browser can reach)
   if sun_online_quick 6; then SUN_NET_METHOD="HTTPS archlinux.org"; return 0; fi
   # 2. the Arch mirror network and a second host, plain HTTP and HTTPS (a different server, different port)
   for u in https://geo.mirror.pkgbuild.com/ http://geo.mirror.pkgbuild.com/ https://www.gnu.org/; do
     if curl -fsI --max-time 6 "$u" >/dev/null 2>&1; then SUN_NET_METHOD="HTTP(S) $u"; return 0; fi
   done
   # 3. the connectivity-check pages browsers use: HTTP 204 = free internet; a redirect (30x) means a captive portal (a login page)
   for u in http://connectivity-check.ubuntu.com/ https://www.gstatic.com/generate_204 http://nmcheck.gnome.org/check_network_status.txt; do
     code=$(curl -s -o /dev/null --max-time 6 -w '%{http_code}' "$u" 2>/dev/null)
     case "$code" in 204) SUN_NET_METHOD="connectivity check $u"; return 0;; 30*) SUN_NET_WHY=portal;; esac
   done
   [ "$SUN_NET_WHY" = portal ] && return 1
   # 4. NetworkManager's own verdict
   if command -v nmcli >/dev/null 2>&1 && [ "$(nmcli -t networking connectivity check 2>/dev/null)" = full ]; then SUN_NET_METHOD="NetworkManager says full"; return 0; fi
   # 5. a raw TCP connection to public addresses (no DNS, no HTTP): proves the route works even if names do not resolve
   for u in 1.1.1.1:443 8.8.8.8:53 9.9.9.9:443; do
     if timeout 4 bash -c "exec 3<>/dev/tcp/${u%:*}/${u#*:}" 2>/dev/null; then SUN_NET_METHOD="TCP $u"; SUN_NET_WHY=dns-or-http; return 0; fi
   done
   # 6. last resort: ping
   for u in 1.1.1.1 8.8.8.8; do if ping -c1 -W3 "$u" >/dev/null 2>&1; then SUN_NET_METHOD="ping $u"; return 0; fi; done
   # nothing worked: find out where it stops
   if ! ip -4 route 2>/dev/null | grep -q '^default'; then SUN_NET_WHY=route
   elif ! getent hosts archlinux.org >/dev/null 2>&1; then SUN_NET_WHY=dns
   else SUN_NET_WHY=blocked; fi
   return 1
 }
 sun_net_explain() {   # a sentence for the user after sun_online failed
   case "${SUN_NET_WHY:-}" in
     route) loc "This computer is not connected to a network (no route). Connect to Wi-Fi or a cable and try again.";;
     dns) loc "Connected, but names do not resolve (DNS). Try: sunshine-fix network";;
     portal) loc "A login page (captive portal) is blocking the internet: open a browser and sign in to the network first.";;
     blocked) loc "A network is there but web requests do not get through (firewall, proxy or VPN?).";;
     *) loc "No internet connection. Connect to Wi-Fi or a cable and try again.";;
   esac
 }
