FROM archlinux:latest
RUN pacman -Syu --noconfirm --needed hyprland quickshell grim mesa qt6-base qt6-declarative qt6-5compat qt6-svg qt6-wayland qt6-multimedia qt6-positioning qt6-sensors qt6-imageformats qt6-virtualkeyboard qt6-tools jq python git sudo ttf-roboto noto-fonts papirus-icon-theme libglvnd pixman 2>&1 | tail -3
RUN useradd -m u && echo ok
