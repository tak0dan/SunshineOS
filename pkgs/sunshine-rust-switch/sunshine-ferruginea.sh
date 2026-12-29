# Ferruginea: put the port shims first on the PATH of ordinary users (never root, so boot, repair and hook paths keep the originals).
# Revert: sunshine-rust-switch off
if [ "$(id -u)" != 0 ] && [ -d /usr/lib/sunshine/ferruginea/bin ] && [ ! -e /etc/sunshine/rust-off ] && [ ! -e "${XDG_CONFIG_HOME:-$HOME/.config}/sunshine/rust-off" ]; then
  case ":$PATH:" in *:/usr/lib/sunshine/ferruginea/bin:*) ;; *) PATH=/usr/lib/sunshine/ferruginea/bin:$PATH; export PATH ;; esac
fi
