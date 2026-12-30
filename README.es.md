🌐 **[tak0dan.github.io/sunshineos-site](https://tak0dan.github.io/sunshineos-site/)** &nbsp;·&nbsp; [English](README.md) &nbsp;·&nbsp; [Українська](README.uk.md) &nbsp;·&nbsp; Español &nbsp;·&nbsp; [Français](README.fr.md)

<div align="center">

<img src="docs/img/logo.png" width="128" alt="Sunshine OS logo">

# Sunshine OS

**Un escritorio hermoso. Un sistema hecho para funcionar.**

*Hermoso por fuera. Cuidadosamente diseñado por dentro.*

<a href="https://tak0dan.github.io/sunshineos-site/?download=1#install"><img src="docs/img/btn-download.svg" alt="Download Sunshine OS" height="56"></a>&nbsp;&nbsp;<a href="https://tak0dan.github.io/sunshineos-site/"><img src="docs/img/btn-site.svg" alt="Open the website" height="56"></a>

<sub>El botón de descarga pide al sitio web que inicie la descarga: tu navegador guarda el archivo y te quedas en la página.</sub>

<br>

![Arch Linux](https://img.shields.io/badge/base-Arch%20Linux-ffb12e?style=flat-square&labelColor=151024)
![x86_64](https://img.shields.io/badge/arch-x86__64-ff8a3a?style=flat-square&labelColor=151024)
![UEFI + BIOS](https://img.shields.io/badge/boot-UEFI%20%2B%20BIOS-d9531e?style=flat-square&labelColor=151024)
![Hyprland](https://img.shields.io/badge/desktop-Hyprland%20%2B%20Plasma-ffd25c?style=flat-square&labelColor=151024)
![btrfs](https://img.shields.io/badge/snapshots-btrfs%20%2B%20snapper-ffb12e?style=flat-square&labelColor=151024)
[![Release](https://img.shields.io/github/v/release/tak0dan/SunshineOS?filter=v13*&style=flat-square&labelColor=151024&color=ff8a3a)](https://github.com/tak0dan/SunshineOS/releases)

<img src="docs/img/palette.svg" width="720" alt="">

</div>

![Sunshine OS home page](docs/screenshots/hero.png)

<p align="center">
<a href="#qué-es">Qué es</a> ·
<a href="#instalar">Instalar</a> ·
<a href="#sunshine-os-en-wsl">WSL</a> ·
<a href="#qué-incluye">Qué incluye</a> ·
<a href="#cómo-funciona-el-instalador">Instalador</a> ·
<a href="#las-herramientas-de-sunshine">Herramientas</a> ·
<a href="#compílalo-tú-mismo">Compilar</a> ·
<a href="#publicación">Publicación</a> ·
<a href="#mapa-del-proyecto">Mapa del proyecto</a> ·
<a href="#estructura-del-repositorio">Estructura</a> ·
<a href="#stay-with-ukraine">Ucrania</a>
</p>

---

## Qué es

Sunshine OS combina la libertad y la frescura de Arch Linux con la comodidad de un escritorio cuidadosamente configurado. Obtienes los paquetes más recientes, una tienda de software unificada, un escritorio Hyprland intuitivo y un conjunto completo de herramientas de mantenimiento y recuperación del sistema. Desde la gestión gráfica de aplicaciones hasta las instantáneas de Btrfs y las utilidades de reparación, todo está pensado para que el uso diario del equipo sea agradable y fiable. Su instalador también ofrece **Suns** con un propósito concreto: Sol para el uso diario, Sirius con configuración declarativa de Nix, Betelgeuse con un sistema al estilo SteamOS, Capella para desarrollo, Polaris para un XFCE centrado en la privacidad, Canopus para quienes desarrollan SunshineOS, Eirwen como sistema principal NixOS con un manifiesto de configuración gráfico, y Eliz(Y3l4Z-4V3T4), una Sun para el uso diario con reparación guiada. Betelgeuse puede adaptarse con **Moons** opcionales para trabajo (Luna), juegos (Io), desarrollo (Titan), creación de contenido (Europa), estudio (Ganymede), multimedia (Triton) o laboratorio doméstico y nube (Antares).

Es una **distribución independiente basada en Arch**, no una reedición de la ISO de otra persona: la imagen live es un perfil de [archiso](https://wiki.archlinux.org/title/Archiso) guardado en este repositorio, ensamblado dentro de un contenedor para que la compilación nunca toque el equipo anfitrión, e instalada con [Calamares](https://calamares.io/). Por debajo es Arch puro, así que `pacman`, el AUR y la Arch Wiki se aplican tal cual.

> **Hermoso por fuera. Cuidadosamente diseñado por dentro.**

## Mapa del proyecto

Este repositorio es el centro de SunshineOS. La tienda, el motor UNI, los paquetes del sistema, el sitio web y los recursos compartidos tienen sus propios repositorios de código y ciclos de publicación. Sus funciones y dependencias se listan en el [mapa del proyecto SunshineOS](PROJECT_MAP.md); las pruebas y los informes entre repositorios están en [SunshineOS_Development-Testing](https://github.com/tak0dan/SunshineOS_Development-Testing).

![Introduction](docs/screenshots/intro.png)

## Instalar

Escribe la ISO en una memoria USB y arranca desde ella. Nada de tu equipo cambia hasta que pulses **Install**.

1. **Descarga la ISO** con el botón de arriba, o desde la [página de versiones](https://github.com/tak0dan/SunshineOS/releases) (la entrada `Sunshine OS` más reciente; allí también se listan las versiones de temas). La versión estándar actual es la 13.4.8.1.19 (Zstd 15). Performance (Zstd 11) es una alternativa; Alpha (Zstd 1, canal Testing, para pruebas) está publicada; Compact (Zstd 22) también está publicada. Los archivos divididos de la versión pueden reensamblarse y comprobarse con SHA-256 mediante el descargador integrado del sitio web.
2. **Verifícala** (opcional, recomendado): compara el SHA-256 que muestra el sitio web, o el del archivo `.sha256` de la versión.
3. **Escríbela en una memoria USB.** Sirve cualquier herramienta. En Linux, con `dd`:
   ```sh
   cd ~/Downloads
   sudo dd if=SunshineOS_<version>_Release_<date>.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```
4. **Arráncala** (UEFI o BIOS heredado). La sesión live inicia en KDE Plasma y la ventana de **Welcome** se abre sola.
5. **Elige "Install Sunshine OS"** (40 GB es un punto de partida práctico; las Suns y Moons seleccionadas pueden necesitar más), elige **btrfs** para tener puntos de restauración y, si quieres, marca el cifrado de todo el sistema. Hyprland se instala como un paso aparte con los paquetes de la imagen, así que funciona también sin red; con red, ese paso añade además las versiones actuales y lo que falte en la imagen.

Tras la instalación, elige **Restore visuals** en Sunshine Welcome para aplicar el tema y los ajustes de escritorio actuales, o ejecuta `sunshine-restore-visuals`. También funciona sin conexión con los elementos visuales ya instalados.

![Install section of the website](docs/screenshots/install.png)

| | |
| --- | --- |
| Modos de arranque | UEFI (GRUB) y BIOS heredado (syslinux) |
| Sistemas de archivos | Se ofrecen ext4, btrfs (con instantáneas) y xfs; **btrfs** viene preseleccionado (los puntos de restauración lo necesitan); ext4 y xfs siguen disponibles |
| Cifrado | LUKS, una sola petición de contraseña, que hace GRUB |
| Instaladores | Calamares (gráfico) y un instalador de texto |
| Actualización | Cuando se encuentra un Sunshine OS instalado, el instalador gráfico añade una página **Upgrade** (`sunshine-upgrade`) |

### Qué esperar de esta versión

**Tamaño de la descarga.** Las imágenes 13.4.8.1.19 publicadas (2026-12-25) pesan 8,32 GB (Standard, Zstd 15), 8,36 GB (Performance, Zstd 11) y 7,86 GB (Compact, Zstd 22); la Alpha (Testing, Zstd 1) pesa 9,41 GB. Incluyen los paquetes que cada Sun de Arch necesita para instalarse sin conexión, por eso pesan casi el doble que la 13.4.8.1.18 (3,88 GB Standard, 3,68 GB Compact, 3,89 GB Performance, 4,36 GB Alpha, publicadas el 2026-12-23). **Una memoria USB de 8 GB no basta: usa una de 16 GB o más.**

**Instalación en línea y sin conexión.** El perfil de la próxima ISO incluye SunshineOS y las herramientas Sun, XFCE mínimo, KDE e Hyprland completos, Firefox, Kate, Dolphin, Okular y Tor Browser. Las aplicaciones y escritorios opcionales están en `profile/airootfs/usr/share/sunshine/offline-payload.txt`; Calamares instala lo seleccionado cuando hay conexión y `sunshine-apps first-update` aplica la selección sin conexión.

**Los cuatro perfiles de compresión de la ISO** (tamaños de la 13.4.8.1.19 tal como se publicaron; Compact también está publicada. Los tiempos de compilación son valores "aproximados" de una simulación de `tools/mkiso-profiles.sh` con el contenido más pequeño de la 13.4.8.1.18, guardada en `tools/release-budget.json`; los reales son mayores y no se midieron):

| Perfil | Compresión | Tamaño de la ISO | Tiempo de compilación (simulación) | Uso |
| --- | --- | --- | --- | --- |
| Standard | Zstd 15 | 8,32 GB (7,75 GiB) | unos 4 min | la descarga predeterminada |
| Compact | Zstd 22 | 7,86 GB | unos 11 min | el archivo más pequeño, el más lento de compilar |
| Performance | Zstd 11 | 8,36 GB (7,78 GiB) | unos 2 min | más barato de descomprimir; no es más pequeño que Standard |
| Alpha | Zstd 1 | 9,41 GB (8,77 GiB), canal Testing | unos 4 min | para pruebas; el más grande |

**Secure Boot aún no es compatible.** Los archivos de arranque no están firmados. Desactiva Secure Boot en los ajustes del firmware antes de instalar, o el sistema instalado no arrancará. El instalador ofrece **solo GRUB** (sin systemd-boot, Limine ni rEFInd). Después de instalar, `sunshine-secureboot setup` puede firmar GRUB y los kernels con tus propias claves (sbctl); es una vista previa probada solo en máquinas virtuales.

**Estado de preparación de las Suns.** La etiqueta es la que aparece en el Starmap. La evidencia es lo que realmente se ejecutó, solo en máquinas virtuales (sin hardware real):

| Sun | Etiqueta | Qué se ejecutó |
| --- | --- | --- |
| Sol | stable | instalador de texto: 27 instalaciones y 17 rechazos esperados superados en la imagen del 2026-12-16; las rondas de pruebas de estrés de Calamares siguieron encontrando defectos medios cada vez; un caso de la matriz más nueva, que además arranca el sistema instalado, superado (UEFI, btrfs, cifrado); en la compilación 13.4.8.1.19 publicada (main d3747da2), 3 casos con arranque del sistema instalado superados (UEFI, btrfs, sin cifrado y con cifrado; BIOS, btrfs) |
| Betelgeuse, Capella, Polaris, Canopus, Eliz | beta | instalador de texto: entre 15 y 22 instalaciones superadas por cada una en la imagen del 2026-12-16 (los sistemas instalados no se arrancaron en esa matriz); Betelgeuse con las siete Moons también arrancó una vez en modo BIOS; en la compilación 13.4.8.1.19 publicada (main d3747da2) se superaron Betelgeuse y Eliz (UEFI, btrfs, sistema instalado arrancado); Polaris (BIOS, ext4) no lo superó: falló dos veces y dio error en un reintento, el invitado nunca respondió por SSH y no se ha hallado la causa |
| Sirius | alpha | un caso de la matriz más nueva superado, instalación y actualización (s2-08c, UEFI, btrfs, en línea); las ejecuciones anteriores suntest-03 fallaron o dieron error |
| Eirwen | beta | no está en la matriz; instalación en VM, BIOS+UEFI en un solo disco, reconstrucción y reversión superadas (research/510); el flujo gráfico de Calamares no está probado |
| Priorus | stable en el archivo de la Sun, sin pruebas de instalación para 13.4.8.1.19; solo en línea | instalación con Calamares sobre la base Arch superada en una VM (UEFI, ext4; imagen del 2026-12-23), luego `-S` de programas de Python/Meson y autotools (irssi, lynx), `-R`, `-Syu` y `sunshine-portage check`, todo correcto con `pacman -Qkk` sin cambios; btrfs y el cifrado no se ejecutaron, y el árbol de Gentoo es más nuevo que la cadena de herramientas de Arch, por lo que algunos paquetes aún pueden fallar al compilar (fallan sin cambiar el sistema) |
| Midra | beta, solo en línea, seleccionable | el sistema instalado arranca hasta el inicio de sesión de Plasma en una VM (QEMU); la instalación desde la ISO con Calamares y GRUB aún se está verificando; medido: unos 3 GB de descargas, de 30 a 60 minutos, 9 GB en disco |
| Asmodeus | beta, solo en línea | el camino de instalación de Temple (mismos scripts, imagen de disco y lanzador propios) con identidad carmesí y púrpura; pruebas de scripts con simulaciones superadas; no se ha ejecutado ninguna instalación en VM. CursedC (GPL-3.0) es un prototipo sin versión publicada, así que no se distribuye y ningún componente se recompila aún: funciona el sistema Temple |
| Ferruginea | alfa, solo en línea | la base de Sol con un orden de paquetes que pone primero las herramientas en Rust de `sunshine-ferum` (`repo_order`); la fuente de paquetes de Rust `sunshine-ferum` está publicada (versión `repo-ferum-2026d`, firmada), con su propio arte de óxido y hierro (rojo, naranja oxidado, naranja, gris, óxido). Solo ficha, arte, pruebas y casos de la matriz del instalador: no se ha ejecutado ninguna instalación ni probado en hardware real |
| Sangvinius | alfa, solo en línea | Sol hijo de Ferruginea: todo lo suyo y además las herramientas de Sunshine en Blood (comprobación del reloj, conflictos, espacio de actualización, estilo del prompt) delante de las de Rust; orden de paquetes `sunshine-sangvine`, `sunshine-ferum`, `sunshine`; orden de herramientas Blood, Rust, original, y las rutas de root, arranque y hooks usan siempre los originales. Blood es pre-alfa (0.0.26) y su fuente de paquetes `sunshine-sangvine` está publicada (versión `repo-sangvine-2026d`, firmada), con su propio arte en rojo, terciopelo y negro. Solo ficha, arte, pruebas y casos de la matriz del instalador: no se ha ejecutado ninguna instalación ni probado en hardware real |

La matriz más nueva (instalador de texto y luego arranque del sistema instalado) se describe más abajo en **Límites conocidos**; todavía no existe una matriz real de pruebas con clics en Calamares. Trata todo lo que no sea Sol y Priorus como software en pruebas.

**Pruebas de instalación y actualización en la imagen Compact 13.4.8.1.19.** Solo máquinas virtuales (QEMU, 3 GB, 2 vCPU), instalador de texto, luego arranque del sistema instalado y una actualización; nada se probó en hardware real. Esto es lo que consta en el registro de pruebas en VM, nada más:

| Sun | Caso | Instalación | Actualización |
| --- | --- | --- | --- |
| Sol | BIOS, ext4 (antes: UEFI, btrfs, con y sin cifrado) | correcta | correcta |
| Canopus | UEFI, btrfs | correcta | correcta |
| Sirius | UEFI, btrfs | correcta | correcta |
| Priorus | UEFI, btrfs | correcta | correcta |
| Eliz | BIOS, ext4 | correcta | la herramienta de actualización terminó con 0 y las versiones eran las correctas, pero el arnés de pruebas informó un fallo (falso positivo del arnés, corregido); una actualización con `pacman` directo fue correcta |
| Capella | UEFI, btrfs | correcta | igual que Eliz |
| Polaris | BIOS, ext4 (dos veces); UEFI, btrfs | correcta (3 instalaciones) | se encontró y corrigió un conflicto real de archivos; una actualización en BIOS falló dentro del tiempo de inicio de sesión del arnés; una actualización con `pacman` directo fue correcta |
| Betelgeuse | un caso | falló: un servicio del primer arranque bloqueó el arranque (corregido); la repetición está pendiente | no se ejecutó |
| Ferruginea, Sangvinius | aún sin probar en una VM | - | - |

Midra, Temple, Eirwen y Asmodeus no formaron parte de esta ronda. Trata todo Sun salvo Sol y Priorus como software de prueba. La próxima versión, 13.4.8.1.20, está por llegar: aún no está compilada ni publicada.

<p align="center"><img src="docs/screenshots/grub-menu-uefi.png" width="420" alt="Menú GRUB del medio en vivo (UEFI)"> <img src="docs/screenshots/compose-4-review.png" width="420" alt="Compose: revisión"></p>
<p align="center"><img src="docs/screenshots/compose-1-sources.png" width="280" alt=""> <img src="docs/screenshots/compose-2-identity.png" width="280" alt=""> <img src="docs/screenshots/compose-3-visuals.png" width="280" alt=""></p>

*El menú GRUB del medio en vivo (UEFI) y la ventana Compose de `sunshine-migration` (de Sol a un Sun propio: fuentes, identidad, apariencia, revisión).*

Sunshine OS usa solo systemd; mira [por qué](docs/SYSTEMD-ONLY.md).

**Límites conocidos.**

- Solo **Sol** y **Priorus** son `stable` en los archivos de la Starmap; para Priorus aún no hay pruebas de instalación con la ISO 13.4.8.1.19 (`docs/STABLE-CRITERIA.md`); cualquier otra Sun es `beta` o `alpha`, como en la tabla de arriba. **Eirwen** es beta y no está en la matriz de instalación, **Midra** es beta y solo en línea (su instalación desde la ISO aún se está verificando), y **Temple** (una conversión de TempleOS, seleccionable en el Starmap) es beta: su gestor de ventanas en mosaico aún no mueve ni oculta ventanas, no se probó en hardware real y el TOOM incluido permanece desactivado.
- La matriz de instalación está incompleta. Planifica 300 casos para las ocho Suns de Arch (`test/install-matrix.jsonl`); en la candidata del 2026-12-23 solo terminaron 3 instalaciones (Sol, Sirius, Betelgeuse) y 2 rechazos esperados, el resto se ejecutó solo en la imagen anterior, ya reemplazada, y los fallos vistos allí se atribuyeron al arnés de pruebas. La compilación 13.4.8.1.19 publicada (main d3747da2, 2026-12-25) tiene estos resultados: Sol (UEFI, btrfs), Sol con cifrado, Sol (BIOS, btrfs), Betelgeuse y Eliz (UEFI, btrfs) superados, cada uno con el sistema instalado arrancado (instalaciones sin conexión, QEMU); Polaris (BIOS, ext4) no lo superó (falló dos veces y dio error en un reintento; el invitado nunca respondió por SSH, causa no hallada). Sin ejecutar o sin superar: Capella, Canopus, Sirius, Priorus, Polaris; instalaciones en línea; ext4 (salvo el caso fallido de Polaris). No existe una matriz con hardware real ni con clics en Calamares.
- **Hyprland en equipos con poca memoria no se ha medido.** La sesión instalada de Hyprland con 2, 3 y 4 GiB de RAM no se arrancó en las pruebas; el modo de bajas prestaciones del repositorio tiene pruebas unitarias pero no se midió en una VM (`research/670-hypr-lowram.md`), y la ISO live no tiene Hyprland (inicia Plasma).
- Secure Boot no es compatible, WSL no está probado y el benchmark de arriba es una sola ejecución en QEMU por distribución.

### Medido frente a otras distribuciones

Una ejecución de benchmark por ISO en una VM QEMU (4 vCPU, 4 GB de RAM, KVM, gráficos 2D simples, sin aceleración por GPU), 2026-12-23, la candidata de Sunshine OS (Sol, Plasma) frente a las ISO oficiales más recientes de otras cuatro distribuciones. **Una ejecución cada una: no hay datos de varianza**, y los arranques en frío y en caliente de EndeavourOS diferían en más de 50 s, así que lee las cifras como órdenes de magnitud, no como valores exactos. No se midió el tiempo de instalación y no se ejecutó nada en hardware real. Datos completos: `research/695-benchmark.md`.

| | Sunshine OS (RC) | EndeavourOS | CachyOS | Garuda | Artix (Plasma, OpenRC) |
| --- | --- | --- | --- | --- | --- |
| Llega al escritorio (desde el inicio de QEMU) | **unos 24 s** | unos 96 s (en caliente) | unos 90 s | unos 90 s | unos 30 s (20 s tras elegir la entrada del menú) |
| RAM en reposo | 1271 MB | 1155 MB | 1045 MB | 1330 MB | 1265 MB |
| Tamaño de la ISO | 3,88 GB | 3,90 GB | 3,23 GB | 3,56 GB | 2,47 GB |
| Elección de gestor de arranque en el instalador | solo GRUB | systemd-boot, GRUB, ninguno | Limine, GRUB, rEFInd, systemd-boot | solo GRUB | solo GRUB |
| Sistemas de archivos en el instalador | ext4, btrfs, xfs | ext4, btrfs | btrfs, xfs, ext4, f2fs, zfs | solo btrfs | ext4 por defecto (lista no abierta) |
| Opción predeterminada en pantalla | ext4 en la imagen medida; btrfs preseleccionado desde entonces (configuración, sin volver a medir) | ext4 | btrfs | btrfs | ext4 |
| Herramientas de rescate, instantáneas y accesibilidad en la imagen live | sí (`sunshine-rescue`, snapper, Timeshift, orca) | sin herramienta de rescate ni de instantáneas | rescate, sin herramienta de instantáneas en live | rescate, instantáneas | solo un ayudante de chroot |
| Init | solo systemd | systemd | systemd | systemd | OpenRC |

Lo que esto respalda, y lo que no:

- **Ventajas:** la imagen live llegó al escritorio Plasma en unos 24 s frente a 90-96 s de EndeavourOS, CachyOS y Garuda (una ejecución cada una); la imagen live incluye más herramientas de recuperación (rescate, instantáneas, accesibilidad, comprobaciones de estado) que EndeavourOS, CachyOS y Artix, y aproximadamente lo mismo que Garuda en instantáneas.
- **Empates:** el tiempo de arranque frente a Artix (dentro del error de medición); el tamaño de la ISO frente a EndeavourOS; la RAM en reposo frente a Garuda y Artix.
- **Pérdidas:** la ISO es mayor que la de CachyOS (+20 %), Garuda (+9 %) y Artix (+57 %); la RAM en reposo es mayor que la de CachyOS (+226 MB) y EndeavourOS (+116 MB); el instalador ofrece un solo gestor de arranque (GRUB) donde EndeavourOS y CachyOS ofrecen varios, no tiene f2fs ni zfs y ofrece menos escritorios que CachyOS (11 frente a 19); la imagen medida mostraba ext4 primero, las compilaciones nuevas preseleccionan btrfs (sin volver a medir).
- **No medido:** el tiempo de instalación, las afirmaciones de rendimiento de CachyOS, el comportamiento en hardware real, el arranque con aceleración por GPU. No se afirma que Sunshine OS sea más rápido en uso, más ligero o mejor en conjunto que ninguna de ellas.

**Instalación de texto desatendida.** `sunshine-install` acepta `SUNSHINE_AUTO=1`, `SUNSHINE_DISK`, `SUNSHINE_USER` y `SUNSHINE_PASS_FILE` (un archivo cuya primera línea es la contraseña); con `SUNSHINE_ENCRYPT=yes` también `SUNSHINE_LUKS_PASS_FILE`. Las contraseñas no se leen de valores de entorno ni de argumentos. Swap en disco: `SUNSHINE_SWAP=swap` (predeterminado) `|hibernate|none` y `SUNSHINE_SWAP_SIZE=ram` (predeterminado) `|2xram`; si el swap no cabe, el instalador se detiene antes de borrar.

El instalador de texto también acepta `SUNSHINE_FLAVOR` y `SUNSHINE_MOONS` separadas por comas; su menú ofrece todas las Suns instalables. La versión actual es la 13.4.8.1.19. Entre las correcciones anteriores de Calamares están quitar los escritorios no seleccionados, reintentar tras un intento fallido y restaurar un paso final que faltaba. Las páginas del instalador se desplazan para mantener **Install** accesible en pantallas pequeñas. La página de resumen muestra las particiones EFI, del sistema y de swap, y explica cuándo el modo BIOS no tiene partición EFI.

Los perfiles, archivos de descarga y sumas de comprobación de la versión actual se listan en la [página de descarga de SunshineOS](https://tak0dan.github.io/sunshineos-site/).

## Sunshine OS en WSL

Sunshine OS también puede ejecutarse como una **distribución WSL 2** con KDE Plasma en una sola ventana WSLg en el escritorio de Windows. El constructor produce un tarball del sistema de archivos raíz (no una ISO), que WSL importa directamente.

> **Estado: sin probar en Windows.** `test/wsl-static.sh` (sintaxis y simulación) se supera. La compilación completa y `wsl --import` no se han repetido desde las correcciones anteriores ([tarea 09](TODO/tasks/09-wsl-docker.md)); el constructor toma el repositorio firmado `[sunshine]` del `pacman.conf` del perfil y sus claves de `sunshine-keyring`.

### Compilar el sistema de archivos raíz

Necesita Docker (el constructor predeterminado), o un equipo Arch ejecutado como root con `arch-install-scripts`, además de acceso a la red y unos GB de espacio libre. La vía Docker no instala nada en el equipo anfitrión.

```sh
./sunshineos-wsl-build.sh --dry-run      # plan and full package list, no root, nothing built
./sunshineos-wsl-build.sh                # -> out/sunshineos.rootfs.tar.zst (+ .sha256 and .packages.txt)
./sunshineos-wsl-build.sh --output /path # write the tarball somewhere else
```

La lista de paquetes se lee de `profile/packages.x86_64`, nunca se copia en el script. El constructor elimina lo que necesita un kernel real, firmware, gestor de arranque, herramientas de disco, radios o el instalador live, añade `sudo`, `dbus`, `plasma-workspace`, `kwin`, `vulkan-dzn` y `weston`, y coloca los archivos exactamente como lo hace `make-iso.sh`: `profile/airootfs`, luego `overlay/system`, `overlay/skel` para el usuario predeterminado y `overlay/sirius` para Sirius. Un `repo/` local creado por `build-aur.sh` se usa automáticamente cuando existe. El repositorio en línea `[sunshine]` siempre se verifica; sus claves vienen del paquete `sunshine-keyring` en `repo/`, o, sin él, de una copia de `sunshine-keyring` indicada en `SUNSHINE_KEYRING_SRC`.

`--packages-from DIR` lee las listas de paquetes de otro directorio (un archivo de lista de paquetes, `packages.x86_64` o `package-list/*.txt`). `SUNSHINE_EDITION=Sirius` construye la edición Sirius. La imagen de Docker y el nivel de zstd pueden cambiarse con `SUNSHINE_WSL_IMAGE` y `SUNSHINE_WSL_ZSTD_LEVEL`.

### Importar en WSL

En PowerShell de Windows, con el tarball en el directorio actual:

```powershell
$dest = "$env:LOCALAPPDATA\SunshineOS"
New-Item -ItemType Directory -Force $dest | Out-Null
wsl --import SunshineOS $dest .\sunshineos.rootfs.tar.zst --version 2
```

Si la versión de WSL instalada no lee tarballs zstd, descomprímelo primero:

```powershell
zstd -d .\sunshineos.rootfs.tar.zst -o .\sunshineos.rootfs.tar
wsl --import SunshineOS $dest .\sunshineos.rootfs.tar --version 2
```

`wsl --import` no tiene experiencia de primer arranque. Ejecuta una vez el script de primer inicio como root; pide un nombre de usuario y una contraseña, crea el uid 1000 y escribe el usuario predeterminado en `/etc/wsl.conf`. La imagen no contiene ningún usuario ni contraseña en ningún sitio.

```powershell
wsl -d SunshineOS -u root -- /usr/local/bin/sunshine-wsl-first-run
wsl --terminate SunshineOS        # so WSL reads the new default user
wsl -d SunshineOS
```

La primera shell de root interactiva también ejecuta la configuración automáticamente cuando no existe ningún usuario. `sudo` pide la contraseña creada aquí. `wsl -d SunshineOS -u root` sigue funcionando después si necesitas root.

### Iniciar Plasma

Dentro de la distribución:

```sh
sunshine-wsl-plasma                       # 1600x900, automatic backend
sunshine-wsl-plasma --size 1920x1080
sunshine-wsl-plasma --backend weston      # software fallback when there is no /dev/dri
sunshine-wsl-plasma --backend plasmashell # last resort: no compositor/window manager
sunshine-wsl-plasma --check               # display, runtime dir, backend, GPU
```

El backend `kwin` predeterminado es exactamente este comando, envuelto en una sesión D-Bus privada:

```sh
dbus-run-session -- kwin_wayland \
  --wayland-display /mnt/wslg/runtime-dir/wayland-0 \
  --socket sunshine-plasma-0 \
  --width 1600 --height 900 \
  --xwayland --no-lockscreen \
  --exit-with-session /usr/local/lib/sunshine/wsl-session
```

El respaldo `plasmashell` es:

```sh
dbus-run-session -- plasmashell --no-respawn
```

**Advertencias**

- Se requiere WSLg: Windows 11, o Windows 10 21H2+ con WSL 2. Ejecuta `wsl --update` y comprueba que `wsl -l -v` indique la versión 2. WSL 1 no tiene WSLg.
- Las aplicaciones gráficas deben estar habilitadas: no pongas `guiApplications=false` en `%UserProfile%\.wslconfig`; tras cambiarlo, ejecuta `wsl --shutdown`.
- El modo anidado de KWin necesita un dispositivo de renderizado de WSLg (`/dev/dri/renderD*`). Sin él, el ayudante elige Weston/pixman automáticamente; si eso falla, prueba `--backend plasmashell`. Este último no tiene gestor de ventanas, así que las ventanas de las aplicaciones se comportan mal.
- Es una sola ventana de Plasma en el escritorio de Windows, no un reemplazo del shell de Windows. Bloquear la sesión de Windows no bloquea Plasma; el ayudante desactiva a propósito la pantalla de bloqueo de Plasma. El portapapeles y el audio los proporciona WSLg.
- Plasma se inicia con `dbus-run-session`, no como unidad de usuario de systemd, así que vive y muere con la ventana. Cierra la sesión desde el menú de Plasma o pulsa Ctrl+C. El registro es `~/.cache/sunshine-wsl-plasma.log`.
- Solo se permite una sesión por usuario (lo impone un archivo de bloqueo). `systemd=true` está establecido en `/etc/wsl.conf` para los servicios del sistema; NetworkManager, systemd-resolved y systemd-networkd están enmascarados porque WSL proporciona la red y `/etc/resolv.conf`.
- El tarball no contiene kernel ni initramfs: WSL usa el kernel de Windows. Vuelve a ejecutar el constructor para actualizarlo; la caché de paquetes se conserva en `cache/pacman`.

## Qué incluye

![What is included](docs/screenshots/features.png)

### De un vistazo

| Capa | Qué entrega Sunshine OS |
| --- | --- |
| Base | Arch Linux, versión continua; repositorios oficiales, AUR y Flathub encima |
| Kernel | `linux` de Arch, `linux-firmware`, `sof-firmware`, microcódigo de AMD e Intel |
| Init | systemd |
| Arranque | GRUB en UEFI y BIOS; medio live mediante GRUB (UEFI) o syslinux (BIOS) |
| Sistemas de archivos | btrfs con `snapper`, `snap-pac`, `grub-btrfs`, `btrfs-assistant`; o ext4 |
| Cifrado | `cryptsetup` / LUKS; el archivo de clave se pone en el initramfs para que GRUB pregunte una sola vez |
| Escritorio | KDE Plasma en la sesión live; Hyprland + Quickshell (`uwsm`, `hypridle`, `hyprlock`) en el sistema instalado; SDDM |
| Gráficos | Wayland, Xwayland, Mesa |
| Audio | PipeWire (compatible con ALSA, PulseAudio y JACK), WirePlumber |
| Red | NetworkManager, iwd, BlueZ, `ufw` |
| Energía y memoria | `power-profiles-daemon`, `zram-generator` |
| Shell | fish con el prompt starship, terminal `foot`, zsh disponible; `btop`, `eza`, `ripgrep` |
| Paquetes | `pacman`, `paru`, Flatpak y Sunshine Store como interfaz única |
| Temas | `matugen` obtiene un esquema de colores del fondo de pantalla y lo aplica al shell, la terminal y las aplicaciones |
| Extras | KDE Connect, mascota Sunshine y toolbox. No está en la ISO: la compatibilidad con AirPods (el icono AirPods de Welcome ofrece instalar `librepods`) |

### Números

| | |
| --- | --- |
| Paquetes en la imagen live | 615 listados en `profile/packages.x86_64` en main, con la carga sin conexión incluida (la imagen 13.4.8.1.18 tenía una lista más corta; las imágenes 13.4.8.1.19 llevan esta); Nix se elimina de las Suns instaladas que no son Nix |
| Paquetes en la carga útil de Hyprland | 113 (`hyprland/packages.txt`), entregados como repositorio sin conexión |
| Comandos y ayudantes de Sunshine | 118 scripts `sunshine-*` en `overlay/system`, `profile/airootfs` y la carga útil de Hyprland, más herramientas empaquetadas por separado |
| Recetas de paquetes locales | 74 `PKGBUILD` en `pkgs/` |
| Imagen | SquashFS; `xz` por defecto, `zstd` con `ZSTD_LEVEL` (las versiones usan 15) |

### El aspecto

Una paleta cálida y oscura por defecto: oro sobre índigo profundo, cinco temas (Sunrise, Noon, Ember, Dusk, Midnight) compartidos por el escritorio y el sitio web.

![Sunshine OS installed desktop with the Gate Dawn wallpaper](docs/screenshots/desktop-gate-dawn.png)

![Themes](docs/screenshots/themes.png)

El tema global de Plasma incluye la animación de bienvenida actual de Sunshine de nueve rayos.

![Sunshine OS Plasma splash preview](docs/previews/sunshine-theme/splash.png)

## Cómo funciona el instalador

El instalador es Calamares con módulos propios de Sunshine. `sunshine-install` copia el sistema live al disco sin conexión; el trabajo adicional lo hacen los pasos `shellprocess` definidos en `profile/airootfs/etc/calamares/`.

```mermaid
flowchart LR
  A[welcome · locale · keyboard] --> B[partition]
  B --> C[users · star map · main desktop · optional DEs/WMs · Apps · database password · summary]
  C --> D[mount · unpackfs · machineid · fstab · luksbootkeyfile]
  D --> E[locale · keyboard · localecfg · location · cleanup]
  E --> F[sunshineapps · hyprland]
  F --> G[netup · packages · netdown · ownbase · flavor]
  G --> H[users · usershell · crypt · snapshots · sources]
  H --> I[networkcfg · hwclock · services-systemd]
  I --> J[initcpio · grubcfg · bootloader]
  J --> K[umount · finished]
```

El Starmap sigue a Users. Las Suns basadas en Arch muestran entonces una elección de escritorio principal, paquetes opcionales de DE/WM adicionales y Apps. Los valores predeterminados de Sun y Moon empiezan seleccionados; los paquetes opcionales pueden quitarse, mientras que las dependencias obligatorias de las aplicaciones quedan bloqueadas. Los escritorios y las aplicaciones seleccionados comparten un único plan de paquetes, y solo el escritorio principal define la sesión predeterminada y el perfil de Sunshine. Polaris empieza con XFCE, el kit de pentesting y la configuración de BlackArch seleccionados. El control deslizante de estabilidad de la versión y el filtro en línea/sin conexión leen `pkgs/sunshine-starmap/install-methods.json`. El catálogo de aplicaciones resuelve paquetes para Arch, NixOS o Gentoo. Las selecciones nativas de Nix de Eirwen se validan antes de particionar y se escriben en su `configuration.nix` simple; El instalador de Midra descarga el stage 3 de Gentoo con firma verificada durante la instalación. Luego el instalador registra las aplicaciones seleccionadas (`sunshineapps`), instala los paquetes de Arch elegidos tomando prestada la red del sistema live (`netup`, `packages`, `netdown`), registra el paquete `sunshine-base` incluido (`ownbase`), aplica la Sun, las Moons y los paquetes de aplicaciones marcados (`flavor`) y mueve los paquetes preinstalados a sus fuentes reales (`sources`; sin conexión esto espera a la primera actualización). Si se marca una aplicación de base de datos, una página pide su contraseña y guarda solo el hash.

| Paso | Qué hace |
| --- | --- |
| `shellprocess@cleanup` | `sunshine-post-install` quita del sistema de destino los ajustes de la sesión live (se ejecuta en el chroot, antes de crear el usuario) |
| `shellprocess@hyprland` | `sunshine-hyprland-install` se ejecuta desde el sistema live (no en el chroot): instala en el destino la carga útil de Hyprland: dotfiles, repositorio de paquetes sin conexión y venv de Python |
| `shellprocess@usershell` | `sunshine-set-shell` da al usuario nuevo fish como shell de inicio de sesión |
| `shellprocess@crypt` | `sunshine-crypt-setup` pone el `/crypto_keyfile.bin` de Calamares en el initramfs para que la contraseña se pida una sola vez, por GRUB |
| `shellprocess@snapshots` | `sunshine-snapshots-setup` crea la configuración de snapper para `/`, los temporizadores de línea de tiempo y limpieza, y una primera instantánea |

## Ediciones, repositorios y el escritorio Plasma

- **Suns y Moons.** El mapa estelar del instalador ("Choose your Sun") ofrece las ediciones: **Sol** (principal), **Sirius** (declarativa: Nix, `sunshine-declare`), **Betelgeuse** (una base al estilo SteamOS con el aspecto Sunshine: `/usr` de solo lectura, reversión por instantáneas, restablecimiento de fábrica, sesión Steam Console), **Capella** (un entorno de desarrollo: `sunshine-dev`), **Polaris** (XFCE con privacidad reforzada, con cortafuegos de denegación por defecto, enrutado por Tor, puentes y un modo laboratorio; XFCE y los paquetes de pentesting/BlackArch empiezan seleccionados y pueden quitarse) y **Canopus** (para quienes construyen Sunshine OS: `sunshine-hack`), **Eirwen** (NixOS como sistema principal, instalado desde un `configuration.nix` simple con canales de Nix) y **Eliz(Y3l4Z-4V3T4)** (un escritorio cotidiano con reparación guiada, recuperación de actualizaciones y soporte de reversión). **Priorus** (stable, solo en línea: Arch por debajo, Portage por encima) y **Midra** (beta, solo en línea: Gentoo desde su stage 3 oficial con KDE Plasma y una interfaz al estilo pacman para Portage) se pueden seleccionar en el Starmap, igual que **Temple**, una conversión de TempleOS en beta. Una Sun puede tener **Moons**, casillas junto a su descripción: Betelgeuse tiene Luna (trabajo), Io (juegos), Titan (desarrollo), Europa (creación de contenido), Ganymede (estudio), Triton (centro multimedia) y Antares (laboratorio doméstico y nube); sirve cualquier combinación. Todas las Suns publicadas se eligen en el Starmap en una única ISO compartida; Eirwen requiere Calamares gráfico para que el instalador pueda aprovisionar NixOS. Sirius y Eirwen descargan Nix solo cuando se seleccionan, y Eirwen obtiene sus ilustraciones fijadas del repositorio de fondos de pantalla publicado. Betelgeuse con las siete Moons se ha instalado en modo BIOS en una VM y ha arrancado. Los flavors son archivos JSON en `pkgs/sunshine-starmap/flavors/`, aplicados con `sunshine-flavor apply SUN --moons a,b`; sus textos traducidos están en `pkgs/sunshine-starmap/flavors/i18n/<idioma>.json` (el inglés es la alternativa); cada Sun y Moon basada en Arch tiene un pequeño paquete exclusivo de Sunshine (`sunshine-edition-*`, `sunshine-moon-*`); Eirwen usa el flujo tradicional de configuración y canales de NixOS. Cada Sun publicada tiene un logotipo PNG transparente (disponible como `fastfetch --logo <sun>`; `--logo SunshineOS` muestra el logotipo ASCII del instalador) y cinco fondos de pantalla. Las Suns de Arch usan `sunshine-art-<sun>`; Eirwen obtiene sus ilustraciones fijadas de [sunshineos-wallpapers](https://github.com/tak0dan/sunshineos-wallpapers) cuando se selecciona. El código fuente de las ilustraciones vive en ese repositorio. El artículo sobre las Suns está en el sitio web. Canopus tiene un espacio de trabajo de compilación: `components.toml` lista las piezas intercambiables (árboles de overlay, catálogo de aplicaciones, `sunshine-base`, `sunshine-update`, `sunshine-store`, Calamares ...), `sunshine-hack component swap` reemplaza una localmente y `sunshine-hack vm` arranca el sistema de archivos descomprimido en QEMU en lugar de una ISO (mira `docs/CANOPUS.md`). Mira `docs/EDITIONS.md`. La versión oficial es la ISO compartida del Starmap, no una ISO distinta para cada Sun. `SUNSHINE_EDITION` es solo para pruebas de desarrollo aisladas.
- **Sistemas nuevos.** Eirwen instala NixOS como sistema principal desde el manifiesto simple `nixos/eirwen/configuration.nix` usando un canal fijado de NixOS; usa un editor gráfico para el manifiesto y tiene su propio logotipo azul-cian y cinco fondos de pantalla. Eliz(Y3l4Z-4V3T4) es una Sun de Plasma basada en Arch, rosa y dorada, creada para que SunshineOS sea fácil de usar, con reparación guiada, puntos de recuperación, soporte de reversión, útiles herramientas de escritorio y software cotidiano variado. Ambas tienen logotipos PNG transparentes distintos y cinco fondos de pantalla. Las pruebas de integración completas con Calamares y la ISO para estas Suns están en curso.
- **Repositorios.** Primero lo upstream: un paquete que existe upstream conserva su nombre upstream; los nombres `sunshine-*` son solo para herramientas propias de Sunshine. `core`, `extra`, `multilib`, `chaotic-aur` y `[sunshine]` están siempre activos, en este orden, y cualquier otro repositorio (Garuda, Athena OS, el tuyo) va **después** de `[sunshine]`, conservando su orden relativo, para que nada allí oculte un paquete oficial; un repositorio ausente se omite, no se añade (los repositorios optimizados de CachyOS, que reemplazan a propósito los de Arch, permanecen arriba). `sunshine-repo` mantiene el orden (una sola implementación, `repo_order.py`: `sunshine-repo order check|fix`); el actualizador, `sunshine-doctor`, el análisis de estado, el instalador y el conversor corrigen primero un orden incorrecto y lo avisan. `sunshine-repos` añade repositorios opcionales a petición (CachyOS, Athena OS, Garuda Linux, SteamOS) con claves de firma fijadas y una reversión si falla la sincronización de la base de datos. `sunshine-update` ordena los espejos con `rate-mirrors`.
- **Familia de repositorios.** La familia de repositorios de Sunshine (`sunshine-repo`, `sunshine-repo-gentoo`, `sunshine-repo-nix`, el canal alfa opcional `sunshine-repo-testing` para todas las bases y los dos miembros opcionales de Arch `sunshine-ferum`, con las herramientas en Rust, y `sunshine-sangvine`, con las de Blood; `ferum` y `sangvine` ya tienen paquetes firmados: `repo-ferum-2026d`, `repo-sangvine-2026d`; el orden de las fuentes depende de cada Sun): [docs/REPOSITORIES.md](docs/REPOSITORIES.md). `sudo sunshine-repo testing enable|disable|status [--dry-run]` activa y desactiva el repositorio alfa `[sunshine-testing]`; está desactivado por defecto.
- **Entradas de compilación.** `sunshine-base` y `sunshine-update` son paquetes de este repositorio (`pkgs/sunshine-base`, `pkgs/sunshine-update`): `tools/stage-base.sh` prepara sus fuentes desde el checkout y la compilación normal de paquetes los construye junto con todo lo demás, en `repo/` (el repositorio `[sunshine]`). Los scripts del conversor que incluyen (`sunshine-converge` y otros) provienen del repositorio `sunshineos-repo`: `SUNSHINE_REPO_SRC` (por defecto `../sunshineos-repo`, si no, se clona en `cache/`). `overlay/system` es la única fuente de las herramientas compartidas: `tools/sync-overlay.sh` la copia en `profile/airootfs/` (la compilación lo hace; ejecútalo antes de las pruebas que leen el perfil).
- **Escritorio.** El menú de inicio es el lanzador de aplicaciones estándar de KDE. La sesión de Plasma usa el tema Sunshine Plasma 4.1.8, un widget de actualización en la barra de tareas, marco de ventana y estilo Kvantum; los sistemas instalados cambian en el siguiente inicio de sesión. Al iniciar sesión, el color del Starmap de la Sun seleccionada se aplica a las aplicaciones GTK, Waybar, los acentos de Plasma y GNOME, los acentos de COSMIC y los bordes de foco de los gestores de ventanas en mosaico compatibles. Sunshine actualiza solo su bloque marcado de configuración del usuario y conserva los demás ajustes. Los logotipos de texto de Fastfetch de Sol/SunshineOS miden 24 columnas de ancho (un 30 % menos); los logotipos de imagen usan 20 columnas conservando su proporción original. Los recursos se publican en [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) con `tools/publish-assets.sh`.
- **Canales de firma (2026).** Las instalaciones nuevas usan `repo-2026d` y `tools-2026d`, firmados por 2026-D (`D529E172B85954614BE625CDA74372511A583EBA`). Su llavero revoca 2026-C (`3C3DAF1291CF343D16E2C11C606C659613D69B87`). El canal anterior `repo-2026c` permanece sin cambios; las instalaciones existentes allí necesitan una migración de confianza aparte porque la contraseña de firma de 2026-C no está disponible: mira [Un sistema instalado que no puede actualizarse](#un-sistema-instalado-que-no-puede-actualizarse).
- **Diseño.** Los colores, la tipografía, los espacios, los radios, las sombras y el movimiento de las aplicaciones nuevas se derivan de fórmulas (rotación de matiz OKLCH, una escala modular, radio anidado = radio exterior − relleno − borde), no se eligen a mano. Las herramientas de cuidado siguen el sistema de diseño v2 ([docs/tools-style.md](docs/tools-style.md)): los tokens los genera `tools/design-tokens.py` y se comprueba su contraste.
- **Interfaz de las herramientas.** Todas las herramientas de shell comparten `usr/local/lib/sunshine/ui.sh` (mensajes amables, gráfico ASCII mientras se ejecuta un paso, el sol braille al terminar con éxito, y las listas de palabras de cada idioma `uk.tsv`, `es.tsv`, `fr.tsv`, `de.tsv` en `usr/share/sunshine/i18n/`); ajustes en `/etc/sunshine/tools.conf` (`language=auto|uk|es|fr|de|en`).

## Las herramientas de Sunshine

¿Algo va mal? Empieza por la [guía de primeros auxilios](docs/es/FIRST-AID.md) ([English](docs/FIRST-AID.md), [українською](docs/FIRST-AID.uk.md), [en français](docs/fr/FIRST-AID.md)).

![System tools](docs/screenshots/tools.png)

| Comando | Propósito |
| --- | --- |
| `sunshine-upgrade` | Actualiza en el sitio un Sunshine OS instalado desde el sistema live, conservando `/home`, los paquetes elegidos y los usuarios |
| `sunshine-preflight`, `sunshine-mirrors`, `sunshine-pacman-guard` | Comprobaciones antes de una actualización, ordenación de espejos con copias de seguridad, comprobaciones de seguridad alrededor de las transacciones de pacman |
| `sunshine-handoff`, `sunshine-evolution` | Mueven los componentes preinstalados a sus fuentes reales; migran un sistema basado en Arch al Sunshine OS actual |
| `sunshine-toolbox`, `sunshine-unison` | Herramientas de mantenimiento en cola; un único conjunto de ajustes para varios escritorios |
| `sunshine-doctor` | Revisión del estado de la identidad, el gestor de paquetes, el escritorio, los archivos de arranque, los servicios y los puntos de restauración. `--fix` repara lo que es seguro reparar y nunca elimina tus paquetes ni archivos; `--quiet` imprime solo los problemas |
| `sunshine-health` | Un informe que lista cada comprobación (70, en las categorías paquetes, repositorios, arranque, almacenamiento, sistema de archivos, memoria, sistema, gráficos, red y Sun) con lo que examina, por qué importa, la evidencia encontrada y el razonamiento; las comprobaciones que no se aplican dicen exactamente por qué (`no NVIDIA GPU detected`). `list`, `run ID`, `explain ID`, `--issues`, `--json`. `--fix` crea un punto de restauración, ejecuta las reparaciones listadas (`--dry-run` muestra los comandos), prueba las reparaciones de cada problema como una escalera ordenada, vuelve a comprobar tras cada escalón, termina con comandos manuales exactos cuando nada funcionó e imprime lo que sigue abierto y por qué. Categoría de sistema de archivos: contadores de dispositivo de Btrfs, scrub, asignación, cuotas, instantáneas; estado de ext4/XFS/FAT; fragmentación con una estimación del riesgo de desfragmentar; SMART/NVMe; errores de E/S en el registro del kernel; comprobaciones sin conexión desde el sistema de rescate (`--deep`). Reescrito desde cero para Sunshine OS (versión 2.1.0, sin código tomado de otra herramienta); GPL-3.0-or-later |
| `suspcheck` | Comprueba los paquetes del AUR antes de compilarlos; se engancha a paru (`PreBuildCommand`) y yay. Usa URLhaus, HaGeZi, Phishing.Database, la lista de paquetes secuestrados de Arch y listas de sanciones; pregunta antes de compilaciones arriesgadas y bloquea las peores. Versión 2.0.0; repositorio `tak0dan/suspcheck` |
| `sunshine-rescue` | Desde la sesión live: encuentra el sistema instalado (LUKS, btrfs `@`, ext4, XFS), lo monta como lo hace fstab y repara la base de datos de paquetes, el kernel, el initramfs, GRUB y fstab; restablecimiento de contraseña, fsck, chroot |
| `sunshine-toolsync` | Descarga las herramientas más recientes de [sunshine-tools](https://github.com/tak0dan/sunshine-tools) (manifiesto firmado, SHA-256 por archivo, reversión); `sunshine-update` lo ejecuta primero |
| `sunshine-kernel` | Varios kernels en paralelo (linux, lts, zen, hardened, CachyOS ...): instalar, quitar, entrada de arranque predeterminada |
| `sunshine-performance` | Un único interruptor para zram, sysctl, planificadores de E/S, earlyoom, ananicy, TRIM, límites del journal; `bench` imprime los números |
| `sunshine-gaming` | Pila gráfica para la GPU detectada, Steam, Proton, Lutris, Gamemode, MangoHud, Gamescope y ajustes |
| `sunshine-drivers` | Detecta el hardware e instala controladores: NVIDIA (módulos abiertos, DKMS para cada kernel, ajustes de Wayland, PRIME), Wi-Fi Broadcom, ayudantes para portátiles, herramientas para invitados |
| `sunshine-desktops` | Instala GNOME, Xfce, Cinnamon, MATE, Budgie, LXQt, COSMIC, i3, Sway, Hyprland, niri, Openbox, Qtile, bspwm o Awesome junto a Plasma |
| `sunshine-snapshot` | Puntos de restauración con un backend por sistema (snapper en btrfs, timeshift en ext4 y otros): listar, crear, eliminar, restaurar |
| `sunshine-boot-repair` | Reconstruye el initramfs, comprueba la imagen del kernel, regenera GRUB y su menú en un sistema instalado |
| `sunshine-fix-pacman` | Elimina bloqueos obsoletos, repara un llavero roto, ordena los espejos, reconstruye bases de datos dañadas, repara el ayudante del AUR; cada paso informa de lo que realmente ocurrió |
| `sunshine-cleanup` | Libera espacio en disco: archivos de paquetes antiguos, paquetes sin usar (pregunta antes), registros antiguos, puntos de restauración antiguos |
| `sunshine-update` | Punto de entrada gráfico de la actualización completa: sistema, AUR, Flatpak, migraciones y revisión de estado. Muestra el logotipo de la Sun en fastfetch estándar y fusiona los archivos de configuración cambiados en nano (o meld/kdiff3) |
| `sunshine-update-notifier`, `sunshine-update-check` | Temporizador de usuario que busca actualizaciones; el estado controla el widget de actualización de la barra de tareas (punto rojo: actualizaciones de paquetes; flecha de descarga: una versión nueva, actualizaciones del repositorio Sunshine o más de 50 paquetes) |
| `sunshine-diagnose` | Diagnóstico completo del sistema escrito en `~/Sunshine-Diagnostics` (se conservan los 20 más recientes), 10 minutos después de cada inicio de sesión gráfico y tras cada actualización |
| `sunshine-restore-visuals` | Descarga los temas y las configuraciones visuales de [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) y los aplica; sin conexión aplica los instalados e indica lo que falta |
| `sunshine-declare` | Solo Sirius: hace que el sistema coincida con `/etc/sunshine/declarative.toml` (paquetes de pacman, paquetes de Nix, servicios) |
| `sunshine-identity` | Mantiene `os-release`, `lsb-release`, `issue` y `motd` como Sunshine OS; un hook de pacman lo ejecuta tras cada actualización de `filesystem` |
| `sunshine-migration` | Mueve un sistema entre Suns (base Arch), construye una Sun propia a partir de complementos o cambia solo el aspecto; un plan que se puede leer antes, un punto de restauración, un diario que sobrevive a una interrupción y deshacer. Repositorio [sunshine-migration](https://github.com/tak0dan/sunshine-migration), notas en [docs/SUNSHINE-MIGRATION.md](docs/SUNSHINE-MIGRATION.md). Parte de `sunshine-base` desde 0.9-108 (antes un paquete en `repo-2026d`/`tools-2026d`, sustituido por base); también construye Suns propios con complementos de varios Suns, con nombre, colores y logotipo propios |
| `sunshine-care-show` | Muestra un flujo de eventos o un resultado como línea de tiempo de primeros auxilios y un resumen (`--report` omite datos personales); `sunshine-health --json \| sunshine-care-show --health` funciona sin el motor y lo dice. Parte de `sunshine-base` desde 0.9-108 (antes un paquete en `repo-2026d`/`tools-2026d`, sustituido por base); también construye Suns propios con complementos de varios Suns, con nombre, colores y logotipo propios |
| `sunshine-info` | Información del sistema para pegar en una solicitud de soporte |
| `sunshine-prompt` | Cambia el estilo del prompt de la terminal (`tokyo` o `pastel`) |
| `sunshine-term`, `sunshine-session` | Terminal con la animación de inicio de Sunshine, luego fastfetch y luego tu shell |
| `sunshine-session-notice` | Si Hyprland no puede iniciar (por ejemplo dentro de VirtualBox), inicia Plasma en su lugar y te dice por qué |

### El marco de cuidado del sistema

Las herramientas de actualización, salud y reparación funcionan como un solo marco detrás de una sola puerta, `sunshine-care`. Diseño: [FRAMEWORK-SPEC](docs/FRAMEWORK-SPEC.md); selfheal, bootstrap y hooks: [FRAMEWORK-AUTOMATION](docs/FRAMEWORK-AUTOMATION.md); comparación con otros sistemas: [FRAMEWORK-PARITY](docs/FRAMEWORK-PARITY.md); las palabras y la línea de tiempo de primeros auxilios: [CARE-UX](docs/CARE-UX.md); el aspecto: [tools-style](docs/tools-style.md); pruebas: [FRAMEWORK-TESTS](docs/FRAMEWORK-TESTS.md).

- **Publicado para los sistemas instalados el 2026-12-25 (`repo-2026d` con 92 paquetes y `tools-2026d` 2026.12.25.1176, tal como los entrega `sunshine-update`; no está en la ISO 13.4.8.1.18):** `sunshine-health` 2.1.0 con una escalera ordenada de estrategias de reparación para cada problema (el último escalón siempre es manual, con los comandos exactos) y las comprobaciones `restart-needed` y `reboot-pending`; las escaleras de `sunshine-update` (espera de bloqueo, cambio de espejo, reparación del llavero, paquetes retenidos, reanudación tras una interrupción, protección contra actualización parcial, paquete sin conexión, política desatendida, `--repair`); `sunshine-selfheal` (comprueba las herramientas contra manifiestos de integridad y restaura lo que falta o cambió desde la caché de pacman, los repositorios o una copia incluida), el bootstrap con el que empieza cada herramienta, `hook-run` (cada hook de pacman y cada unidad pasa por él con un tiempo límite y un diario y siempre sale con 0) y los hooks y temporizadores generados; la línea de tiempo de primeros auxilios (`care_ui.py`, `sunshine-care-show`) con palabras en ucraniano, español y francés; el sistema de diseño v2 con el nuevo aspecto de terminal y Qt; un banco de inyección de fallos (`test/fault/run-all.sh`, 13 escenarios; [FRAMEWORK-TESTS](docs/FRAMEWORK-TESTS.md) lista 64 comprobaciones superadas y 5 carencias conocidas, tal como se escribe allí y sin repetirlas para este README).
- **El motor** vive en su propio repositorio, [sunshine-care](https://github.com/tak0dan/sunshine-care) (versión 0.1.0): la puerta de entrada enruta `check`, `update`, `restore` y `selfheal` a las herramientas anteriores, con un pequeño motor de escaleras de reparación detrás. Está empaquetado (`pkgs/sunshine-care`, requerido por `sunshine-base`), y está publicado en `repo-2026d` (sunshine-care 0.1.0), así que un sistema instalado recibe el comando `sunshine-care` con `sunshine-update`; la ISO 13.4.8.1.18 no lo incluye.
- **Todavía no:** `kernel-keep`, `post-initramfs-verify`, `post-boot-entry`, las unidades de notificación de usuario y la fuente de restauración del canal Sunshine (listados en FRAMEWORK-AUTOMATION); no se ejecutaron las pruebas de fallos que necesitan una VM (un arranque fallido real tras una actualización, un `mkinitcpio` real, reparación de la ESP, `grub-install`); un canal firmado de reparaciones es solo una propuesta.
- **También en main desde el 2026-12-24:** GRUB tiene las entradas **Apagar**, **Reiniciar** y **Configuración del firmware UEFI**, en el menú live y en los sistemas instalados (`90_sunshine_power`, que aporta `sunshine-base`; la entrada del firmware solo existe donde GRUB puede abrir el firmware, así que un equipo BIOS no la tiene); comprobado con `test/test_boot_menus.py`, no en hardware real. `sunshine-base` solo actúa en un sistema Sunshine: una marca (`/var/lib/sunshine/flavor`) controla sus hooks, scripts de `grub.d` y cambios de la pantalla de inicio y del vigilante, así que un sistema convertido o ajeno queda intacto (en `sunshine-base` 0.9-99, publicado). El instalador de texto limpia cada cuadro de diálogo al cerrarlo (lo cubre una prueba de pantalla con pty) y conserva el terminal para los gráficos de progreso. Estas partes de la imagen irán en la próxima ISO; la ISO aún no está publicada. El convertidor que transforma otro sistema basado en Arch en SunshineOS, [sunshineos-repo](https://github.com/tak0dan/sunshineos-repo), usa ahora el canal firmado real, registra lo que cambia y tiene `--undo`; su propio README indica qué se verificó y qué no.

### Puntos de restauración

`snapper` toma instantáneas periódicas, `snap-pac` envuelve cada actualización de paquetes en una instantánea *pre* y otra *post*, y `grub-btrfs` las lista como entradas arrancables en el menú de GRUB. ¿Algo se rompió? Reinicia, elige "Sunshine OS snapshots" en el menú de arranque y restaura desde Btrfs Assistant.

### Protección de identidad

Una actualización normal del paquete `filesystem` de Arch devolvería el sistema a "Arch Linux". El hook de pacman `sunshine-identity` restaura la identidad de Sunshine OS, de modo que `fastfetch`, `os-release` y la pantalla de inicio de sesión se mantienen correctos.

### Sunshine Store

Una sola aplicación para pacman, el AUR y Flatpak. Los paquetes instalados se marcan y las fuentes se distinguen por color. Código fuente: [tak0dan/sunshine-store](https://github.com/tak0dan/sunshine-store).

## Un sistema instalado que no puede actualizarse

Los sistemas instalados desde una ISO de 2026 (`sunshine-base` 0.9 o posterior) pueden quedarse atascados en una de tres cosas, porque la clave de firma, el canal de paquetes y los archivos que escribió la sincronización de herramientas cambiaron después de instalarse:

| Lo que dice `sunshine-update` | Qué falla |
|---|---|
| `not a good signature by a trusted key`, `the manifest signature is not valid: refusing this release` | el sistema confía solo en claves de firma antiguas (clave de 2026 anterior a 2026-D) y la versión actual está firmada por 2026-D |
| `cannot resolve "sunshine-starmap>=..." a dependency of "sunshine-base"` | un paquete que se actualiza desde su propia fuente es más antiguo de lo que pide el paquete base (`sunshine-base` 0.9-50 y posteriores no piden versiones mínimas) |
| `sunshine-base: /usr/share/... exists in filesystem` | los archivos que la sincronización de herramientas instaló como copias simples ahora pertenecen al paquete `sunshine-base`, y el actualizador antiguo no puede asumirlos |

**La solución es un script.** Solo necesita lo que un sistema así ya tiene (bash, curl, gnupg, pacman, repo-keys):

```sh
curl -fsSLO https://raw.githubusercontent.com/tak0dan/SunshineOS/main/tools/sunshine-recover.sh
bash sunshine-recover.sh --check      # read only: shows the three facts above for this system
sudo bash sunshine-recover.sh         # fixes it (asks once), then runs sunshine-update
```

Lo que hace, en este orden, y se detiene en el primer paso que falla:

1. **Confianza.** Descarga la clave pública del canal actual por HTTPS y la acepta solo cuando su huella completa es exactamente
   `D529E172B85954614BE625CDA74372511A583EBA` (2026-D). La fija en `/etc/repo-keys/sunshine.pins` y luego deja que `repo-keys` verifique el historial firmado de claves y la
   base de datos del repositorio. Si eso falla, la fijación se elimina de nuevo. Compara la huella de arriba con la de las versiones del proyecto antes de ejecutarlo.
2. **Canal.** Apunta `[sunshine]` en `/etc/pacman.conf` a `repo-2026d` (el archivo antiguo se conserva como `pacman.conf.pre-recover`) y actualiza las bases de datos.
3. **Actualización de paquetes.** Instala `sunshine-keyring` (trae el nuevo `channels.conf` y las fijaciones, así que esto nunca tiene que repetirse) y luego ejecuta la actualización completa. Los únicos archivos
   que sobrescribe son copias simples de archivos de `sunshine-base` o `sunshine-keyring` que ningún paquete posee; cualquier otro conflicto lo detiene con la lista.
4. **Actualizar.** Ejecuta `sunshine-update`.

Haz lo mismo a mano si lo prefieres: obtén `sunshine.gpg` de la versión `repo-2026d`, comprueba su huella con `gpg --show-keys`, añade la huella a
`/etc/repo-keys/sunshine.pins`, ejecuta `sudo repo-keys sync --name sunshine --url https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d --populate-trusted /usr/share/pacman/keyrings/sunshine-2026-trusted`,
cambia la línea `Server =` de `[sunshine]` a la misma dirección y ejecuta `sudo pacman -Syu`.

Si el script se detiene de todos modos, no se eliminó nada: sus últimas líneas dicen qué paso falló y por qué. Los sistemas del canal anterior `repo-2026c` pasan por el mismo script.
Conecta antes el cargador; una actualización de paquetes interrumpida a medias es lo único que nada de esto puede reparar.

Las versiones nuevas de `sunshine-update` también resuelven estos casos por sí mismas: actualizan las claves de firma antes que las herramientas, confían en la clave actual mediante
`sunshine-trust-repair` (una recuperación fijada y comprobada), omiten los paquetes con dependencias rotas y los listan al final, preguntan antes de detener un gestor de paquetes
en ejecución y asumen las copias simples de archivos de `sunshine-base`. El script de arriba es para sistemas cuyo actualizador es anterior a eso.

## Compílalo tú mismo

Necesita: Docker (tu usuario en el grupo `docker`), `git`, `rsync`, unos 30 GB de disco libre (la compilación avisa por debajo de 25 GB; una compilación deja 15 GB de datos de trabajo en un volumen de Docker) y conexión de red. No se instala ni se cambia nada en el equipo anfitrión.

```sh
git clone https://github.com/tak0dan/SunshineOS
cd SunshineOS
./make-iso.sh          # clean checkout -> ISO in out/ (resumes where it stopped if re-run)
./make-iso.sh --clean  # rebuild image, AUR packages and the Hyprland payload from scratch
```

`make-iso.sh` ejecuta estos pasos, cada uno de los cuales también puede ejecutarse por separado:

| paso | script | resultado |
|------|--------|--------|
| 1. imagen del constructor | `docker build -t sunshineos-builder .` | Contenedor Arch con archiso |
| 2. paquetes del AUR | `build-aur.sh` (lista de `tools/aur-list.sh`) | repositorio local de pacman en `repo/` |
| 3. carga útil de Hyprland | `tools/import-end4.sh`, `tools/build-venv.sh` | dotfiles, repositorio de paquetes sin conexión y venv de Python en `profile/airootfs/usr/share/sunshine/hyprland/` |
| 4. la ISO | `build.sh` | `out/*.iso` |

Algunos paquetes de `profile/packages.x86_64` y `hyprland/packages.txt` no están en los repositorios oficiales. `tools/aur-list.sh` calcula cuáles, y `build-aur.sh` los compila desde el AUR (o desde `pkgs/<name>/PKGBUILD` cuando hay uno local). Los paquetes y las descargas se guardan en caché en `cache/` (se cambia con `SUNSHINE_CACHE`); los registros van a `logs/`. Los scripts devuelven toda la salida a tu propio usuario, así que no hace falta `sudo`.

Si una dependencia del AUR desaparece upstream, añade un reemplazo a `DEAD_DEP` al principio de `make-iso.sh` (o corrige el `PKGBUILD` en `pkgs/`).

### Compilar con Docker Compose

`docker/` compone la ISO a partir de fuentes recién descargadas y la prueba arrancándola; mira [docker/README.md](docker/README.md).

### Probar antes de la compilación lenta

Una ISO de versión tarda mucho más que una compilación de prueba por su compresión. La mayoría de los problemas aparecen sin ella:

```sh
FAST=1 ./build.sh     # test image, light compression, written to out/fast/
test/smoke.sh         # boots it headless in QEMU with no network (about 3 minutes)
```

`test/smoke.sh` comprueba que el sistema arranca y se estabiliza sin conexión, que no hay unidades fallidas, que los archivos de los paquetes conservaron sus permisos, que D-Bus, NetworkManager y el gestor de pantalla funcionan y que la sesión de escritorio inicia (captura en `test/tmp/smoke/`). Ejecútalo antes de cada compilación de versión. Los demás scripts de `test/` arrancan la ISO en QEMU con UEFI o BIOS, conectan discos desechables y manejan el instalador.

## Publicación

La descarga principal es la entrega de Cloudflare a través de GitHub Releases. Un motor de JavaScript solo de navegador en el sitio web es la vía secundaria: obtiene y une las partes publicadas dentro de la página, aunque las reglas CORS del navegador pueden bloquearlo en algunas redes. Los scripts de descarga por plataforma son la vía terciaria.

```sh
tools/release-github.sh     # split out/*.iso into parts and create the GitHub Release (DRY=1 to preview)
SITE_DIR=<clone of the site repo> DOWNLOAD_URL=<Worker URL> JSON_ONLY=1 tools/release-github.sh   # write the release into the site's release.json
```

- `worker/iso-download.js` es el código del Worker (despliégalo en el panel de Cloudflare; lee el `release.json` del sitio).
- El nombre publicado es `SunshineOS_<D>.<M>.<months>.<big>.<small>_<Release|Beta|Testing>_<date>.iso`: `<D>.<M>` y `<months>` salen de una fecha ancla de numeración guardada en un archivo local `ANCHOR` ignorado por git (`<D>.<M>` es su día y mes, `<months>` los meses completos desde ella hasta la fecha de la versión); `<big>.<small>` son los contadores de generación del archivo `VERSION`; el canal es `Release` salvo que `SUNSHINE_CHANNEL=Beta|Testing`. Solo los archivos `Release` los sirve el botón de descarga.
- **Suns.** La distribución publicada es una única ISO compartida con todas las Suns seleccionadas mediante el Starmap. Puede construirse una ISO aparte de una Sun para diagnosticar el instalador de forma aislada, pero es un artefacto de prueba privado y no se publica. La madurez de la versión se expresa mediante el canal de la ISO compartida (`Release`, `Beta` o `Testing`).
- El sitio web lista la ISO compartida del Starmap y sus perfiles de compresión. El motor solo de navegador y los scripts por plataforma son formas alternativas de obtener esas mismas partes publicadas.
- Para unir las partes a mano: `cat SunshineOS_*.iso.part* > SunshineOS.iso`, y luego `sha256sum -c` contra el archivo `.sha256`.
- El sitio web lee `release.json`, así que la versión, el nombre de archivo, la arquitectura y el tamaño de su botón siempre coinciden con la versión más reciente.

## Estructura del repositorio

| Ruta | Propósito |
| --- | --- |
| `profile/` | El perfil de archiso: `packages.x86_64`, `profiledef.sh`, `pacman.conf`, configuraciones de arranque (`grub/`, `syslinux/`, `efiboot/`) y `airootfs/` (los archivos del sistema live) |
| `profile/airootfs/usr/local/bin/` | Los comandos de Sunshine y los pasos del instalador |
| `profile/airootfs/etc/calamares/` | Configuración, módulos y marca del instalador |
| `hyprland/` | Lista de paquetes de la carga útil de Hyprland |
| `overlay/` | La fuente de verdad de los archivos superpuestos al sistema: `system/` (copiado en `profile/airootfs/` por `tools/sync-overlay.sh` en cada compilación; las copias no se rastrean), `skel/` (los ajustes del usuario predeterminado), `sirius/` (solo para la edición Sirius) |
| `pkgs/` | `PKGBUILD` de los paquetes locales, incluidas las ediciones (`sunshine-edition-*`), las Moons (`sunshine-moon-*`), el mapa estelar (`sunshine-starmap`) y la compilación de Calamares con los módulos de Sunshine (construida desde la versión upstream) |
| `catalogue/` | El catálogo de aplicaciones (`apps.toml`) y sus textos traducidos (`i18n/<idioma>.toml`) |
| `branding/` | Logotipos, iconos, fondos de pantalla, fuentes del tema de GRUB |
| `build.sh`, `make-iso.sh`, `build-aur.sh`, `Dockerfile` | La compilación en contenedor |
| `sunshineos-wsl-build.sh` | Constructor del sistema de archivos raíz de WSL 2: paquetes de `profile/`, overlays de `overlay/`, salida `sunshineos.rootfs.tar.zst` |
| `tools/` | Scripts de importación, generación de arte, venv y publicación |
| `test/` | `vbox.sh` (una VM de pruebas de VirtualBox que usáis tú y los scripts juntos: ventana más control del invitado, SSH y portapapeles compartido), `static.sh` (ejecútalo antes de cada compilación; necesita copias de `sunshine-keyring` y `sunshineos-repo`, define `SUNSHINE_KEYRING_SRC` y `SUNSHINE_REPO_SRC`: acuerdo del canal de firma, sintaxis de shell, las aplicaciones Python arrancan, ningún `tr` ocultado, ninguna `$variable` en los comandos de Calamares, ninguna divergencia entre `overlay/system` y `profile/airootfs`), `wsl-static.sh` (sintaxis y simulación sin privilegios del constructor de WSL), además de pruebas de arranque, instalación y humo con QEMU y discos desechables |
| `worker/` | Cloudflare Worker que sirve la ISO como un único archivo |

El sitio web vive en [tak0dan/sunshineos-site](https://github.com/tak0dan/sunshineos-site). La configuración de Hyprland viene de [Sunshine_end4_Dots](https://github.com/tak0dan/Sunshine_end4_Dots), basada en [dots-hyprland de end-4](https://github.com/end-4/dots-hyprland).

## Licencias

- **Código:** GPL-3.0-or-later ([LICENSE](LICENSE)).
- **Servicio de red** (`worker/`, el Worker de descargas): AGPL-3.0-or-later ([worker/LICENSE](worker/LICENSE)).
- **Imágenes** y otros elementos gráficos: [SunshineOS Image License](https://github.com/tak0dan/sunshine-plasma-theme/blob/main/usr/share/licenses/sunshine-plasma-theme/WALLPAPERS-LICENSE), no las licencias del código.
- El material de terceros conserva las licencias y avisos de sus propietarios.

---

## Stay with Ukraine

[![#StayWithUkraine](https://img.shields.io/badge/%F0%9F%87%BA%F0%9F%87%A6-%23StayWithUkraine-0057b7?style=for-the-badge&labelColor=ffd700)](https://unitedhelpukraine.org/how-you-can-help/)

<img src="docs/img/ukraine.svg" alt="Ucrania, el país del creador, fue invadida por rusia en 2014 y de nuevo, a gran escala, en 2022. La guerra continúa. #russiaIsATerroristState" width="100%">

[Bucha](https://en.wikipedia.org/wiki/Bucha_massacre) · [Irpín](https://en.wikipedia.org/wiki/Battle_of_Irpin) · [Crimea](https://en.wikipedia.org/wiki/Annexation_of_Crimea_by_the_Russian_Federation) · [Donetsk y Lugansk](https://en.wikipedia.org/wiki/War_in_Donbas) · [Tártaros de Crimea](https://en.wikipedia.org/wiki/Deportation_of_the_Crimean_Tatars) · [Niños secuestrados](https://en.wikipedia.org/wiki/Deportation_of_Ukrainian_children_to_Russia) · [Crímenes de guerra](https://en.wikipedia.org/wiki/Russian_war_crimes) · [La invasión a gran escala](https://en.wikipedia.org/wiki/Russian_invasion_of_Ukraine)

**[Cómo puedes ayudar →](https://unitedhelpukraine.org/how-you-can-help/)**

<p align="center"><b>#StayWithUkraine</b> &nbsp;·&nbsp; <b>#russiaIsATerroristState</b></p>
