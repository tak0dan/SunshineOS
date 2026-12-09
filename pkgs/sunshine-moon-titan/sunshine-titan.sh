# Sunshine moon Titan: development defaults for login shells (sh, bash, zsh read /etc/profile.d/*.sh). Your own settings win.
if [ -z "${EDITOR:-}" ]; then
  for _e in nvim vim nano; do
    if command -v "$_e" >/dev/null 2>&1; then export EDITOR="$_e"; break; fi
  done
  unset _e
fi
[ -n "${MAKEFLAGS:-}" ] || export MAKEFLAGS="-j$(nproc 2>/dev/null || echo 1)"
export DOTNET_CLI_TELEMETRY_OPTOUT="${DOTNET_CLI_TELEMETRY_OPTOUT:-1}"
