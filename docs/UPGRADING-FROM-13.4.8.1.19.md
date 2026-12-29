# Updating a system installed from 13.4.8.1.19

A plain `sudo pacman -Syu` on a system installed from the 13.4.8.1.19 ISO stops with

    error: failed to commit transaction (conflicting files)
    sunshine-base: /usr/share/sunshine/temple/DONORS.md exists in filesystem   (43 files under /usr/share/sunshine/temple)

Nothing is upgraded and nothing is damaged. Why: the ISO build copied `/usr/share/sunshine/temple` into the live root without a package
owning it, and the installer copied it to the disk; `sunshine-base` 0.9-107 and later ship those files, and pacman refuses to replace files no
package owns (it checks this before any hook can run, so a package cannot fix it itself).

**Use the Sunshine updater** (Settings, the tray, the Store, or `sudo sunshine-update-run --yes`): it recognises exactly this case (only unowned
`sunshine-base` files named by pacman), adopts those exact files and retries. Nothing else is ever overwritten.

**Raw pacman**, one line, only the Sunshine-owned folder:

    sudo pacman -Syu --overwrite '/usr/share/sunshine/temple/*'

ISOs built after this one install a `sunshine-base` that owns these files, so they do not have the problem. Found by the VM update-path
test (`test/post_install_update.py`, case s2-03c); the matrix records the plain-pacman result as `<case>+update-raw` and the supported updater as `<case>+update`.
