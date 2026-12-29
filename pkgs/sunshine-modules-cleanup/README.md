# sunshine-modules-cleanup

The pre and post pacman hooks copy the currently running kernel's module tree to `/usr/lib/modules/backup` and restore it after a kernel install or upgrade. This keeps modules needed by the running session available until the computer restarts.

At boot, `linux-modules-cleanup.service` leaves the running kernel and every kernel whose `vmlinuz` is owned by pacman in place. It moves other versioned module trees to `/usr/lib/modules/.old`, keeping them available for recovery. `systemd-tmpfiles` removes those archived trees after four weeks.

SunshineOS boot repair, health and update checks use pacman ownership when choosing installed kernels, so the temporary fallback does not appear as an installed kernel.
