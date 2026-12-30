[English](../EDITIONS.md) · [Українська](../uk/EDITIONS.md) · [Español](../es/EDITIONS.md) · Français

# Éditions et Moons

Une **édition** (une « Sun », nommée d’après une étoile) est une image complète de Sunshine OS avec son propre objectif. Une **Moon** est un ensemble facultatif
de choix qui orbite autour d’une édition : cochez n’importe quelle combinaison dans l’installateur, à côté de la description de la Sun. Les éditions basées sur Arch partagent
la base Sunshine (MANIFESTO XII) : outils communs, règles de propriété des paquets et normes de publication. Eirwen utilise sa propre base NixOS et son propre
parcours d’installation tout en partageant la carte stellaire et les illustrations.

Règle d’empaquetage (voir la politique upstream-first) : une Sun ou une Moon ne copie jamais une liste de paquets. Les paquets `sunshine-edition-<sun>` et
`sunshine-moon-<moon>` basés sur Arch ne contiennent que des réglages et outils propres à Sunshine et dépendent de paquets et métapaquets upstream.
La configuration NixOS d’Eirwen est maintenue dans `nixos/eirwen/` et installée par son parcours Calamares.

## Suns

| Sun | Rôle | État |
|---|---|---|
| **Sol** | L’édition principale | publiée |
| **Sirius** | Sol plus la configuration déclarative (Nix, `sunshine-declare`) | alpha ; choisie dans la Starmap de l’ISO commune (`SUNSHINE_EDITION=Sirius` sert aux tests isolés) ; une installation et une mise à jour réussies en VM (s2-08c, UEFI btrfs, en ligne) ; les essais précédents suntest-03 ont échoué ou donné une erreur (6 consignés) |
| **Betelgeuse** | Base façon SteamOS à l’apparence Sunshine (`/usr` en lecture seule, retour en arrière par instantanés, réinitialisation d’usine, session Steam Console), adaptable avec des Moons | installée avec les sept Moons en mode BIOS dans une VM et démarrée |
| **Capella** | Un environnement de développement solide pour les utilisateurs : éditeurs avec extensions, automatisation, groupes d’applications, optimisation de compilation | construite : `sunshine-edition-capella` (`sunshine-dev`), 22 tests |
| **Polaris** | XFCE façon AthenaOS avec fonds d’écran ASCII et outils préchargés ; pare-feu en refus par défaut, trafic routé par Tor avec ponts, coupe-circuit | construite : `sunshine-edition-polaris` ; pare-feu, routage par Tor, coupe-circuit, mode laboratoire et retour en arrière testés contre un vrai Tor dans un conteneur ; les ponts avec de vrais transports et les réglages XFCE par défaut ne sont pas encore testés |
| **Canopus** | L’image pour les développeurs de SunshineOS : bancs de test Docker, scripts de construction de l’ISO, la suite d’outils, un environnement de développement solide | disponible dans le menu de l’installateur |
| **Eirwen · WISE J085510.83** | Une base NixOS réécrite avec un flux de configuration déclaratif et graphique ; illustrations bleu-cyan et cinq fonds d’écran | l’installateur nettoie désormais la cible Arch temporaire et garde la sélection d’applications d’Eirwen sur le backend NixOS ; les tests complets Calamares et ISO en VM sont en attente |
| **Eliz(Y3l4Z-4V3T4)** | La Sun Plasma du quotidien la plus simple et la plus accueillante, avec réparation guidée, récupération après mise à jour et illustrations de tournesols rose et or | beta ; l’installateur texte et le démarrage du système installé ont réussi dans une VM (build de test du 2026-12-24) ; le parcours avec clics dans Calamares n’est pas testé |

Remarques : Polaris doit dire « à confidentialité renforcée » (privacy-hardened), pas « anonyme », et nécessite un mode laboratoire qui ouvre volontairement le pare-feu au réseau local
(les outils de pentest ne peuvent pas scanner à travers Tor). Le tactile et la rotation automatique font partie de toutes les éditions (le système de base), ce n’est pas une édition.

## Moons de Betelgeuse

Luna (travail et bureautique), Io (jeux), Titan (développement), Europa (création de contenu), Ganymede (études et enseignement),
Triton (centre multimédia), **Antares (homelab et cloud : Cockpit, Podman ou k3s, btrfs ou ZFS, Nextcloud, Jellyfin, WireGuard)**.
Vega, Deneb et Arcturus de la première proposition sont aussi des Moons : les noms ci-dessus les remplacent là où ils se recoupent.

## Canopus (développeurs de SunshineOS)

- Tout ce qu’il faut pour construire et tester le système depuis une installation neuve : `docker` avec l’image `sunshineos-builder`, `archiso`, les
  scripts de `tools/`, les suites de `test/` (unitaires, `live-checks.sh`, tests d’installation en VM avec QEMU/OVMF), `devtools`, `pacman-contrib`.
- Les outils de travail sur le checkout du dépôt : `git`, `gh`, `pre-commit`, un cache pacman partagé avec le constructeur, `ccache`.
- Environnement de développement partagé avec Capella (éditeurs, `direnv`, `mise`, `just`, grappes de conteneurs), plus une commande `sunshine-dev` qui
  clone les dépôts, lance `tools/sync-overlay.sh` et démarre une compilation FAST ou une VM de test.
- Rien ici n’est une nouvelle infrastructure : c’est `sunshine-edition-canopus` plus les scripts existants.

## Fonctionnement

- La page de la carte stellaire (`pkgs/calamares/sunshinestars`, compilée dans la version Sunshine de Calamares) lit les flavors depuis `/usr/share/sunshine/flavors/*.json` et écrit le choix dans `/run/sunshine-flavor` : la ligne 1 est la Sun, la ligne 2 les Moons cochées. Les textes traduits (tagline, description, features, noms et descriptions des Moons et options) sont lus dans `/usr/share/sunshine/flavors/i18n/<langue>.json` selon la langue de l’installateur ; toute langue, Sun ou clé manquante utilise le texte anglais du JSON du flavor.
- La page native Apps suit la Starmap, juste après Users. Les lots de Sun et de Moon sont sélectionnés par défaut ; les applications facultatives peuvent être décochées, tandis que les dépendances obligatoires restent verrouillées. Le catalogue résout les noms de paquets pour Arch, NixOS ou Gentoo afin qu’une application ne soit jamais envoyée au mauvais gestionnaire de paquets. Les textes des applications dans chaque langue sont dans `catalogue/i18n/<langue>.toml` et `tools/catalogue.py app-data` les inclut dans les données de la page. Les attributs de paquets Nix sélectionnés d’Eirwen sont validés avant le partitionnement et écrits dans son `configuration.nix` simple ; la page d’applications de Midra est inaccessible tant que Midra reste désactivée.
- `sunshine-flavor-install` transmet le choix à `sunshine-flavor apply SUN --root TARGET --moons a,b` (paquet `sunshine-starmap`, `pkgs/sunshine-starmap/`). Un seul appel pacman installe les paquets upstream d’une Sun et de ses Moons avec leurs paquets `sunshine-edition-*`/`sunshine-moon-*` ; hors ligne, les noms attendent dans `/var/lib/sunshine/wanted-packages` jusqu’à la première mise à jour. Les applications du catalogue Arch avec des parties AUR ou de configuration sont mises en file pour `sunshine-apps`.
- Pour Eirwen, l’installateur vérifie l’accès réseau avant de partitionner, nettoie la cible Arch temporaire de Calamares en préservant les interfaces live montées, écrit des modules matériel et utilisateur NixOS propres à la cible et lance `nixos-install` depuis le canal traditionnel épinglé. Le résolveur de paquets de la Starmap n’envoie ni ses applications ni ses paquets à pacman. NixOS est le système principal installé. Son éditeur graphique ouvre `/etc/nixos/configuration.nix` et les utilisateurs l’appliquent avec `nixos-rebuild switch`. Les flakes ne sont pas utilisés. La validation Calamares/ISO en VM reste en attente.
- JSON du flavor : `id`, `name`, `tagline`, `description`, `available`, `order`, `color`, `x`, `y`, `magnitude`, `features`, `package_backend` facultatif (`arch` par défaut, `nixos` pour les Suns NixOS natives), `packages` (noms de paquets du backend), `sunshine` (métapaquets Sunshine), `apps` (ID du catalogue) et `moons` (chacune avec `id`, `name`, `description`, `packages`, `apps`, `sunshine`). Les sélections NixOS sont résolues via le manifeste natif d’applications Nix et n’entrent jamais dans la transaction Arch.
- Règle d’empaquetage : un paquet `sunshine-*` ne contient que des fichiers propres à Sunshine et ne dépend que d’autres paquets `sunshine-*` ; les applications upstream sont listées dans le JSON.

## D’autres Suns sur la Starmap

| Sun | Rôle | État |
|---|---|---|
| **Priorus** | Arch dessous, Portage dessus : la base du système reste à pacman, les autres logiciels viennent de Portage de Gentoo via un interpréteur de commandes de style pacman qui explique chaque différence ; connexion internet nécessaire | stable ; une installation Calamares sur la base Arch a réussi dans une VM (UEFI, ext4) ; btrfs et chiffrement non exécutés |
| **Midra** | Gentoo depuis le stage 3 officiel (signature vérifiée) avec KDE Plasma de l’hôte binaire de Gentoo, SDDM et NetworkManager ; illustrations jaune-orange néon ; en ligne uniquement (environ 3 Go de téléchargements, 30 à 60 minutes) | beta, sélectionnable ; le système installé démarre jusqu’à l’écran de connexion Plasma dans une VM ; l’installation depuis l’ISO via Calamares et GRUB reste à vérifier |
| **Temple** | TempleOS V5.03 converti sur place par un script qui vérifie chaque étape et écrit son propre retour en arrière, avec un gestionnaire de fenêtres en mosaïque facultatif en HolyC ; en ligne uniquement | beta ; son gestionnaire de fenêtres en mosaïque ne déplace ni ne masque encore les fenêtres, il n’a pas été essayé sur du matériel réel et le TOOM inclus reste désactivé |
