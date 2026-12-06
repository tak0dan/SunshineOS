#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

controller=BUILDING_MATERIALS/newpkgs/sunshine4/addons/windowmode/files/WindowModeController.qml
chrome=BUILDING_MATERIALS/newpkgs/sunshine4/addons/windowmode/files/WindowChrome.qml
row=BUILDING_MATERIALS/newpkgs/sunshine4/addons/windowmode/files/WindowModeRow.qml
addon=BUILDING_MATERIALS/newpkgs/sunshine4/addons/windowmode/addon.toml

grep -Fq 'enabled ? "enable" : "disable"' "$controller"
! grep -Eq 'action = "(set|unset)"' "$controller"
grep -Fq 'options.tiling = false' "$controller"
grep -Fq 'options.tiling = true' "$controller"
grep -Fq 'special:sunshine-minimized' "$controller"
grep -Fq 'workspace: origin' "$controller"
grep -Fq 'follow = true' "$controller"
grep -Fq 'mode = "maximized"' "$controller"
grep -Fq 'function close(address)' "$controller"
grep -Fq 'DragHandler {' "$chrome"
grep -Fq 'action: "minimize"' "$chrome"
grep -Fq 'action: "close"' "$chrome"
grep -Fq 'setTiling(!Config.options.sunshineWindowMode.tiling)' "$row"
grep -Fq 'restore(modelData.address)' "$row"
grep -Fq 'file = "modules/ii/overview/OverviewWidget.qml"' "$addon"
grep -Fq 'after = "Column { // Workspaces"' "$addon"
grep -Fq 'S4Window.WindowModeRow {' "$addon"
echo "windowmode source contract passed"
