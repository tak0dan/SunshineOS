# sunshine-mirrors

Ranks the Arch (and Chaotic-AUR) mirror lists with `rate-mirrors` (or `reflector`). A new list replaces the old one only when it has enough
mirrors, every mirror is HTTPS and one of the first three really serves the database; the last three lists are kept (`restore`).

`sunshine-mirrors status | refresh [arch|chaotic|all] | restore [arch|chaotic]`; weekly `sunshine-mirrors.timer` (not enabled by itself).

Replaces the mirror step of the updater. The "enough mirrors" rule follows another distro Update; the idea of a mirror tool with checks follows
EndeavourOS's rankmirrors. The code is new. Tests: `tests/run.sh`.
