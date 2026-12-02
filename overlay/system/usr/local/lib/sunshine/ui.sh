 # Shared look of the Sunshine tools (source it):  . /usr/local/lib/sunshine/ui.sh
 # say / ok / bad / sec           coloured lines (warm wording when cozy=on, night wording from 22:00 to 08:00)
 # t KEY                          the text for KEY in the selected language
 # sun_run "label" command...     runs a command behind a moving graph, then an ok line, or on failure the output and a fix hint
 # sun_wait "label" LOG command...  the graph only, command output in LOG; the caller prints the result line
 # sun_success_anim [message]     the braille sun of the website's Tools tab
 # Animation needs a terminal; NO_COLOR, TERM=dumb/linux or animation=off give plain text.
 # sun_exec_priv cmd...           re-exec a tool with terminal sudo when started from a terminal, polkit only from a launcher
 [ -n "${SUN_UI_LOADED:-}" ] && return 0; SUN_UI_LOADED=1
 SUN_CONF_SYS=/etc/sunshine/tools.conf; SUN_CONF_USER=${XDG_CONFIG_HOME:-${SUDO_USER:+$(getent passwd "$SUDO_USER" | cut -d: -f6)/.config}}; SUN_CONF_USER=${SUN_CONF_USER:-$HOME/.config}/sunshine/tools.conf
 sun_conf() { local v; for f in "$SUN_CONF_USER" "$SUN_CONF_SYS"; do [ -r "$f" ] && v=$(sed -n "s/^$1=//p" "$f" | tail -1) && [ -n "$v" ] && { printf '%s' "$v"; return; }; done; printf '%s' "$2"; }
 SUN_COZY=$(sun_conf cozy on); SUN_ANIM=$(sun_conf animation on); SUN_LANG=$(sun_conf language auto)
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
   case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in uk*) SUN_LANG=uk ;; *) SUN_LANG=en ;; esac
   grep -qi '^city=.*toulouse' /etc/sunshine/install-location 2>/dev/null && SUN_LANG=uk
 fi
 declare -A T
 if [ "$SUN_LANG" = uk ] && [ -r ${SUNSHINE_I18N:-/usr/share/sunshine/i18n}/uk.tsv ]; then
   while IFS=$'\t' read -r _k _v; do [ -n "$_k" ] && T[$_k]=$_v; done < ${SUNSHINE_I18N:-/usr/share/sunshine/i18n}/uk.tsv
 fi
 # loc "English text": exact match, or a "prefix*" entry (the rest of the text, usually a value, is kept)
 loc() { local s=$* k; [ "$SUN_LANG" = en ] && { printf '%s' "$s"; return; }
   if [ -n "${T[$s]+x}" ]; then printf '%s' "${T[$s]}"; return; fi
   for k in "${!T[@]}"; do [[ $k == *'*' ]] && [[ $s == "${k%\*}"* ]] && { printf '%s%s' "${T[$k]%\*}" "${s#"${k%\*}"}"; return; }; done
   printf '%s' "$s"; }
 t() { local k=$1; [ -n "${T[$k]+x}" ] && printf '%s' "${T[$k]}" || printf '%s' "${2:-$1}"; }
 B=$'\e[1m'; Y=$'\e[38;5;220m'; O=$'\e[38;5;208m'; G=$'\e[32m'; R=$'\e[31m'; D=$'\e[2m'; N=$'\e[0m'
 # rose-pine pastel blue + pink for the night logo and the night messages
 PINE=$'\e[38;2;156;207;216m'; ROSE=$'\e[38;2;234;154;151m'; IRIS=$'\e[38;2;196;167;231m'
 OKC=$G; BADI='✘ 🫖'; [ "$SUN_NIGHT" = 1 ] && { OKC=$PINE; BADI='✘ 🌑'; }
 # no colour codes into pipes, logs or with NO_COLOR
 if ! [ -t 1 ] || [ -n "${NO_COLOR:-}" ]; then B=; Y=; O=; G=; R=; D=; N=; PINE=; ROSE=; IRIS=; OKC=; fi
 _cozy() { [ "$SUN_COZY" = on ] && printf '%s' "$1" || printf '%s' "$2"; }
 _sun_night_notice() { [ "${_SUN_NOTICED:-0}" = 0 ] || return 0; [ "$SUN_COZY" = on ] && [ "$SUN_NIGHT" = 1 ] || return 0
   _SUN_NOTICED=1; printf '%s%s %s%s\n' "$IRIS" '🌙' "$(t cozy_done_night 'You really should rest now. Take a good care of your health 🌙💤')" "$N"; }
 sec() { _sun_night_notice; printf '\n%s%s %s%s\n' "$Y$B" "$(_cozy ☀ 🌙)" "$(loc "$*")" "$N"; }
 say() { sec "$@"; }
 ok()  { printf '%s%s %s%s\n' "$OKC" "$(_cozy '✔ ☕' '✧ 🌙')" "$(loc "$*")" "$N"; }
 bad() { printf '%s%s %s%s\n' "$R" "$BADI" "$(loc "$*")" "$N"; }
 cozy_done() { [ "$SUN_COZY" = on ] || return 0
   if [ "$SUN_NIGHT" = 1 ]; then printf '%s\n' "$IRIS$(t cozy_done_night 'You really should rest now. Take a good care of your health 🌙💤')$N"
   else printf '%s\n' "$Y$(t cozy_done 'All done. Have a warm cup of tea and enjoy the sunshine ☀️🍵')$N"; fi; }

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
   if [ "$mode" = auto ] || [ -z "$mode" ]; then mode=$(( (i / 14) % 4 + 1 )); fi
   case "$mode" in
     bars|1) h=(▁ ▂ ▃ ▄ ▅ ▆ ▇ █ ▇ ▆ ▅ ▄ ▃ ▂) ;;
     wave|2) h=(∿ ∽ ≈ ∿ '~' ≋ '~' ∿ ∽ ≈ ∿ '~' ≋ '~') ;;      # an unquoted ~ became the home directory
     eq|3)   h=(▁ ▂ ▄ ▆ █ ▆ ▄ ▂ ▁ ▃ ▅ ▇ ▅ ▃ ▁) ;;
     *)      h=(· ∘ ○ ◌ ◎ ● ◉ ◎ ◌ ○ ∘ · ● ◉ ○) ;;
   esac
   for ((k=0; k<w; k++)); do g+=${h[$(( (i + k*3 + (k%4)*2) % ${#h[@]} ))]}; done
   printf '%s' "$g"
 }
 # ---- animations (the website's Tools tab): a moving graph while a step works, the braille sun after success ----
 _sun_fancy() { [ "$SUN_ANIM" = on ] && [ -t 1 ] && [ -z "${NO_COLOR:-}" ] || return 1
   case ${TERM:-dumb} in dumb|linux) return 1 ;; esac; }          # the Linux console font has no braille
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
     w=12; [ "$SUN_COLS" -lt 30 ] && w=6
     secs=; [ $((SECONDS - t0)) -ge 5 ] && secs="  $((SECONDS - t0))s"
     # one line, never wrapped (a wrapped line cannot be redrawn); the last column stays free
     room=$((SUN_COLS - 3 - w - ${#secs})); shown=$label
     if [ "$room" -lt 2 ]; then shown=; elif [ ${#shown} -gt "$room" ]; then shown=${shown:0:room-1}…; fi
     printf '\r%s%s  %s%s%s\e[K' "$c" "$(_sun_graph_frame "$i" "$w")" "$shown" "$secs" "$N"
     i=$((i + 1)); sleep 0.09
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

 _SUN_ART=(
   ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢰⡆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣾⣷⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠰⣦⣄⠀⠀⠘⣧⡀⠀⣿⣿⠀⢀⣼⠃⠀⠀⣠⣴⠆⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠀⠙⢿⣷⣤⡀⢻⡷⠀⠿⠿⠀⢾⡟⢀⣤⣾⡿⠋⠀⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⣀⠀⠀⠻⣿⠛⠀⢀⣠⣤⣤⣄⡀⠀⠛⣿⠟⠀⠀⣀⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠉⠻⢿⡶⠀⢀⣾⣿⣿⣿⣿⣿⣿⣷⡀⠀⢶⡿⠟⠉⠀⠀⠀⠀⠀
   ⠀⢀⣀⣠⣤⣤⣤⣤⡄⠀⣾⣿⣿⣿⣿⣿⣿⣿⣿⣷⠀⢠⣤⣤⣤⣤⣄⣀⡀⠀
   ⠀⠈⠉⠙⠛⠛⠛⠛⠃⠀⢿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠀⠘⠛⠛⠛⠛⠋⠉⠁⠀
   ⠀⠀⠀⠀⠀⣀⣴⣾⠷⠀⠈⢿⣿⣿⣿⣿⣿⣿⡿⠁⠀⠾⣷⣦⣀⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠉⠀⠀⣴⣿⣤⠀⠈⠙⠛⠛⠋⠁⠀⣤⣿⣦⠀⠀⠉⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠀⣠⣾⡿⠛⠁⣼⡷⠀⣶⣶⠀⢾⣧⠈⠛⢿⣷⣄⠀⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠰⠟⠋⠀⠀⢠⡟⠁⠀⣿⣿⠀⠈⢻⡄⠀⠀⠙⠻⠆⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢿⡿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
   ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠸⠇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
 )
 # Ring colours, centre to rim: 7 equal OKLCH steps (design-math) between the site's --hover #ffd25c and --dim #d9531e;
 # at night through the site's rose-pine pine #9ccfd8, iris #c4a7e7, rose #ea9a97.
 _SUN_DAY=('255;210;92' '252;189;69' '248;169;49' '242;147;32' '235;126;21' '227;105;22' '217;83;30')
 _SUN_NIGHT_RINGS=('156;207;216' '153;198;232' '170;184;240' '196;167;231' '216;159;209' '230;154;181' '234;154;151')
 # The braille sun with rings of colour travelling outwards. Drawn line by line below the earlier output (it scrolls like any
 # other text), the message goes under it, and the cursor ends after both, so nothing printed later can land inside the picture.
 sun_success_anim() {
   [ "$SUN_ANIM" = on ] && [ -t 1 ] || return 0
   local msg=${1:-${SUN_SUCCESS_MSG:-}} n q d k pad c=$Y
   [ -n "$msg" ] || msg=$(_tool_message)
   msg=$(loc "$msg"); [ "$SUN_NIGHT" = 1 ] && c=$IRIS
   _sun_size
   if ! _sun_fancy || [ "$SUN_COLS" -le 30 ] || [ "$SUN_ROWS" -le 15 ]; then printf '%s%s  %s%s\n' "$c" "$(_cozy ☀ 🌙)" "$msg" "$N"; return 0; fi
   local -a rings=("${_SUN_DAY[@]}"); [ "$SUN_NIGHT" = 1 ] && rings=("${_SUN_NIGHT_RINGS[@]}")
   _sun_guard
   for ((n = 0; n <= 24; n++)); do        # 24 = two periods of 12: the last frame is the plain gradient, bright centre to dark rim
     [ "$n" -gt 0 ] && { sleep 0.07; printf '\e[14A'; }
     for ((q = 0; q < 14; q++)); do
       d=$((q < 7 ? 6 - q : q - 7)); k=$(((d - n + 24) % 12)); [ "$k" -gt 6 ] && k=$((12 - k))
       printf '\r\e[38;2;%sm%s\e[0m\n' "${rings[k]}" "${_SUN_ART[q]}"
     done
   done
   [ ${#msg} -ge "$SUN_COLS" ] && msg=${msg:0:SUN_COLS-2}…
   pad=$(((30 - ${#msg}) / 2)); [ "$pad" -lt 0 ] && pad=0
   printf '%*s%s%s%s\n' "$pad" '' "$c" "$msg" "$N"
   _sun_unguard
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
