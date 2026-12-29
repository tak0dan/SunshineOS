# Sunshine OS Sangvinius

Sangvinius is a child Sun of Ferruginea: everything Ferruginea has (the Sol system, the Rust tools, their package source), and then the Sunshine tools in
Blood wherever a Blood version exists. Its flavor file puts `sunshine-sangvine` first, then `sunshine-ferum`, then `sunshine`.

This package carries the edition identity and the tool chain drop-in `/etc/sunshine/ports.chain.d/50-blood.chain` (`blood rust`): the shim of
`sunshine-rust-switch` then runs the Blood version of a tool first, the Rust one when the Blood one is missing or cannot start (exit 126/127), and the shell original
last. Root, boot and pacman-hook paths always use the originals. `sunshine-rust-switch off` brings the originals back at once; removing this package restores the Ferruginea chain.

The Blood tools are in `sunshine-<tool>-blood`, the artwork in `sunshine-art-sangvinius`. Alpha: Blood is pre-alpha (0.0.26), and the `sunshine-sangvine`
repository is not published yet. See docs/SANGVINIUS.md and docs/PORTS.md.
