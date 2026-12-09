# sunshine-edition-capella

The Sunshine-specific part of the Capella edition (a strong developer setup for users). The applications (editors, direnv, mise, just, ccache, mold, k3d ...) come from the upstream packages the edition lists; this package holds only the Sunshine settings and the `sunshine-dev` command.

## sunshine-dev

| command | what it does |
|---|---|
| `sunshine-dev new <stack> <dir>` | scaffold a project; stacks `python node rust go c web`. Each gets `.envrc` (direnv), `mise.toml` (toolchain pin), `justfile`, `.pre-commit-config.yaml`, `.gitignore`, `.devcontainer/devcontainer.json`, a README and a tiny source tree. Existing files are never overwritten. Templates: `/usr/share/sunshine/dev-templates/<stack>/` (`@NAME@` and `@PKG@` are replaced). |
| `sunshine-dev doctor` | checks the shell hook, direnv, mise, just, pre-commit, docker/podman socket, inotify and `vm.max_map_count` limits, ccache, sccache, mold/lld, k3d/kind. `--strict` exits 1 on any warning. |
| `sunshine-dev cluster up\|down\|status` | local cluster with k3d (default) or kind from `/usr/share/sunshine/dev-defaults/cluster/{k3d,kind}.yaml` (1 control plane, 2 workers, ports 8080/8443 to 80/443). `--tool`, `--name`, `--config`, `--dry-run`. Without the tool or a container runtime it says what is missing. |
| `sunshine-dev optimise [--dry-run]` | shows the tuning and applies what is missing for your user: ccache/sccache config, `~/.cargo/config.toml` with the mold (or lld) linker. The sysctl values are shipped as `/usr/lib/sysctl.d/60-sunshine-dev.conf` (active at boot); as root `optimise` also sets them at once, otherwise it prints the `sudo sysctl` line. |
| `sunshine-dev editors` | installs the Neovim `init.lua` (lazy.nvim, telescope, gitsigns), merges VSCodium settings (your keys win) and installs the extension ids of `dev-defaults/vscodium/extensions.txt` when `nvim` / `codium` exist. |

## Files

- `/usr/lib/sysctl.d/60-sunshine-dev.conf`: `fs.inotify.max_user_watches`, `fs.inotify.max_user_instances`, `vm.max_map_count`.
- `/etc/profile.d/sunshine-dev.sh`: direnv and mise hooks for interactive bash/zsh when installed. Off: `SUNSHINE_DEV_NOHOOK=1` or `touch ~/.config/sunshine/no-dev-hook`.
- `/usr/share/sunshine/dev-defaults/`: ccache, sccache, cargo (template), Neovim, VSCodium, cluster configs.
