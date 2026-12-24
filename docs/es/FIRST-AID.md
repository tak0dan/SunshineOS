[English](../FIRST-AID.md) · [Українська](../FIRST-AID.uk.md) · Español · [Français](../fr/FIRST-AID.md)

# Algo va mal. ¿Qué hago?

Todos los comandos de abajo existen en Sunshine OS y se ejecutaron en una máquina virtual. Empieza por arriba y detente cuando el problema desaparezca.

| Situación | Haz esto |
|---|---|
| **El equipo no arranca** (pantalla negra, error de GRUB, "no initramfs") | Arranca la memoria USB de Sunshine OS y elige "sesión live". Abre la ventana Welcome y pulsa **Repair an installed system** (o ejecuta `sudo sunshine-rescue repair`). Encuentra tu sistema, comprueba el disco, reconstruye los archivos del kernel y el menú de arranque, y guarda un registro en `/var/log/sunshine/` de tu sistema. Reinicia sin la memoria USB. |
| **Pantalla negra justo después del logotipo** | En el menú de arranque elige **gráficos seguros (nomodeset)**. Luego ejecuta `sudo sunshine-drivers detect`; si tienes NVIDIA: `sudo sunshine-drivers install`. |
| **Olvidé mi contraseña** | Sesión live: `sudo sunshine-rescue passwd TUNOMBRE`. |
| **Una actualización rompió algo** | En el menú de arranque elige un punto de restauración (sistemas btrfs), o ejecuta `sunshine-snapshot list` y restaura. Después `sudo sunshine-doctor --fix`. |
| **La actualización se detiene con errores de claves o de la base de datos** | `sudo sunshine-fix-pacman`, y luego `sunshine-update` otra vez. |
| **El escritorio se ve mal** (faltan iconos, no hay panel, colores incorrectos) | `sunshine-reset-plasma` (antes se guardan tus ajustes; `--undo` los recupera). |
| **Sin sonido / sin red / sin imagen en el segundo monitor / gráficos lentos / disco lleno** | `sunshine-fix audio`, `sunshine-fix network`, `sunshine-fix display`, `sunshine-fix gpu`, `sunshine-fix storage` (o `sunshine-fix all`). |
| **No sé qué falla** | `sudo sunshine-doctor` (comprobación de solo lectura) y `sunshine-support` (crea un informe sin tus datos personales, para enviarlo a quien te ayude). |
| **Arranca un kernel equivocado / quiero otro kernel** | `sudo sunshine-kernel list`, `sudo sunshine-kernel install linux-lts`, `sudo sunshine-kernel default linux-lts`. |
| **Los juegos van mal** | `sudo sunshine-gaming install`, `sudo sunshine-performance on`; en las opciones de lanzamiento de Steam: `sunshine-game-run %command%`. |
| **Quiero otro escritorio** | `sudo sunshine-desktops list`, `sudo sunshine-desktops install gnome`; elígelo en la pantalla de inicio de sesión. |
| **Quiero proteger mis archivos** | `sunshine-backup init /ruta/a/la/carpeta-de-copias`, luego `sunshine-backup run`; `sunshine-backup schedule on` para una copia diaria. |
| **Liberar el 1,1 GB de la imagen de rescate en disco** ("SunshineOS Live Rescue" en el menú de arranque; solo las instalaciones antiguas la tienen, las actualizaciones la conservan) | `sudo sunshine-rescue-boot remove` elimina la imagen y sus entradas de arranque; no vuelven. Úsalo en lugar de borrar el archivo a mano, que deja una entrada de arranque que no puede iniciar. |

## Conviene saber
- `sudo sunshine-doctor --fix` crea primero un punto de restauración (btrfs), repara solo lo que es seguro y nunca elimina tus archivos.
- Las herramientas se actualizan solas: `sunshine-update` descarga primero las herramientas firmadas más recientes. `sudo sunshine-toolsync status` muestra la versión, `rollback` deshace la última actualización de herramientas.
- El cortafuegos está activado (conexiones entrantes denegadas, KDE Connect y el descubrimiento permitidos). Abre un puerto con `sudo ufw allow PUERTO`; desactívalo para siempre con `sudo touch /etc/sunshine/no-firewall`.
- Una reparación que no puede hacerse con seguridad se detiene y lo dice; nunca adivina una partición ni sobrescribe `fstab` a ciegas.
