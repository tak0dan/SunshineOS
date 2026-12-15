#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
UI=$ROOT/overlay/system/usr/local/lib/sunshine/ui.sh
TEST_USER=$(id -un)
TEST_USER_HOME=$(getent passwd "$TEST_USER" | cut -d: -f6)
source_ui() {
  env "$@" bash -eu -c 'source "$1"; printf "%s\n" "$SUN_CONF_USER"' bash "$UI"
}

[[ $(source_ui -u HOME -u XDG_CONFIG_HOME -u SUDO_USER) == /root/.config/sunshine/tools.conf ]]
[[ $(source_ui -u XDG_CONFIG_HOME -u SUDO_USER HOME=/tmp/user-home) == /tmp/user-home/.config/sunshine/tools.conf ]]
[[ $(source_ui -u HOME -u SUDO_USER XDG_CONFIG_HOME='/tmp/custom config') == '/tmp/custom config/sunshine/tools.conf' ]]
[[ $(source_ui -u HOME -u XDG_CONFIG_HOME SUDO_USER="$TEST_USER") == "$TEST_USER_HOME/.config/sunshine/tools.conf" ]]
[[ $(source_ui -u XDG_CONFIG_HOME -u SUDO_USER HOME=) == /root/.config/sunshine/tools.conf ]]

printf 'sunshine UI environment tests passed\n'
