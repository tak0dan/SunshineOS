# Sunshine OS bash configuration
[[ $- != *i* ]] && return

export EDITOR=nano
export VISUAL=nano
export BROWSER=firefox
export PATH="$HOME/.local/bin:$HOME/Applications:$PATH"
HISTSIZE=20000; HISTFILESIZE=40000; HISTCONTROL=ignoreboth:erasedups
shopt -s histappend checkwinsize autocd 2>/dev/null

[ -r /usr/share/bash-completion/bash_completion ] && . /usr/share/bash-completion/bash_completion
command -v starship >/dev/null && eval "$(starship init bash)"
command -v zoxide   >/dev/null && eval "$(zoxide init bash --cmd cd)"

if command -v eza >/dev/null; then
  alias ls='eza --icons --group-directories-first'; alias ll='eza -l --icons --group-directories-first --git'; alias la='eza -la --icons'
else
  alias ls='ls --color=auto'; alias ll='ls -lh --color=auto'
fi
command -v bat >/dev/null && alias cat='bat --paging=never --style=plain'
alias update='sunshine-update'; alias store='sunshine-store'
alias install='sudo pacman -S'; alias remove='sudo pacman -Rns'; alias search='pacman -Ss'; alias aur='paru -S'
alias ..='cd ..'; alias ...='cd ../..'; alias grep='grep --color=auto'

# Typed a Debian/Fedora/Windows package command? Say what to use here instead of a bare "command not found".
command_not_found_handle() {
  local c=$1; shift
  case $c in
    apt|apt-get|aptitude|dnf|yum|zypper|winget|brew)
      case ${1:-} in
        install|add) echo "$c is not on this system. Sunshine OS uses uni, which also understands $c syntax: uni install ${*:2}" ;;
        remove|purge|uninstall|autoremove) echo "$c is not on this system. Try: uni remove ${*:2}" ;;
        search) echo "$c is not on this system. Try: uni search ${*:2}" ;;
        update|upgrade|full-upgrade|dist-upgrade|refresh) echo "$c is not on this system. Update everything with: sunshine-update" ;;
        *) echo "$c is not on this system. Sunshine OS uses uni (uni --help), or the Sunshine Store window." ;;
      esac ;;
    dpkg) echo "dpkg is not on this system: .deb files are for Debian. Look for the program in the Sunshine Store or with: uni search NAME" ;;
    add-apt-repository) echo "PPAs are Ubuntu-only. Other sources work like this: uni sources, uni enable SOURCE" ;;
    *) printf 'bash: %s: command not found\n' "$c" >&2 ;;
  esac >&2
  return 127
}
