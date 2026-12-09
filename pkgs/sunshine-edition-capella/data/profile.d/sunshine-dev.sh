# Sunshine OS, Capella edition: enable direnv and mise in interactive bash and zsh sessions, only when they are installed.
# Turn off for one session: SUNSHINE_DEV_NOHOOK=1   for good: touch ~/.config/sunshine/no-dev-hook
# (fish: add `direnv hook fish | source` and `mise activate fish | source` to ~/.config/fish/config.fish.)
case $- in *i*) ;; *) return 0 2>/dev/null || exit 0 ;; esac
[ -n "${SUNSHINE_DEV_NOHOOK:-}" ] && return 0
[ -e "${XDG_CONFIG_HOME:-$HOME/.config}/sunshine/no-dev-hook" ] && return 0
if [ -n "${BASH_VERSION:-}" ]; then _sd_shell=bash
elif [ -n "${ZSH_VERSION:-}" ]; then _sd_shell=zsh
else return 0
fi
if command -v mise >/dev/null 2>&1; then
  eval "$(mise activate "$_sd_shell")"
fi
if command -v direnv >/dev/null 2>&1; then
  eval "$(direnv hook "$_sd_shell")"
fi
unset _sd_shell
