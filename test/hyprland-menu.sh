#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
EDIT="$ROOT/tools/sunshineos-edits.py"
PATCH="$ROOT/hyprland/patches/sunshineos.patch"
END4="$ROOT/cache/end4-up"
# Sunshine4 targets end-4's II shell. The dock app icon alone may change; its
# existing overview action and the native panel family must remain intact.
grep -Fq 'onClicked: GlobalStates.overviewOpen = !GlobalStates.overviewOpen' "$PATCH"
grep -Fq 'Quickshell.iconPath("sunshine-menu", "application-x-executable")' "$PATCH"
grep -Fq 'property bool enable: true' "$PATCH"
grep -Fq 'property bool pinnedOnStartup: true' "$PATCH"
grep -Fq 'modules/ii/dock/Dock.qml' "$EDIT"
grep -Fq 'GlobalStates.overviewOpen = !GlobalStates.overviewOpen' "$PATCH"
if grep -Eq 'panelFamily: "waffle"|modules/waffle/bar/StartButton.qml|panelFamily.*waffle' "$EDIT" "$PATCH"; then
  echo 'Sunshine defaults must not switch to or patch the unsupported Waffle family' >&2
  exit 1
fi
grep -Fq 'sunshine-icon-theme' "$ROOT/profile/packages.x86_64"

# The sparkle at the far left belongs to end-4's assistant/sidebar, not the
# application overview. The Sunshine menu icon belongs on the dock control
# that toggles the overview (also available from Super+Tab).
grep -Fq 'GlobalStates.sidebarLeftOpen = !GlobalStates.sidebarLeftOpen' \
  "$END4/dots/.config/quickshell/ii/modules/ii/bar/LeftSidebarButton.qml"
grep -Fq 'hl.bind("SUPER + Tab", hl.dsp.global("quickshell:overviewWorkspacesToggle")' \
  "$END4/dots/.config/hypr/hyprland/keybinds.lua"
grep -Fq 'hl.bind("SUPER + Space", hl.dsp.window.float({ action = "toggle" })' \
  "$END4/dots/.config/hypr/hyprland/keybinds.lua"

echo 'Hyprland II launcher, sidebar, and keybinding contracts passed'
