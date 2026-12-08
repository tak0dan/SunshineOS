# Sunshine Toolbox

Maintenance, repair and setup for Sunshine OS in one window, written from scratch in Python (PyQt6). It offers the areas of the another distro
Toolbox (maintenance, system components, settings, gaming, kernels, boot, diagnostics, configuration reset, services, apps) with Sunshine's
own tools underneath. No code, packages, repositories or keys of other distributions are used.

* **A queue you can see.** Add tasks, reorder or remove them, review, then they run one after another with live output, a result for every
  step and a history. When a step fails the rest is held back (unless you ask to go on), and what did not succeed stays in the queue.
* **Everything is data.** `catalogue/*.toml` describes every task: command argument lists (never a shell string), parameter patterns,
  confirmation texts, and whether it needs root, a terminal or works in the live session.
* **Narrow privileges.** The window runs as you. Root steps go to `sunshine-toolbox-helper` through polkit; it loads the catalogue from the
  root-owned system directory, checks every id and parameter again, refuses the whole queue if one entry is wrong, runs with a clean
  environment, holds a lock and logs to `/var/log/sunshine/toolbox.log`.
* **Command line:** `sunshine-toolbox --list`, `sunshine-toolbox --run clean.cache mirrors.arch update.system [--dry-run]`.

Tests (catalogue, injection attempts, runner, system helper, and the window itself offscreen): `tests/run.sh`.
