#!/usr/bin/env bash
set -euo pipefail

chooser=${1:?path to sunshine-desktops}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin"
cat > "$tmp/bin/pacman" <<'PACMAN'
#!/usr/bin/env bash
case "$*" in
  -Slq)
    printf '%s\n' plasma-desktop gnome-shell cinnamon budgie-desktop cosmic i3-wm sway hyprland niri openbox qtile bspwm awesome \
      xfce4-whiskermenu-plugin thunar-archive-plugin mate-terminal pluma caja-open-terminal breeze-icons
    ;;
  -Sgq)
    # Match pacman -Sgq with no group argument: package members are listed, group names are not.
    printf '%s\n' exo garcon thunar caja marco mate-backgrounds lximage-qt lxqt-about lxqt-admin
    ;;
  -Sgq\ xfce4|-Sgq\ mate|-Sgq\ lxqt)
    case "$2" in
      xfce4) printf '%s\n' exo garcon thunar ;;
      mate) printf '%s\n' caja marco mate-backgrounds ;;
      lxqt) printf '%s\n' lximage-qt lxqt-about lxqt-admin ;;
    esac
    ;;
  *) exit 1 ;;
esac
PACMAN
chmod +x "$tmp/bin/pacman"
out=$(PATH="$tmp/bin:$PATH" "$chooser" list)
for name in xfce mate lxqt; do
  line=$(printf '%s\n' "$out" | awk -v n="$name" '$1 == n {print; exit}')
  [[ "$line" == *available* && "$line" != *"not in the enabled repositories"* ]] || {
    printf 'FAIL: %s group was reported unavailable: %s\n' "$name" "$line" >&2
    exit 1
  }
done
printf 'desktop package groups: available\n'
