[English](README.md) | [Українська](README.uk.md) | [Español](README.es.md) | [Français](README.fr.md)

# sunshine-tools

Las herramientas de [Sunshine OS](https://github.com/tak0dan/SunshineOS), dispuestas exactamente como se instalan (`usr/local/bin/...`).
Todo sistema Sunshine OS las descarga con `sunshine-toolsync`, que `sunshine-update` ejecuta primero: una herramienta de reparación corregida hoy funciona en
todos los sistemas instalados mañana, sin una ISO nueva y sin esperar a un paquete.

| Herramienta | Qué hace |
|------|--------------|
| `sunshine-update` | actualiza el sistema, el AUR, Flatpak (y Nix en Sirius); clasifica espejos; primero descarga las herramientas más recientes |
| `sunshine-doctor` | comprueba identidad, gestor de paquetes, arranque, disco, servicios, instantáneas; `--fix` repara lo seguro; `--json` lista cada hallazgo con una gravedad (critical/high/low/info, sunshine-health integrado); `--before-update` es lo que el actualizador ejecuta primero (código 3 solo con critical) |
| `sunshine-rescue` | desde la **sesión en vivo**: encuentra el sistema instalado (LUKS, btrfs `@`), lo monta y repara la base de datos de paquetes, kernel, initramfs, GRUB, fstab; restablece contraseñas; fsck; chroot |
| `sunshine-fix-pacman` | repara pacman: bloqueos, llavero de claves, espejos, bases de datos, el ayudante del AUR |
| `sunshine-fix` | un área cada vez (`network audio display gpu storage`) y preajustes de reparación (`keyring reset-audio reinstall-native fullfix reset-snapper`): cada uno imprime su plan y necesita `--yes` o un sí escrito; `reset-snapper` necesita su propia palabra |
| `sunshine-interventions` | correcciones previas a la actualización para fallos conocidos; los archivos llegan con la publicación firmada de herramientas, se ejecutan una vez tras un punto de restauración, solo cuando el manifiesto firmado los lista (`run`, `list`, `--dry-run`); formato en `usr/share/sunshine/interventions.d/README` |
| `sunshine-conflicts` | anticipa los conflictos de `pacman -Su` y responde solo a los pares del `pacman-replaces.tsv` firmado (`--ask 4`); un par desconocido nunca se responde |
| `sunshine-support` | el informe de soporte con datos ocultos; `--forum` imprime un bloque ```, `--upload` lo envía a `support_paste_url` (https, ninguno por defecto) tras una vista previa y un sí escrito |
| `sunshine-downgrade` | vuelve a una versión anterior de un paquete: primero la caché, luego el Arch Linux Archive (firma comprobada), antes un punto de restauración |
| `sunshine-boot-repair` | reparación de GRUB e initramfs en el sistema en ejecución |
| `sunshine-kernel` | varios kernels en paralelo (linux, lts, zen, hardened, CachyOS ...), entrada predeterminada, eliminación |
| `sunshine-performance` | un interruptor para zram, sysctl, planificadores de E/S, earlyoom, ananicy, TRIM, journal; `bench` muestra las cifras |
| `sunshine-gaming` | pila gráfica para la GPU detectada, Steam, Proton, Lutris, Gamemode, MangoHud, Gamescope, ajustes |
| `sunshine-desktops` | instala KDE, GNOME, Xfce, Cinnamon, MATE, Budgie, LXQt, COSMIC, i3, Sway, Hyprland, niri, Openbox, Qtile, bspwm, Awesome junto a Plasma |
| `sunshine-sddm-theme` | selecciona el tema de inicio de sesión Sunshine de SDDM en un drop-in, deja en paz el inicio automático y las sesiones, `undo` restaura el anterior |
| `sunshine-welcome`, `sunshine-apps` | puntos de entrada gráficos |

Los puntos de restauración (`sunshine-snapshot`) y la caja de herramientas (`sunshine-toolbox`) son paquetes aparte en `[sunshine]`, no archivos de este repositorio.
Este repositorio se genera: cambia este texto en `docs/TOOLS-README.md` del repositorio de Sunshine OS.

## Cómo funciona una publicación

`tools/publish-tools.sh` en el repositorio de Sunshine OS reúne los archivos, escribe `manifest.json` (versión + SHA-256 y modo de cada archivo)
y firma el manifiesto y el archivo comprimido (`--build`, con el directorio de claves como parámetro); `--publish` sustituye los recursos de la publicación
`tools-2026d`. `sunshine-toolsync update` descarga el manifiesto, verifica la firma con `repo-keys` frente a las claves en las que este sistema confía
ahora (pines del paquete `sunshine-keyring` y declaraciones de clave aceptadas) e instala un archivo
solo si su SHA-256 coincide con el manifiesto firmado **y** su ruta es una de las rutas de Sunshine. Los archivos cambiados se respaldan
(`/var/lib/sunshine/tools-backup`) para que `sunshine-toolsync rollback` restaure los anteriores.

Convertir cualquier sistema Arch: añade el repositorio `[sunshine]` de [sunshineos-repo](https://github.com/tak0dan/sunshineos-repo), instala `sunshine-base`
(o ejecuta `sunshine-converge`), y luego `sunshine-update` mantiene las herramientas al día.

`sunshine-converge --convert` también selecciona el tema de inicio de sesión Sunshine de SDDM, en un drop-in bajo `/etc/sddm.conf.d/` que contiene solo
`[Theme] Current=sunshine`. El inicio de sesión automático, el directorio de sesiones y cualquier otro ajuste de inicio de sesión se dejan intactos. Si se había elegido otro tema,
su archivo se copia primero a `<file>.pre-sunshine`. Deshaz el cambio con `sudo sunshine-sddm-theme undo` (o elimina
`/etc/sddm.conf.d/zz-sunshine-theme.conf`); el tema anterior vuelve con la copia de respaldo.

La publicación anterior `tools` se queda como está, para los sistemas que aún confían en la clave anterior; pasan a la nueva mediante una actualización de paquete.

## Licencia

Código: GPL-3.0-or-later ([texto](https://github.com/tak0dan/SunshineOS/blob/main/LICENSE)). El material de terceros conserva sus propios avisos.

## Informes de trabajo

Cada acción sobre estas herramientas se registra en [WORK_REPORTS.md](https://github.com/tak0dan/SunshineOS/blob/main/docs/WORK_REPORTS.md), y allí se escriben los informes nuevos.
Cada informe es una cabecera `[Device]-[git local name]-[email]-[user]-[date]-[task]-[commit message]:` seguida de una descripción detallada, pruebas, resultados, dependencias, siguientes pasos (si los hay) y notas adicionales.
