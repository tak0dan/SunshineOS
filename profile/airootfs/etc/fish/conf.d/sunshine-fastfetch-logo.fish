# fastfetch reads the edition PNG from ~/.config/fastfetch/logo/current; existing user choices are never replaced
if status is-interactive; and test -n "$HOME"; and test -w "$HOME"; and not test -e "$HOME/.config/fastfetch/logo/current"; and not test -L "$HOME/.config/fastfetch/logo/current"
    mkdir -p "$HOME/.config/fastfetch/logo" 2>/dev/null; and ln -s /etc/sunshine/edition-logo.png "$HOME/.config/fastfetch/logo/current" 2>/dev/null
end
