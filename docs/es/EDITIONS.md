[English](../EDITIONS.md) · [Українська](../uk/EDITIONS.md) · Español · [Français](../fr/EDITIONS.md)

# Ediciones y Moons

Una **edición** (una "Sun", con nombre de estrella) es una imagen completa de Sunshine OS con su propio propósito. Una **Moon** es un conjunto opcional de
opciones que orbita una edición: marca cualquier combinación en el instalador, junto a la descripción de la Sun. Las ediciones basadas en Arch comparten la
base de Sunshine (MANIFESTO XII): herramientas comunes, reglas de propiedad de paquetes y estándares de publicación. Eirwen usa su propia base NixOS y su propio
camino de instalación, y comparte el mapa estelar y las ilustraciones.

Regla de empaquetado (mira la política upstream-first): una Sun o una Moon nunca copia una lista de paquetes. Los paquetes `sunshine-edition-<sun>` y
`sunshine-moon-<moon>` basados en Arch contienen solo ajustes y herramientas propios de Sunshine y dependen de paquetes y metapaquetes upstream.
La configuración NixOS de Eirwen se mantiene en `nixos/eirwen/` y la instala su camino de Calamares.

## Suns

| Sun | Propósito | Estado |
|---|---|---|
| **Sol** | La edición principal | publicada |
| **Sirius** | Sol más la configuración declarativa (Nix, `sunshine-declare`) | alpha; se elige en el Starmap de la ISO compartida (`SUNSHINE_EDITION=Sirius` es solo para pruebas aisladas); una instalación y actualización superadas en VM (s2-08c, UEFI btrfs, en línea); las ejecuciones anteriores suntest-03 fallaron o dieron error (6 registradas) |
| **Betelgeuse** | Base al estilo SteamOS con el aspecto Sunshine (`/usr` de solo lectura, reversión por instantáneas, restablecimiento de fábrica, sesión Steam Console), adaptable con Moons | instalada con las siete Moons en modo BIOS en una VM y arrancada |
| **Capella** | Un entorno de desarrollo potente para usuarios: editores con complementos, automatización, grupos de aplicaciones, optimización de compilación | construida: `sunshine-edition-capella` (`sunshine-dev`), 22 pruebas |
| **Polaris** | XFCE al estilo AthenaOS con fondos de pantalla ASCII y herramientas precargadas; cortafuegos de denegación por defecto, tráfico por Tor con puentes, interruptor de seguridad | construida: `sunshine-edition-polaris`; cortafuegos, enrutado por Tor, interruptor de seguridad, modo laboratorio y reversión probados contra un Tor real en un contenedor; los puentes con transportes reales y los valores predeterminados de XFCE aún no se han probado |
| **Canopus** | La imagen para quienes desarrollan SunshineOS: bancos de pruebas con Docker, scripts de construcción de la ISO, el conjunto de herramientas, un entorno de desarrollo potente | disponible en el menú del instalador |
| **Eirwen · WISE J085510.83** | Una base NixOS reescrita con un flujo de configuración declarativo y gráfico; ilustraciones azul-cian y cinco fondos de pantalla | el instalador ahora limpia el destino temporal de Arch y mantiene la selección de aplicaciones de Eirwen en el backend de NixOS; las pruebas completas con Calamares y la ISO en VM están pendientes |
| **Eliz(Y3l4Z-4V3T4)** | La Sun de Plasma cotidiana más fácil y acogedora, con reparación guiada, recuperación de actualizaciones e ilustraciones de girasoles rosa y dorado | beta; el instalador de texto y el arranque del sistema instalado se superaron en una VM (compilación de pruebas del 2026-12-24); el recorrido con clics en Calamares no está probado |

Notas: Polaris debe decir "privacy-hardened" (privacidad reforzada), no "anónima", y necesita un modo laboratorio que abra el cortafuegos a la red local a propósito
(las herramientas de pentesting no pueden escanear a través de Tor). El táctil y la rotación automática forman parte de todas las ediciones (el sistema base), no son una edición.

## Moons de Betelgeuse

Luna (trabajo y oficina), Io (juegos), Titan (desarrollo), Europa (creación de contenido), Ganymede (estudio y educación),
Triton (centro multimedia), **Antares (laboratorio doméstico y nube: Cockpit, Podman o k3s, btrfs o ZFS, Nextcloud, Jellyfin, WireGuard)**.
Vega, Deneb y Arcturus de la primera propuesta también son Moons: los nombres de arriba los reemplazan donde se solapan.

## Canopus (quienes desarrollan SunshineOS)

- Todo lo necesario para construir y probar el sistema desde una instalación nueva: `docker` con la imagen `sunshineos-builder`, `archiso`, los
  scripts de `tools/`, las suites de `test/` (unitarias, `live-checks.sh`, pruebas de instalación en VM con QEMU/OVMF), `devtools`, `pacman-contrib`.
- Las herramientas para trabajar con el checkout del repositorio: `git`, `gh`, `pre-commit`, una caché de pacman compartida con el constructor, `ccache`.
- Entorno de desarrollo compartido con Capella (editores, `direnv`, `mise`, `just`, clústeres de contenedores), más un comando `sunshine-dev` que
  clona los repositorios, ejecuta `tools/sync-overlay.sh` e inicia una compilación FAST o una VM de pruebas.
- Nada de esto es infraestructura nueva: es `sunshine-edition-canopus` más los scripts existentes.

## Cómo funciona

- La página del mapa estelar (`pkgs/calamares/sunshinestars`, compilada en la versión de Calamares de Sunshine) lee los flavors de `/usr/share/sunshine/flavors/*.json` y escribe la elección en `/run/sunshine-flavor`: la línea 1 es la Sun, la línea 2 las Moons marcadas. Los textos traducidos (tagline, description, features, nombres y descripciones de Moons y opciones) se leen de `/usr/share/sunshine/flavors/i18n/<idioma>.json` según el idioma del instalador; cualquier idioma, Sun o clave que falte usa el texto en inglés del JSON del flavor.
- La página nativa de Apps sigue al Starmap, justo después de Users. Los paquetes de Sun y Moon se seleccionan por defecto; las aplicaciones opcionales pueden quitarse, mientras que las dependencias obligatorias quedan bloqueadas. El catálogo resuelve los nombres de paquetes para Arch, NixOS o Gentoo, de modo que una aplicación nunca se envía al gestor de paquetes equivocado. Los textos de las aplicaciones en cada idioma están en `catalogue/i18n/<idioma>.toml` y `tools/catalogue.py app-data` los incluye en los datos de la página. Los atributos de paquetes Nix seleccionados de Eirwen se validan antes de particionar y se escriben en su `configuration.nix` simple; la página de aplicaciones de Midra es inaccesible mientras Midra siga desactivada.
- `sunshine-flavor-install` pasa la elección a `sunshine-flavor apply SUN --root TARGET --moons a,b` (paquete `sunshine-starmap`, `pkgs/sunshine-starmap/`). Una sola llamada a pacman instala los paquetes upstream de una Sun y sus Moons junto con sus paquetes `sunshine-edition-*`/`sunshine-moon-*`; sin conexión, los nombres esperan en `/var/lib/sunshine/wanted-packages` hasta la primera actualización. Las aplicaciones del catálogo de Arch con partes del AUR o de configuración se ponen en cola para `sunshine-apps`.
- Para Eirwen, el instalador comprueba el acceso a la red antes de particionar, limpia el destino temporal de Arch de Calamares conservando las interfaces live montadas, escribe módulos de hardware y de usuario de NixOS específicos del destino y ejecuta `nixos-install` desde el canal tradicional fijado. El resolutor de paquetes del Starmap no envía sus aplicaciones ni paquetes a pacman. NixOS es el sistema principal instalado. Su editor gráfico abre `/etc/nixos/configuration.nix` y los usuarios lo aplican con `nixos-rebuild switch`. No se usan flakes. La validación con Calamares/ISO en VM sigue pendiente.
- JSON del flavor: `id`, `name`, `tagline`, `description`, `available`, `order`, `color`, `x`, `y`, `magnitude`, `features`, `package_backend` opcional (`arch` por defecto, `nixos` para las Suns nativas de NixOS), `packages` (nombres de paquetes del backend), `sunshine` (metapaquetes de Sunshine), `apps` (ID del catálogo) y `moons` (cada una con `id`, `name`, `description`, `packages`, `apps`, `sunshine`). Las selecciones de NixOS se resuelven mediante el manifiesto nativo de aplicaciones de Nix y nunca entran en la transacción de Arch.
- Regla de empaquetado: un paquete `sunshine-*` solo contiene archivos propios de Sunshine y depende solo de otros paquetes `sunshine-*`; las aplicaciones upstream se listan en el JSON.

## Más Suns en el Starmap

| Sun | Propósito | Estado |
|---|---|---|
| **Priorus** | Arch por debajo, Portage por encima: la base del sistema sigue con pacman, el resto del software viene de Portage de Gentoo mediante un intérprete de comandos al estilo pacman que explica cada diferencia; necesita conexión a internet | stable; una instalación con Calamares sobre la base Arch se superó en una VM (UEFI, ext4); btrfs y cifrado no se ejecutaron |
| **Midra** | Gentoo desde el stage 3 oficial (con firma verificada) con KDE Plasma del host binario de Gentoo, SDDM y NetworkManager; ilustraciones amarillo-naranja neón; solo en línea (unos 3 GB de descargas, de 30 a 60 minutos) | beta, seleccionable; el sistema instalado arranca hasta el inicio de sesión de Plasma en una VM; la instalación desde la ISO con Calamares y GRUB aún se está verificando |
| **Temple** | TempleOS V5.03 convertido en el sitio por un script con comprobación de cada paso que escribe su propia reversión, con un gestor de ventanas en mosaico opcional en HolyC; solo en línea | beta; su gestor de ventanas en mosaico aún no mueve ni oculta ventanas, no se probó en hardware real y el TOOM incluido permanece desactivado |
