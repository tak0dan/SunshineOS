# Installing pure TempleOS in the test VM

`python3 temple/fetch.py templeos`, then `python3 temple/vm.py start --cd out/temple-sources/templeos.iso` (PC machine, IDE, 2 GB disk, no network).
Screenshots: `python3 temple/vm.py shot FILE.png`.

| Prompt | Answer | `vm.py` |
|---|---|---|
| Install onto hard drive? | yes | `key y` |
| Installing inside QEMU or another VM? | yes | `key y` |
| Press a key (after "normal to freeze") | any | `key spc` |
| Reboot Now? (about 4 minutes later) | yes | `key y` |
| Boot loader: Selection | 1 (drive C) | `key 1` |
| Take Tour? (first boot takes about 3 minutes) | no | `key n` |

The installer makes drive C (primary) and drive D (spare copy). The clean result is kept as `~/.cache/temple-vm/clean.qcow2`.
