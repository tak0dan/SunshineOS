🌐 **[tak0dan.github.io/sunshineos-site](https://tak0dan.github.io/sunshineos-site/)** &nbsp;·&nbsp; [English](README.md) &nbsp;·&nbsp; [Українська](README.uk.md) &nbsp;·&nbsp; [Español](README.es.md) &nbsp;·&nbsp; Français

<div align="center">

<img src="docs/img/logo.png" width="128" alt="Sunshine OS logo">

# Sunshine OS

**Un bureau magnifique. Un système conçu pour fonctionner.**

*Beau en surface. Soigneusement conçu en profondeur.*

<a href="https://tak0dan.github.io/sunshineos-site/?download=1#install"><img src="docs/img/btn-download.svg" alt="Download Sunshine OS" height="56"></a>&nbsp;&nbsp;<a href="https://tak0dan.github.io/sunshineos-site/"><img src="docs/img/btn-site.svg" alt="Open the website" height="56"></a>

<sub>Le bouton de téléchargement demande au site web de lancer le téléchargement : le fichier est enregistré par votre navigateur et vous restez sur la page.</sub>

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
<a href="#présentation">Présentation</a> ·
<a href="#installation">Installation</a> ·
<a href="#sunshine-os-dans-wsl">WSL</a> ·
<a href="#contenu">Contenu</a> ·
<a href="#comment-fonctionne-linstallateur">Installateur</a> ·
<a href="#les-outils-sunshine">Outils</a> ·
<a href="#compilez-le-vous-même">Compilation</a> ·
<a href="#publication">Publication</a> ·
<a href="#carte-du-projet">Carte du projet</a> ·
<a href="#organisation-du-dépôt">Organisation</a> ·
<a href="#stay-with-ukraine">Ukraine</a>
</p>

---

## Présentation

Sunshine OS associe la liberté et la fraîcheur d’Arch Linux au confort d’un bureau soigneusement configuré. Vous obtenez les paquets les plus récents, un magasin de logiciels unifié, un bureau Hyprland intuitif et un ensemble complet d’outils de maintenance et de récupération du système. De la gestion graphique des applications aux instantanés Btrfs et aux utilitaires de réparation, tout est pensé pour rendre l’usage quotidien de l’ordinateur agréable et fiable. Son installateur propose aussi des **Suns** conçus pour un usage précis : Sol pour le quotidien, Sirius avec une configuration Nix déclarative, Betelgeuse avec un système façon SteamOS, Capella pour le développement, Polaris pour un XFCE axé sur la confidentialité, Canopus pour les développeurs de SunshineOS, Eirwen comme système principal NixOS avec un manifeste de configuration graphique, et Eliz(Y3l4Z-4V3T4), une Sun pour un usage quotidien avec réparation guidée. Betelgeuse peut être adaptée avec des **Moons** facultatives pour le travail (Luna), le jeu (Io), le développement (Titan), la création de contenu (Europa), les études (Ganymede), le multimédia (Triton) ou le homelab et le cloud (Antares).

C’est une **distribution autonome basée sur Arch**, pas une resucée de l’ISO de quelqu’un d’autre : l’image live est un profil [archiso](https://wiki.archlinux.org/title/Archiso) conservé dans ce dépôt, assemblé dans un conteneur pour que la compilation ne touche jamais la machine hôte, et installée avec [Calamares](https://calamares.io/). En dessous, c’est de l’Arch pur : `pacman`, l’AUR et le wiki d’Arch s’appliquent tels quels.

> **Beau en surface. Soigneusement conçu en profondeur.**

## Carte du projet

Ce dépôt est le centre de SunshineOS. Le magasin, le moteur UNI, les paquets système, le site web et les ressources partagées ont chacun leur dépôt de code source et leur cycle de publication. Leurs rôles et dépendances sont listés dans la [carte du projet SunshineOS](PROJECT_MAP.md) ; les tests et rapports inter-dépôts se trouvent dans [SunshineOS_Development-Testing](https://github.com/tak0dan/SunshineOS_Development-Testing).

![Introduction](docs/screenshots/intro.png)

## Installation

Écrivez l’ISO sur une clé USB et démarrez dessus. Rien ne change sur votre ordinateur tant que vous n’appuyez pas sur **Install**.

1. **Téléchargez l’ISO** avec le bouton ci-dessus, ou depuis la [page des versions](https://github.com/tak0dan/SunshineOS/releases) (l’entrée `Sunshine OS` la plus récente ; les versions de thèmes y figurent aussi). La version standard actuelle est la 13.4.8.1.19 (Zstd 15). Performance (Zstd 11) est une alternative ; Alpha (Zstd 1, canal Testing, pour les tests) est publiée ; Compact (Zstd 22) est aussi publiée. Les fichiers fractionnés de la version peuvent être réassemblés et vérifiés en SHA-256 par le téléchargeur intégré du site web.
2. **Vérifiez-la** (facultatif, recommandé) : comparez le SHA-256 affiché sur le site web, ou celui du fichier `.sha256` de la version.
3. **Écrivez-la sur une clé USB.** N’importe quel outil convient. Sous Linux, avec `dd` :
   ```sh
   cd ~/Downloads
   sudo dd if=SunshineOS_<version>_Release_<date>.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```
4. **Démarrez dessus** (UEFI ou BIOS hérité). La session live démarre dans KDE Plasma et la fenêtre **Welcome** s’ouvre toute seule.
5. **Choisissez « Install Sunshine OS »** (40 Go est un bon point de départ ; les Suns et Moons choisies peuvent demander davantage), choisissez **btrfs** pour avoir des points de restauration et, si vous le souhaitez, cochez le chiffrement de tout le système. Hyprland s’installe lors d’une étape distincte à partir des paquets de l’image, donc aussi sans réseau ; avec le réseau, cette étape récupère en plus les versions actuelles et ce que l’image ne contient pas.

Après l’installation, choisissez **Restore visuals** dans Sunshine Welcome pour appliquer le thème et les réglages de bureau actuels, ou lancez `sunshine-restore-visuals`. Cela fonctionne aussi hors ligne avec les éléments visuels déjà installés.

![Install section of the website](docs/screenshots/install.png)

| | |
| --- | --- |
| Modes de démarrage | UEFI (GRUB) et BIOS hérité (syslinux) |
| Systèmes de fichiers | ext4, btrfs (avec instantanés) et xfs sont proposés ; **btrfs** est présélectionné (les points de restauration en ont besoin) ; ext4 et xfs restent disponibles |
| Chiffrement | LUKS, une seule demande de phrase secrète, posée par GRUB |
| Installateurs | Calamares (graphique) et un installateur en mode texte |
| Mise à niveau | Lorsqu’un Sunshine OS installé est détecté, l’installateur graphique ajoute une page **Upgrade** (`sunshine-upgrade`) |

### À quoi s’attendre avec cette version

**Taille du téléchargement.** Les images 13.4.8.1.19 publiées (2026-12-25) pèsent 8,32 Go (Standard, Zstd 15), 8,36 Go (Performance, Zstd 11) et 7,86 Go (Compact, Zstd 22) ; l’Alpha (Testing, Zstd 1) fait 9,41 Go. Elles contiennent les paquets dont chaque Sun Arch a besoin pour s’installer hors ligne, d’où une taille environ double de la 13.4.8.1.18 (3,88 Go Standard, 3,68 Go Compact, 3,89 Go Performance, 4,36 Go Alpha, publiées le 2026-12-23). **Une clé USB de 8 Go ne suffit pas : prenez 16 Go ou plus.**

**Installation en ligne et hors ligne.** Le profil de la prochaine ISO inclut SunshineOS et les outils Sun, XFCE minimal, KDE et Hyprland complets, Firefox, Kate, Dolphin, Okular et Tor Browser. Les applications et environnements optionnels figurent dans `profile/airootfs/usr/share/sunshine/offline-payload.txt` ; Calamares installe les choix lorsque le réseau est disponible, et `sunshine-apps first-update` applique les choix hors ligne.

**Les quatre profils de compression de l’ISO** (tailles de la 13.4.8.1.19 telles que publiées ; Compact est aussi publiée. Les durées de compilation sont des valeurs « approximatives » d’une simulation de `tools/mkiso-profiles.sh` sur le contenu plus petit de la 13.4.8.1.18 (conservée dans `tools/release-budget.json`) ; les vraies sont plus longues et n’ont pas été mesurées) :

| Profil | Compression | Taille de l’ISO | Durée de compilation (simulation) | Usage |
| --- | --- | --- | --- | --- |
| Standard | Zstd 15 | 8,32 Go (7,75 Gio) | environ 4 min | le téléchargement par défaut |
| Compact | Zstd 22 | 7,86 Go | environ 11 min | le fichier le plus petit, le plus lent à compiler |
| Performance | Zstd 11 | 8,36 Go (7,78 Gio) | environ 2 min | moins coûteux à décompresser ; pas plus petit que Standard |
| Alpha | Zstd 1 | 9,41 Go (8,77 Gio), canal Testing | environ 4 min | pour les tests ; le plus gros |

**Secure Boot n’est pas encore pris en charge.** Les fichiers de démarrage ne sont pas signés. Désactivez Secure Boot dans les réglages du micrologiciel avant d’installer, sinon le système installé ne démarrera pas. L’installateur propose **GRUB uniquement** (ni systemd-boot, ni Limine, ni rEFInd). Après l’installation, `sunshine-secureboot setup` peut signer GRUB et les noyaux avec vos propres clés (sbctl) ; c’est un aperçu testé seulement en machine virtuelle.

**État de préparation des Suns.** L’étiquette est celle de la Starmap. La preuve, c’est ce qui a réellement été exécuté, uniquement dans des machines virtuelles (aucun matériel réel) :

| Sun | Étiquette | Ce qui a été exécuté |
| --- | --- | --- |
| Sol | stable | installateur en mode texte : 27 installations et 17 refus attendus réussis sur l’image du 2026-12-16 ; les séries de tests de robustesse de Calamares ont encore trouvé des défauts moyens à chaque fois ; un cas de la matrice plus récente, qui démarre aussi le système installé, réussi (UEFI, btrfs, chiffrement); sur le build 13.4.8.1.19 publié (main d3747da2), 3 cas avec démarrage du système installé réussis (UEFI, btrfs, sans puis avec chiffrement ; BIOS, btrfs) |
| Betelgeuse, Capella, Polaris, Canopus, Eliz | beta | installateur en mode texte : 15 à 22 installations réussies chacune sur l’image du 2026-12-16 (les systèmes installés n’ont pas été démarrés dans cette matrice) ; Betelgeuse avec les sept Moons a aussi démarré une fois en mode BIOS; sur le build 13.4.8.1.19 publié (main d3747da2), Betelgeuse et Eliz ont réussi (UEFI, btrfs, système installé démarré) ; Polaris (BIOS, ext4) n’a pas réussi : deux échecs et une erreur à un nouvel essai, l’invité n’a jamais répondu en SSH et la cause n’est pas trouvée |
| Sirius | alpha | un cas de la matrice plus récente réussi, installation et mise à jour (s2-08c, UEFI, btrfs, en ligne) ; les essais précédents suntest-03 ont échoué ou donné une erreur |
| Eirwen | beta | absente de la matrice ; installation en VM, BIOS+UEFI sur un seul disque, reconstruction et retour en arrière réussis (research/510) ; le parcours graphique de Calamares n’est pas testé |
| Priorus | stable dans le fichier de la Sun, pas de preuve d’installation pour 13.4.8.1.19 ; en ligne uniquement | installation Calamares sur la base Arch réussie dans une VM (UEFI, ext4 ; image du 2026-12-23), puis `-S` de programmes Python/Meson et autotools (irssi, lynx), `-R`, `-Syu` et `sunshine-portage check`, tout correct avec `pacman -Qkk` inchangé ; btrfs et le chiffrement n’ont pas été exécutés, et l’arbre de Gentoo est plus récent que la chaîne d’outils d’Arch, donc certains paquets peuvent encore échouer à la compilation (ils échouent sans modifier le système) |
| Midra | beta, en ligne uniquement, sélectionnable | le système installé démarre jusqu’à l’écran de connexion Plasma dans une VM (QEMU) ; l’installation depuis l’ISO via Calamares et GRUB reste à vérifier ; mesuré : environ 3 Go de téléchargements, 30 à 60 minutes, 9 Go sur disque |
| Asmodeus | beta, en ligne seulement | le chemin d’installation de Temple (mêmes scripts, image de disque et lanceur propres) avec une identité cramoisi et violet ; tests des scripts avec simulations réussis ; aucune installation en VM n’a été lancée. CursedC (GPL-3.0) est un prototype sans version publiée : il n’est pas distribué et aucun composant n’est encore recompilé, c’est le système Temple qui tourne |
| Ferruginea | alpha, en ligne seulement | la base de Sol avec un ordre de paquets qui place d’abord les outils Rust de `sunshine-ferum` (`repo_order`) ; la source de paquets Rust `sunshine-ferum` est publiée (version `repo-ferum-2026d`, signée), avec son propre habillage de rouille et de fer (rouge, orange rouillé, orange, gris, rouille). Seulement fiche, art, tests et cas de la matrice d’installation : aucune installation n’a été lancée, pas de matériel réel |
| Sangvinius | alpha, en ligne seulement | Soleil enfant de Ferruginea : tout ce qu’elle a, puis les outils Sunshine en Blood (vérification de l’horloge, conflits, espace de mise à jour, style du prompt) devant ceux en Rust ; ordre des paquets `sunshine-sangvine`, `sunshine-ferum`, `sunshine` ; ordre des outils Blood, Rust, original, et les chemins root, de démarrage et des hooks utilisent toujours les originaux. Blood est pré-alpha (0.0.26) et sa source de paquets `sunshine-sangvine` est publiée (version `repo-sangvine-2026d`, signée), avec son propre habillage rouge, velours et noir. Seulement fiche, art, tests et cas de la matrice d’installation : aucune installation n’a été lancée, pas de matériel réel |

La matrice plus récente (installateur en mode texte, puis démarrage du système installé) est décrite plus bas sous **Limites connues** ; il n’existe pas encore de véritable matrice de tests avec clics dans Calamares. Considérez tout ce qui n’est pas Sol ni Priorus comme un logiciel en test.

**Preuves d’installation et de mise à jour sur l’image Compact 13.4.8.1.19.** Machines virtuelles uniquement (QEMU, 3 Go, 2 vCPU), installateur texte, puis démarrage du système installé et une mise à jour ; rien n’a été testé sur du matériel réel. Voici ce qui figure dans le journal des tests en VM, rien de plus :

| Sun | Cas | Installation | Mise à jour |
| --- | --- | --- | --- |
| Sol | BIOS, ext4 (avant : UEFI, btrfs, avec et sans chiffrement) | réussie | réussie |
| Canopus | UEFI, btrfs | réussie | réussie |
| Sirius | UEFI, btrfs | réussie | réussie |
| Priorus | UEFI, btrfs | réussie | réussie |
| Eliz | BIOS, ext4 | réussie | l’outil de mise à jour a rendu 0 avec les bonnes versions, mais le banc de test a signalé un échec (faux positif du banc, corrigé) ; une mise à jour avec `pacman` seul a réussi |
| Capella | UEFI, btrfs | réussie | comme Eliz |
| Polaris | BIOS, ext4 (deux fois) ; UEFI, btrfs | réussie (3 installations) | un vrai conflit de fichiers a été trouvé et corrigé ; une mise à jour en BIOS a échoué dans le délai de connexion du banc ; une mise à jour avec `pacman` seul a réussi |
| Betelgeuse | un cas | échec : un service du premier démarrage a bloqué le démarrage (corrigé) ; la nouvelle exécution est en attente | non exécutée |
| Ferruginea, Sangvinius | pas encore testées dans une VM | - | - |

Midra, Temple, Eirwen et Asmodeus ne faisaient pas partie de ce tour. Considérez tout Sun sauf Sol et Priorus comme un logiciel de test. La prochaine version, 13.4.8.1.20, est à venir : elle n’est ni compilée ni publiée.

<p align="center"><img src="docs/screenshots/grub-menu-uefi.png" width="420" alt="Menu GRUB du média live (UEFI)"> <img src="docs/screenshots/compose-4-review.png" width="420" alt="Compose : revue"></p>
<p align="center"><img src="docs/screenshots/compose-1-sources.png" width="280" alt=""> <img src="docs/screenshots/compose-2-identity.png" width="280" alt=""> <img src="docs/screenshots/compose-3-visuals.png" width="280" alt=""></p>

*Le menu GRUB du média live (UEFI) et la fenêtre Compose de `sunshine-migration` (de Sol à un Sun personnalisé : sources, identité, apparence, revue).*

Sunshine OS fonctionne uniquement avec systemd ; voir [pourquoi](docs/SYSTEMD-ONLY.md).

**Limites connues.**

- Seules **Sol** et **Priorus** sont `stable` dans les fichiers de la Starmap ; pour Priorus, aucune preuve d’installation n’existe encore pour l’ISO 13.4.8.1.19 (`docs/STABLE-CRITERIA.md`) ; toute autre Sun est `beta` ou `alpha`, comme dans le tableau ci-dessus. **Eirwen** est en beta et absente de la matrice d’installation, **Midra** est en beta et en ligne uniquement (son installation depuis l’ISO reste à vérifier), et **Temple** (une conversion de TempleOS, sélectionnable dans la Starmap) est en beta : son gestionnaire de fenêtres en mosaïque ne déplace ni ne masque encore les fenêtres, il n’a pas été essayé sur du matériel réel et le TOOM fourni reste désactivé.
- La matrice d’installation est incomplète. Elle prévoit 300 cas pour les huit Suns Arch (`test/install-matrix.jsonl`) ; sur la candidate du 2026-12-23, seules 3 installations (Sol, Sirius, Betelgeuse) et 2 refus attendus étaient terminés, le reste n’ayant tourné que sur l’image précédente, remplacée, et les échecs observés ont été attribués au banc de test. Le build 13.4.8.1.19 publié (main d3747da2, 2026-12-25) a ces résultats : Sol (UEFI, btrfs), Sol avec chiffrement, Sol (BIOS, btrfs), Betelgeuse et Eliz (UEFI, btrfs) ont réussi, chacun avec démarrage du système installé (installations hors ligne, QEMU) ; Polaris (BIOS, ext4) n’a pas réussi (deux échecs et une erreur à un nouvel essai ; l’invité n’a jamais répondu en SSH, cause non trouvée). Non lancés ou non réussis : Capella, Canopus, Sirius, Priorus, Polaris ; installations en ligne ; ext4 (hors le cas Polaris en échec). Il n’existe pas de matrice sur matériel réel ni avec clics dans Calamares.
- **Hyprland sur les machines à faible mémoire n’a pas été mesuré.** La session Hyprland installée avec 2, 3 et 4 Gio de RAM n’a pas été démarrée en test ; le mode économe du dépôt a des tests unitaires mais n’a pas été mesuré dans une VM (`research/670-hypr-lowram.md`), et l’ISO live n’a pas Hyprland (elle démarre Plasma).
- Secure Boot n’est pas pris en charge, WSL n’est pas testé, et le benchmark ci-dessus est une seule exécution QEMU par distribution.

### Mesuré face à d’autres distributions

Une exécution de benchmark par ISO dans une VM QEMU (4 vCPU, 4 Go de RAM, KVM, graphismes 2D simples, sans accélération GPU), 2026-12-23, la candidate de Sunshine OS (Sol, Plasma) face aux ISO officielles les plus récentes de quatre autres distributions. **Une seule exécution chacune : aucune donnée de variance**, et les démarrages à froid et à chaud d’EndeavourOS différaient de plus de 50 s ; lisez donc les chiffres comme des ordres de grandeur, pas comme des valeurs exactes. Le temps d’installation n’a pas été mesuré et rien n’a été exécuté sur du matériel réel. Données complètes : `research/695-benchmark.md`.

| | Sunshine OS (RC) | EndeavourOS | CachyOS | Garuda | Artix (Plasma, OpenRC) |
| --- | --- | --- | --- | --- | --- |
| Atteint le bureau (depuis le démarrage de QEMU) | **environ 24 s** | environ 96 s (à chaud) | environ 90 s | environ 90 s | environ 30 s (20 s après le choix de l’entrée du menu) |
| RAM au repos | 1271 Mo | 1155 Mo | 1045 Mo | 1330 Mo | 1265 Mo |
| Taille de l’ISO | 3,88 Go | 3,90 Go | 3,23 Go | 3,56 Go | 2,47 Go |
| Choix du chargeur de démarrage dans l’installateur | GRUB seulement | systemd-boot, GRUB, aucun | Limine, GRUB, rEFInd, systemd-boot | GRUB seulement | GRUB seulement |
| Systèmes de fichiers dans l’installateur | ext4, btrfs, xfs | ext4, btrfs | btrfs, xfs, ext4, f2fs, zfs | btrfs seulement | ext4 par défaut (liste non ouverte) |
| Choix par défaut affiché à l’écran | ext4 sur l’image mesurée ; btrfs présélectionné depuis (configuration, non remesuré) | ext4 | btrfs | btrfs | ext4 |
| Outils de secours, d’instantanés et d’accessibilité dans l’image live | oui (`sunshine-rescue`, snapper, Timeshift, orca) | aucun outil de secours ni d’instantanés | secours, pas d’outil d’instantanés en live | secours, instantanés | seulement un assistant chroot |
| Init | systemd seulement | systemd | systemd | systemd | OpenRC |

Ce que cela appuie, et ce que cela n’appuie pas :

- **Points forts :** l’image live a atteint le bureau Plasma en environ 24 s contre 90 à 96 s pour EndeavourOS, CachyOS et Garuda (une exécution chacune) ; l’image live fournit plus d’outils de récupération (secours, instantanés, accessibilité, contrôles d’état) qu’EndeavourOS, CachyOS et Artix, et à peu près autant que Garuda pour les instantanés.
- **Égalités :** le temps de démarrage face à Artix (dans la marge d’erreur de mesure) ; la taille de l’ISO face à EndeavourOS ; la RAM au repos face à Garuda et Artix.
- **Points faibles :** l’ISO est plus grosse que celles de CachyOS (+20 %), Garuda (+9 %) et Artix (+57 %) ; la RAM au repos est plus élevée que celle de CachyOS (+226 Mo) et d’EndeavourOS (+116 Mo) ; l’installateur propose un seul chargeur de démarrage (GRUB) là où EndeavourOS et CachyOS en proposent plusieurs, ni f2fs ni zfs, et moins de bureaux que CachyOS (11 contre 19) ; l’image mesurée affichait ext4 en premier, les versions récentes présélectionnent btrfs (non remesuré).
- **Non mesuré :** le temps d’installation, les affirmations de performance de CachyOS, le comportement sur du matériel réel, le démarrage avec accélération GPU. Aucune affirmation n’est faite que Sunshine OS soit plus rapide à l’usage, plus léger ou meilleur dans l’ensemble que l’une d’entre elles.

**Installation en mode texte sans surveillance.** `sunshine-install` accepte `SUNSHINE_AUTO=1`, `SUNSHINE_DISK`, `SUNSHINE_USER` et `SUNSHINE_PASS_FILE` (un fichier dont la première ligne est le mot de passe) ; avec `SUNSHINE_ENCRYPT=yes`, aussi `SUNSHINE_LUKS_PASS_FILE`. Les mots de passe ne sont pas lus depuis des variables d’environnement ni des arguments. Swap sur disque : `SUNSHINE_SWAP=swap` (par défaut) `|hibernate|none` et `SUNSHINE_SWAP_SIZE=ram` (par défaut) `|2xram` ; si le swap ne tient pas, l’installateur s’arrête avant d’effacer.

L’installateur en mode texte accepte aussi `SUNSHINE_FLAVOR` et `SUNSHINE_MOONS` séparées par des virgules ; son menu propose toutes les Suns installables. La version actuelle est la 13.4.8.1.19. Parmi les correctifs précédents de Calamares : suppression des bureaux non sélectionnés, nouvel essai après une tentative échouée et rétablissement d’une étape finale manquante. Les pages de l’installateur défilent pour garder **Install** accessible sur les petits écrans. La page de résumé montre les partitions EFI, système et de swap, et explique quand le mode BIOS n’a pas de partition EFI.

Les profils, fichiers de téléchargement et sommes de contrôle de la version actuelle sont listés sur la [page de téléchargement de SunshineOS](https://tak0dan.github.io/sunshineos-site/).

## Sunshine OS dans WSL

Sunshine OS peut aussi fonctionner comme une **distribution WSL 2** avec KDE Plasma dans une seule fenêtre WSLg sur le bureau Windows. Le constructeur produit une archive du système de fichiers racine (pas une ISO), que WSL importe directement.

> **État : non testé sur Windows.** `test/wsl-static.sh` (syntaxe et simulation) réussit. La compilation complète et `wsl --import` n’ont pas été relancés depuis les corrections précédentes ([tâche 09](TODO/tasks/09-wsl-docker.md)) ; le constructeur prend le dépôt signé `[sunshine]` dans le `pacman.conf` du profil et ses clés dans `sunshine-keyring`.

### Construire le système de fichiers racine

Nécessite Docker (le constructeur par défaut), ou un hôte Arch exécuté en root avec `arch-install-scripts`, ainsi qu’un accès réseau et quelques Go d’espace libre. La voie Docker n’installe rien sur l’hôte.

```sh
./sunshineos-wsl-build.sh --dry-run      # plan and full package list, no root, nothing built
./sunshineos-wsl-build.sh                # -> out/sunshineos.rootfs.tar.zst (+ .sha256 and .packages.txt)
./sunshineos-wsl-build.sh --output /path # write the tarball somewhere else
```

La liste de paquets est lue depuis `profile/packages.x86_64`, jamais copiée dans le script. Le constructeur retire ce qui exige un vrai noyau, des micrologiciels, un chargeur de démarrage, des outils de disque, des radios ou l’installateur live, ajoute `sudo`, `dbus`, `plasma-workspace`, `kwin`, `vulkan-dzn` et `weston`, et dispose les fichiers exactement comme `make-iso.sh` : `profile/airootfs`, puis `overlay/system`, `overlay/skel` pour l’utilisateur par défaut et `overlay/sirius` pour Sirius. Un `repo/` local issu de `build-aur.sh` est utilisé automatiquement s’il existe. Le dépôt en ligne `[sunshine]` est toujours vérifié ; ses clés viennent du paquet `sunshine-keyring` dans `repo/`, ou, à défaut, d’une copie de `sunshine-keyring` indiquée dans `SUNSHINE_KEYRING_SRC`.

`--packages-from DIR` lit les listes de paquets depuis un autre répertoire (un fichier de liste de paquets, `packages.x86_64` ou `package-list/*.txt`). `SUNSHINE_EDITION=Sirius` construit l’édition Sirius. L’image Docker et le niveau zstd se changent avec `SUNSHINE_WSL_IMAGE` et `SUNSHINE_WSL_ZSTD_LEVEL`.

### Importer dans WSL

Dans PowerShell sous Windows, avec l’archive dans le répertoire courant :

```powershell
$dest = "$env:LOCALAPPDATA\SunshineOS"
New-Item -ItemType Directory -Force $dest | Out-Null
wsl --import SunshineOS $dest .\sunshineos.rootfs.tar.zst --version 2
```

Si la version de WSL installée ne lit pas les archives zstd, décompressez-la d’abord :

```powershell
zstd -d .\sunshineos.rootfs.tar.zst -o .\sunshineos.rootfs.tar
wsl --import SunshineOS $dest .\sunshineos.rootfs.tar --version 2
```

`wsl --import` n’a pas d’expérience de premier démarrage. Lancez une fois le script de premier démarrage en root ; il demande un nom d’utilisateur et un mot de passe, crée l’uid 1000 et écrit l’utilisateur par défaut dans `/etc/wsl.conf`. L’image ne contient aucun utilisateur ni mot de passe nulle part.

```powershell
wsl -d SunshineOS -u root -- /usr/local/bin/sunshine-wsl-first-run
wsl --terminate SunshineOS        # so WSL reads the new default user
wsl -d SunshineOS
```

Le premier shell root interactif lance aussi la configuration automatiquement quand aucun utilisateur n’existe. `sudo` demande le mot de passe créé ici. `wsl -d SunshineOS -u root` fonctionne toujours ensuite si vous avez besoin de root.

### Démarrer Plasma

À l’intérieur de la distribution :

```sh
sunshine-wsl-plasma                       # 1600x900, automatic backend
sunshine-wsl-plasma --size 1920x1080
sunshine-wsl-plasma --backend weston      # software fallback when there is no /dev/dri
sunshine-wsl-plasma --backend plasmashell # last resort: no compositor/window manager
sunshine-wsl-plasma --check               # display, runtime dir, backend, GPU
```

Le backend `kwin` par défaut est exactement cette commande, enveloppée dans une session D-Bus privée :

```sh
dbus-run-session -- kwin_wayland \
  --wayland-display /mnt/wslg/runtime-dir/wayland-0 \
  --socket sunshine-plasma-0 \
  --width 1600 --height 900 \
  --xwayland --no-lockscreen \
  --exit-with-session /usr/local/lib/sunshine/wsl-session
```

Le repli `plasmashell` est :

```sh
dbus-run-session -- plasmashell --no-respawn
```

**Réserves**

- WSLg est requis : Windows 11, ou Windows 10 21H2+ avec WSL 2. Lancez `wsl --update` et vérifiez que `wsl -l -v` indique la version 2. WSL 1 n’a pas WSLg.
- Les applications graphiques doivent être activées : ne mettez pas `guiApplications=false` dans `%UserProfile%\.wslconfig` ; après modification, lancez `wsl --shutdown`.
- Le mode imbriqué de KWin a besoin d’un périphérique de rendu WSLg (`/dev/dri/renderD*`). Sans lui, l’assistant choisit Weston/pixman automatiquement ; si cela échoue, essayez `--backend plasmashell`. Ce dernier n’a pas de gestionnaire de fenêtres, donc les fenêtres d’application se comportent mal.
- C’est une seule fenêtre Plasma sur le bureau Windows, pas un remplacement du shell Windows. Verrouiller la session Windows ne verrouille pas Plasma ; l’assistant désactive volontairement l’écran de verrouillage de Plasma. Le presse-papiers et l’audio sont fournis par WSLg.
- Plasma est lancé avec `dbus-run-session`, pas comme unité utilisateur systemd, donc il vit et meurt avec la fenêtre. Fermez la session depuis le menu Plasma ou appuyez sur Ctrl+C. Le journal est `~/.cache/sunshine-wsl-plasma.log`.
- Une seule session par utilisateur est autorisée (un fichier de verrou l’impose). `systemd=true` est défini dans `/etc/wsl.conf` pour les services système ; NetworkManager, systemd-resolved et systemd-networkd sont masqués car WSL fournit le réseau et `/etc/resolv.conf`.
- L’archive ne contient ni noyau ni initramfs : WSL utilise le noyau de Windows. Relancez le constructeur pour la mettre à jour ; le cache de paquets est conservé dans `cache/pacman`.

## Contenu

![What is included](docs/screenshots/features.png)

### En un coup d’œil

| Couche | Ce que Sunshine OS fournit |
| --- | --- |
| Base | Arch Linux, en rolling release ; dépôts officiels, AUR et Flathub par-dessus |
| Noyau | `linux` d’Arch, `linux-firmware`, `sof-firmware`, microcode AMD et Intel |
| Init | systemd |
| Démarrage | GRUB en UEFI et BIOS ; média live via GRUB (UEFI) ou syslinux (BIOS) |
| Systèmes de fichiers | btrfs avec `snapper`, `snap-pac`, `grub-btrfs`, `btrfs-assistant` ; ou ext4 |
| Chiffrement | `cryptsetup` / LUKS ; le fichier de clé est placé dans l’initramfs pour que GRUB ne demande qu’une fois |
| Bureau | KDE Plasma dans la session live ; Hyprland + Quickshell (`uwsm`, `hypridle`, `hyprlock`) sur le système installé ; SDDM |
| Graphismes | Wayland, Xwayland, Mesa |
| Audio | PipeWire (compatible ALSA, PulseAudio et JACK), WirePlumber |
| Réseau | NetworkManager, iwd, BlueZ, `ufw` |
| Énergie et mémoire | `power-profiles-daemon`, `zram-generator` |
| Shell | fish avec l’invite starship, terminal `foot`, zsh disponible ; `btop`, `eza`, `ripgrep` |
| Paquets | `pacman`, `paru`, Flatpak et Sunshine Store comme interface unique |
| Thèmes | `matugen` dérive un schéma de couleurs du fond d’écran et l’applique au shell, au terminal et aux applications |
| Extras | KDE Connect, mascotte Sunshine et toolbox. Pas dans l’ISO : la prise en charge des AirPods (la vignette AirPods de Welcome propose d’installer `librepods`) |

### Les chiffres

| | |
| --- | --- |
| Paquets dans l’image live | 615 listés dans `profile/packages.x86_64` sur main, charge hors ligne comprise (l’image 13.4.8.1.18 avait une liste plus courte ; les images 13.4.8.1.19 portent celle-ci) ; Nix est retiré des Suns installées qui ne sont pas Nix |
| Paquets dans la charge utile Hyprland | 113 (`hyprland/packages.txt`), fournis comme dépôt hors ligne |
| Commandes et assistants Sunshine | 118 scripts `sunshine-*` dans `overlay/system`, `profile/airootfs` et la charge utile Hyprland, plus des outils empaquetés séparément |
| Recettes de paquets locaux | 74 `PKGBUILD` dans `pkgs/` |
| Image | SquashFS ; `xz` par défaut, `zstd` avec `ZSTD_LEVEL` (les versions utilisent 15) |

### L’apparence

Une palette chaude et sombre par défaut : de l’or sur un indigo profond, cinq thèmes (Sunrise, Noon, Ember, Dusk, Midnight) partagés par le bureau et le site web.

![Sunshine OS installed desktop with the Gate Dawn wallpaper](docs/screenshots/desktop-gate-dawn.png)

![Themes](docs/screenshots/themes.png)

Le thème global de Plasma inclut l’animation de démarrage Sunshine actuelle à neuf rayons.

![Sunshine OS Plasma splash preview](docs/previews/sunshine-theme/splash.png)

## Comment fonctionne l’installateur

L’installateur est Calamares avec les modules propres à Sunshine. `sunshine-install` copie le système live sur le disque hors ligne ; le travail supplémentaire est fait par les étapes `shellprocess` définies dans `profile/airootfs/etc/calamares/`.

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

La Starmap suit Users. Les Suns basées sur Arch affichent ensuite un choix de bureau principal, des lots facultatifs de DE/WM supplémentaires et Apps. Les valeurs par défaut des Suns et Moons démarrent sélectionnées ; les lots facultatifs peuvent être retirés, tandis que les dépendances obligatoires des applications restent verrouillées. Les bureaux et applications sélectionnés partagent un seul plan de paquets, et seul le bureau principal détermine la session par défaut et le profil Sunshine. Polaris démarre avec XFCE, la boîte à outils de pentest et la configuration BlackArch sélectionnés. Le curseur de stabilité de la version et le filtre en ligne/hors ligne lisent `pkgs/sunshine-starmap/install-methods.json`. Le catalogue d’applications résout les paquets pour Arch, NixOS ou Gentoo. Les sélections Nix natives d’Eirwen sont validées avant le partitionnement et écrites dans son `configuration.nix` simple ; L’installateur de Midra télécharge pendant l’installation le stage 3 de Gentoo à signature vérifiée. L’installateur enregistre ensuite les applications sélectionnées (`sunshineapps`), installe les paquets Arch choisis en empruntant le réseau du système live (`netup`, `packages`, `netdown`), enregistre le paquet `sunshine-base` fourni (`ownbase`), applique la Sun, les Moons et les lots d’applications cochés (`flavor`) et déplace les paquets préinstallés vers leurs vraies sources (`sources` ; hors ligne, cela attend la première mise à jour). Si une application de base de données est cochée, une page demande son mot de passe et n’en conserve que l’empreinte.

| Étape | Ce qu’elle fait |
| --- | --- |
| `shellprocess@cleanup` | `sunshine-post-install` retire du système cible les réglages de la session live (s’exécute dans le chroot, avant la création de l’utilisateur) |
| `shellprocess@hyprland` | `sunshine-hyprland-install` s’exécute depuis le système live (pas dans le chroot) : installe dans la cible la charge utile Hyprland — dotfiles, dépôt de paquets hors ligne et venv Python |
| `shellprocess@usershell` | `sunshine-set-shell` donne fish comme shell de connexion au nouvel utilisateur |
| `shellprocess@crypt` | `sunshine-crypt-setup` place le `/crypto_keyfile.bin` de Calamares dans l’initramfs pour que la phrase secrète ne soit demandée qu’une fois, par GRUB |
| `shellprocess@snapshots` | `sunshine-snapshots-setup` crée la configuration snapper pour `/`, les minuteurs de chronologie et de nettoyage, et un premier instantané |

## Éditions, dépôts et bureau Plasma

- **Suns et Moons.** La carte stellaire de l’installateur (« Choose your Sun ») propose les éditions : **Sol** (principale), **Sirius** (déclarative : Nix, `sunshine-declare`), **Betelgeuse** (une base façon SteamOS à l’apparence Sunshine : `/usr` en lecture seule, retour en arrière par instantanés, réinitialisation d’usine, session Steam Console), **Capella** (un environnement de développement : `sunshine-dev`), **Polaris** (XFCE à la confidentialité renforcée avec pare-feu en refus par défaut, routage par Tor, ponts et mode laboratoire ; XFCE et les lots pentest/BlackArch démarrent sélectionnés et peuvent être retirés) et **Canopus** (pour celles et ceux qui construisent Sunshine OS : `sunshine-hack`), **Eirwen** (NixOS comme système principal, installé depuis un `configuration.nix` simple avec des canaux Nix) et **Eliz(Y3l4Z-4V3T4)** (un bureau quotidien avec réparation guidée, récupération après mise à jour et prise en charge du retour en arrière). **Priorus** (stable, en ligne uniquement : Arch dessous, Portage dessus) et **Midra** (beta, en ligne uniquement : Gentoo depuis son stage 3 officiel avec KDE Plasma et une interface de style pacman pour Portage) sont sélectionnables dans la Starmap, tout comme **Temple**, une conversion de TempleOS en beta. Une Sun peut avoir des **Moons**, des cases à cocher à côté de sa description : Betelgeuse a Luna (travail), Io (jeux), Titan (développement), Europa (création de contenu), Ganymede (études), Triton (centre multimédia) et Antares (homelab et cloud) ; toute combinaison fonctionne. Toutes les Suns publiées se choisissent dans la Starmap au sein d’une seule ISO partagée ; Eirwen exige Calamares graphique pour que l’installateur puisse provisionner NixOS. Sirius et Eirwen ne téléchargent Nix que lorsqu’elles sont sélectionnées, et Eirwen récupère ses illustrations épinglées depuis le dépôt de fonds d’écran publié. Betelgeuse avec les sept Moons a été installée en mode BIOS dans une VM et a démarré. Les flavors sont des fichiers JSON dans `pkgs/sunshine-starmap/flavors/`, appliqués par `sunshine-flavor apply SUN --moons a,b` ; leurs textes traduits sont dans `pkgs/sunshine-starmap/flavors/i18n/<langue>.json` (l’anglais sert de repli) ; chaque Sun et Moon basée sur Arch a un petit paquet propre à Sunshine (`sunshine-edition-*`, `sunshine-moon-*`) ; Eirwen utilise le flux traditionnel de configuration et de canaux de NixOS. Chaque Sun publiée a un logo PNG transparent (disponible via `fastfetch --logo <sun>` ; `--logo SunshineOS` affiche le logo ASCII de l’installateur) et cinq fonds d’écran. Les Suns Arch utilisent `sunshine-art-<sun>` ; Eirwen récupère ses illustrations épinglées depuis [sunshineos-wallpapers](https://github.com/tak0dan/sunshineos-wallpapers) lorsqu’elle est sélectionnée. La source des illustrations se trouve dans ce dépôt. L’article sur les Suns est sur le site web. Canopus a un espace de travail de compilation : `components.toml` liste les pièces interchangeables (arbres d’overlay, catalogue d’applications, `sunshine-base`, `sunshine-update`, `sunshine-store`, Calamares ...), `sunshine-hack component swap` en remplace une localement, et `sunshine-hack vm` démarre le système de fichiers décompressé dans QEMU au lieu d’une ISO (voir `docs/CANOPUS.md`). Voir `docs/EDITIONS.md`. La version officielle est l’ISO partagée de la Starmap, pas une ISO distincte pour chaque Sun. `SUNSHINE_EDITION` ne sert qu’aux tests de développement isolés.
- **Nouveaux systèmes.** Eirwen installe NixOS comme système principal depuis le manifeste simple `nixos/eirwen/configuration.nix` avec un canal NixOS épinglé ; elle utilise un éditeur graphique pour le manifeste, son propre logo bleu-cyan et cinq fonds d’écran. Eliz(Y3l4Z-4V3T4) est une Sun Plasma basée sur Arch, rose et or, conçue pour rendre SunshineOS facile à utiliser, avec réparation guidée, points de récupération, prise en charge du retour en arrière, outils de bureau utiles et large choix de logiciels du quotidien. Toutes deux ont des logos PNG transparents distincts et cinq fonds d’écran. Les tests d’intégration complets avec Calamares et l’ISO pour ces Suns sont en cours.
- **Dépôts.** Upstream d’abord : un paquet qui existe en amont garde son nom en amont ; les noms `sunshine-*` sont réservés aux outils propres à Sunshine. `core`, `extra`, `multilib`, `chaotic-aur` et `[sunshine]` sont toujours actifs, dans cet ordre, et tout autre dépôt (Garuda, Athena OS, le vôtre) vient **après** `[sunshine]`, en gardant son ordre relatif, pour que rien n’y masque un paquet officiel ; un dépôt absent est ignoré, pas ajouté (les dépôts optimisés de CachyOS, qui remplacent volontairement ceux d’Arch, restent en tête). `sunshine-repo` maintient l’ordre (une seule implémentation, `repo_order.py` : `sunshine-repo order check|fix`) ; le programme de mise à jour, `sunshine-doctor`, l’analyse de santé, l’installateur et le convertisseur corrigent d’abord un mauvais ordre et le signalent. `sunshine-repos` ajoute des dépôts facultatifs à la demande (CachyOS, Athena OS, Garuda Linux, SteamOS) avec des clés de signature épinglées et un retour en arrière si la synchronisation de la base échoue. `sunshine-update` classe les miroirs avec `rate-mirrors`.
- **Famille de dépôts.** La famille de dépôts Sunshine (`sunshine-repo`, `sunshine-repo-gentoo`, `sunshine-repo-nix`, le canal alpha facultatif `sunshine-repo-testing` pour toutes les bases et les deux membres Arch facultatifs `sunshine-ferum`, avec les outils Rust, et `sunshine-sangvine`, avec ceux en Blood ; `ferum` et `sangvine` ont déjà des paquets signés : `repo-ferum-2026d`, `repo-sangvine-2026d` ; l’ordre des sources dépend de chaque Sun) : [docs/REPOSITORIES.md](docs/REPOSITORIES.md). `sudo sunshine-repo testing enable|disable|status [--dry-run]` active et désactive le dépôt alpha `[sunshine-testing]` ; il est désactivé par défaut.
- **Entrées de compilation.** `sunshine-base` et `sunshine-update` sont des paquets de ce dépôt (`pkgs/sunshine-base`, `pkgs/sunshine-update`) : `tools/stage-base.sh` prépare leurs sources depuis le checkout et la compilation normale des paquets les construit avec le reste, dans `repo/` (le dépôt `[sunshine]`). Les scripts de conversion qu’ils embarquent (`sunshine-converge` et d’autres) viennent du dépôt `sunshineos-repo` : `SUNSHINE_REPO_SRC` (par défaut `../sunshineos-repo`, sinon cloné dans `cache/`). `overlay/system` est l’unique source des outils partagés : `tools/sync-overlay.sh` la copie dans `profile/airootfs/` (la compilation le fait ; lancez-le avant les tests qui lisent le profil).
- **Bureau.** Le menu de démarrage est le lanceur d’applications standard de KDE. La session Plasma utilise le thème Sunshine Plasma 4.1.8, un widget de mise à jour dans la barre des tâches, le cadre de fenêtre et le style Kvantum ; les systèmes installés basculent à la prochaine connexion. À la connexion, la couleur Starmap de la Sun choisie est appliquée aux applications GTK, à Waybar, aux accents de Plasma et de GNOME, aux accents de COSMIC et aux bordures de focus des gestionnaires de fenêtres en mosaïque pris en charge. Sunshine ne met à jour que son bloc balisé de la configuration utilisateur et préserve les autres réglages. Les logos texte Fastfetch de Sol/SunshineOS font 24 colonnes de large (environ 30 % de moins) ; les logos image utilisent 20 colonnes en gardant leurs proportions. Les ressources sont publiées dans [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) par `tools/publish-assets.sh`.
- **Canaux de signature (2026).** Les nouvelles installations utilisent `repo-2026d` et `tools-2026d`, signés par 2026-D (`D529E172B85954614BE625CDA74372511A583EBA`). Son trousseau révoque 2026-C (`3C3DAF1291CF343D16E2C11C606C659613D69B87`). L’ancien canal `repo-2026c` reste inchangé ; les installations existantes qui s’y trouvent nécessitent une migration de confiance distincte car la phrase secrète de signature de 2026-C n’est pas disponible : voir [Un système installé qui ne peut plus se mettre à jour](#un-système-installé-qui-ne-peut-plus-se-mettre-à-jour).
- **Conception.** Les couleurs, la typographie, les espacements, les rayons, les ombres et le mouvement des nouvelles applications sont dérivés de formules (rotation de teinte OKLCH, échelle modulaire, rayon imbriqué = rayon extérieur − marge − bordure), pas choisis à la main. Les outils de soin suivent le système de conception v2 ([docs/tools-style.md](docs/tools-style.md)) : les jetons sont générés par `tools/design-tokens.py` et leur contraste est vérifié.
- **Interface des outils.** Tous les outils shell partagent `usr/local/lib/sunshine/ui.sh` (messages conviviaux, graphique ASCII pendant une étape, soleil en braille en cas de succès, et les listes de mots de chaque langue `uk.tsv`, `es.tsv`, `fr.tsv`, `de.tsv` dans `usr/share/sunshine/i18n/`) ; réglages dans `/etc/sunshine/tools.conf` (`language=auto|uk|es|fr|de|en`).

## Les outils Sunshine

Un problème ? Commencez par le [guide de premiers secours](docs/fr/FIRST-AID.md) ([English](docs/FIRST-AID.md), [українською](docs/FIRST-AID.uk.md), [en español](docs/es/FIRST-AID.md)).

![System tools](docs/screenshots/tools.png)

| Commande | Rôle |
| --- | --- |
| `sunshine-upgrade` | Met à niveau sur place un Sunshine OS installé depuis le système live, en gardant `/home`, les paquets choisis et les utilisateurs |
| `sunshine-preflight`, `sunshine-mirrors`, `sunshine-pacman-guard` | Vérifications avant une mise à jour, classement des miroirs avec sauvegardes, contrôles de sécurité autour des transactions pacman |
| `sunshine-handoff`, `sunshine-evolution` | Déplacent les composants préinstallés vers leurs vraies sources ; migrent un système basé sur Arch vers le Sunshine OS actuel |
| `sunshine-toolbox`, `sunshine-unison` | Outils de maintenance en file d’attente ; un seul jeu de réglages pour plusieurs bureaux |
| `sunshine-doctor` | Contrôle de l’identité, du gestionnaire de paquets, du bureau, des fichiers de démarrage, des services et des points de restauration. `--fix` répare ce qui peut l’être sans risque et ne supprime jamais vos paquets ni vos fichiers ; `--quiet` n’affiche que les problèmes |
| `sunshine-health` | Un rapport qui liste chaque contrôle (70, dans les catégories paquets, dépôts, démarrage, stockage, système de fichiers, mémoire, système, graphique, réseau et Sun) avec ce qu’il examine, pourquoi il compte, les preuves trouvées et le raisonnement ; les contrôles qui ne s’appliquent pas disent exactement pourquoi (`no NVIDIA GPU detected`). `list`, `run ID`, `explain ID`, `--issues`, `--json`. `--fix` crée un point de restauration, exécute les réparations listées (`--dry-run` montre les commandes), essaie les réparations de chaque problème comme une échelle ordonnée, revérifie après chaque échelon, termine par des commandes manuelles exactes quand rien n’a marché et affiche ce qui reste ouvert et pourquoi. Catégorie système de fichiers : compteurs de périphérique Btrfs, scrub, allocation, quotas, instantanés ; état ext4/XFS/FAT ; fragmentation avec une estimation du risque de défragmentation ; SMART/NVMe ; erreurs d’E/S du journal du noyau ; contrôles hors ligne depuis le système de secours (`--deep`). Réécrit de zéro pour Sunshine OS (version 2.1.0, sans code repris d’un autre outil) ; GPL-3.0-or-later |
| `suspcheck` | Vérifie les paquets AUR avant la compilation ; s’accroche à paru (`PreBuildCommand`) et à yay. Utilise URLhaus, HaGeZi, Phishing.Database, la liste des paquets détournés d’Arch et des listes de sanctions ; demande avant les compilations risquées et bloque les pires. Version 2.0.0 ; dépôt `tak0dan/suspcheck` |
| `sunshine-rescue` | Depuis la session live : trouve le système installé (LUKS, btrfs `@`, ext4, XFS), le monte comme le fait fstab et répare la base de paquets, le noyau, l’initramfs, GRUB et fstab ; réinitialisation de mot de passe, fsck, chroot |
| `sunshine-toolsync` | Récupère les outils les plus récents depuis [sunshine-tools](https://github.com/tak0dan/sunshine-tools) (manifeste signé, SHA-256 par fichier, retour en arrière) ; `sunshine-update` le lance en premier |
| `sunshine-kernel` | Plusieurs noyaux côte à côte (linux, lts, zen, hardened, CachyOS ...) : installer, retirer, entrée de démarrage par défaut |
| `sunshine-performance` | Un seul interrupteur pour zram, sysctl, ordonnanceurs d’E/S, earlyoom, ananicy, TRIM, limites du journal ; `bench` affiche les chiffres |
| `sunshine-gaming` | Pile graphique pour le GPU détecté, Steam, Proton, Lutris, Gamemode, MangoHud, Gamescope et réglages |
| `sunshine-drivers` | Détecte le matériel et installe les pilotes : NVIDIA (modules ouverts, DKMS pour chaque noyau, réglages Wayland, PRIME), Wi-Fi Broadcom, assistants pour portables, outils invités |
| `sunshine-desktops` | Installe GNOME, Xfce, Cinnamon, MATE, Budgie, LXQt, COSMIC, i3, Sway, Hyprland, niri, Openbox, Qtile, bspwm ou Awesome à côté de Plasma |
| `sunshine-snapshot` | Points de restauration avec un backend par système (snapper sur btrfs, timeshift sur ext4 et autres) : lister, créer, supprimer, restaurer |
| `sunshine-boot-repair` | Reconstruit l’initramfs, vérifie l’image du noyau, régénère GRUB et son menu sur un système installé |
| `sunshine-fix-pacman` | Supprime les verrous obsolètes, répare un trousseau cassé, classe les miroirs, reconstruit les bases endommagées, répare l’assistant AUR ; chaque étape dit ce qui s’est réellement passé |
| `sunshine-cleanup` | Libère de l’espace disque : anciens fichiers de paquets, paquets inutilisés (demande avant), anciens journaux, anciens points de restauration |
| `sunshine-update` | Point d’entrée graphique de la mise à jour complète : système, AUR, Flatpak, migrations et contrôle d’état. Affiche le logo de la Sun dans fastfetch standard et fusionne les fichiers de configuration modifiés dans nano (ou meld/kdiff3) |
| `sunshine-update-notifier`, `sunshine-update-check` | Minuteur utilisateur qui recherche les mises à jour ; l’état pilote le widget de mise à jour de la barre des tâches (point rouge : mises à jour de paquets ; flèche de téléchargement : une nouvelle version, des mises à jour du dépôt Sunshine ou plus de 50 paquets) |
| `sunshine-diagnose` | Diagnostic complet du système écrit dans `~/Sunshine-Diagnostics` (les 20 plus récents sont conservés), 10 minutes après chaque connexion graphique et après chaque mise à jour |
| `sunshine-restore-visuals` | Récupère les thèmes et configurations visuelles depuis [sunshineos-assets](https://github.com/tak0dan/sunshineos-assets) et les applique ; hors ligne, il applique ceux qui sont installés et dit ce qui manque |
| `sunshine-declare` | Sirius uniquement : fait correspondre le système à `/etc/sunshine/declarative.toml` (paquets pacman, paquets Nix, services) |
| `sunshine-identity` | Maintient `os-release`, `lsb-release`, `issue` et `motd` en Sunshine OS ; un hook pacman le lance après chaque mise à jour de `filesystem` |
| `sunshine-migration` | Déplace un système entre Suns (base Arch), construit une Sun personnalisée à partir de modules ou ne change que l’apparence ; un plan lisible d’avance, un point de restauration, un journal qui survit à une interruption et l’annulation. Dépôt [sunshine-migration](https://github.com/tak0dan/sunshine-migration), notes dans [docs/SUNSHINE-MIGRATION.md](docs/SUNSHINE-MIGRATION.md). Intégré à `sunshine-base` depuis 0.9-108 (avant : paquet de `repo-2026d`/`tools-2026d`, remplacé par base) ; construit aussi des Suns personnalisées à partir de modules de plusieurs Suns, avec nom, couleurs et logo propres |
| `sunshine-care-show` | Affiche un flux d’événements ou un résultat comme chronologie de premiers secours et résumé (`--report` omet les données personnelles) ; `sunshine-health --json \| sunshine-care-show --health` fonctionne sans le moteur et le dit. Intégré à `sunshine-base` depuis 0.9-108 (avant : paquet de `repo-2026d`/`tools-2026d`, remplacé par base) ; construit aussi des Suns personnalisées à partir de modules de plusieurs Suns, avec nom, couleurs et logo propres |
| `sunshine-info` | Informations système à coller dans une demande d’assistance |
| `sunshine-prompt` | Change le style de l’invite du terminal (`tokyo` ou `pastel`) |
| `sunshine-term`, `sunshine-session` | Terminal avec l’animation de démarrage Sunshine, puis fastfetch, puis votre shell |
| `sunshine-session-notice` | Si Hyprland ne peut pas démarrer (par exemple dans VirtualBox), Plasma démarre à la place et vous dit pourquoi |

### Le cadre de soin du système

Les outils de mise à jour, de santé et de réparation fonctionnent comme un seul cadre derrière une seule porte, `sunshine-care`. Conception : [FRAMEWORK-SPEC](docs/FRAMEWORK-SPEC.md) ; selfheal, bootstrap et hooks : [FRAMEWORK-AUTOMATION](docs/FRAMEWORK-AUTOMATION.md) ; comparaison avec d’autres systèmes : [FRAMEWORK-PARITY](docs/FRAMEWORK-PARITY.md) ; les mots et la chronologie de premiers secours : [CARE-UX](docs/CARE-UX.md) ; l’apparence : [tools-style](docs/tools-style.md) ; tests : [FRAMEWORK-TESTS](docs/FRAMEWORK-TESTS.md).

- **Publié pour les systèmes installés le 2026-12-25 (`repo-2026d` avec 92 paquets et `tools-2026d` 2026.12.25.1176, tels que `sunshine-update` les livre ; pas dans l’ISO 13.4.8.1.18) :** `sunshine-health` 2.1.0 avec une échelle ordonnée de stratégies de réparation pour chaque problème (le dernier échelon est toujours manuel, avec les commandes exactes) et les contrôles `restart-needed` et `reboot-pending` ; les échelles de `sunshine-update` (attente du verrou, bascule de miroir, réparation du trousseau, paquets retenus, reprise après une interruption, garde contre la mise à jour partielle, paquet hors ligne, politique sans surveillance, `--repair`) ; `sunshine-selfheal` (compare les outils à des manifestes d’intégrité et restaure ce qui manque ou a changé depuis le cache de pacman, les dépôts ou une copie incluse), le bootstrap par lequel commence chaque outil, `hook-run` (chaque hook pacman et chaque unité passe par lui avec un délai et un journal et sort toujours avec 0) et les hooks et minuteurs générés ; la chronologie de premiers secours (`care_ui.py`, `sunshine-care-show`) avec des mots en ukrainien, espagnol et français ; le système de conception v2 avec le nouvel aspect du terminal et de Qt ; un banc d’injection de pannes (`test/fault/run-all.sh`, 13 scénarios ; [FRAMEWORK-TESTS](docs/FRAMEWORK-TESTS.md) liste 64 vérifications réussies et 5 lacunes connues, telles qu’écrites là-bas et non relancées pour ce README).
- **Le moteur** vit dans son propre dépôt, [sunshine-care](https://github.com/tak0dan/sunshine-care) (version 0.1.0) : la porte d’entrée aiguille `check`, `update`, `restore` et `selfheal` vers les outils ci-dessus, avec un petit moteur d’échelles de réparation derrière. Il est empaqueté (`pkgs/sunshine-care`, requis par `sunshine-base`) et publié dans `repo-2026d` (sunshine-care 0.1.0) : un système installé reçoit la commande `sunshine-care` avec `sunshine-update` ; l’ISO 13.4.8.1.18 ne l’inclut pas.
- **Pas encore :** `kernel-keep`, `post-initramfs-verify`, `post-boot-entry`, les unités de notification utilisateur et la source de restauration du canal Sunshine (listés dans FRAMEWORK-AUTOMATION) ; les tests de pannes qui demandent une VM (un vrai démarrage raté après une mise à jour, un vrai `mkinitcpio`, réparation de l’ESP, `grub-install`) n’ont pas été exécutés ; un flux de correctifs signé n’est qu’une proposition.
- **Aussi dans main depuis le 2026-12-24 :** GRUB a les entrées **Éteindre**, **Redémarrer** et **Paramètres du micrologiciel UEFI**, dans le menu live et sur les systèmes installés (`90_sunshine_power`, fourni par `sunshine-base` ; l’entrée du micrologiciel n’existe que là où GRUB peut l’ouvrir, donc une machine BIOS n’en a pas) ; vérifié par `test/test_boot_menus.py`, pas sur du matériel réel. `sunshine-base` n’agit que sur un système Sunshine : un marqueur (`/var/lib/sunshine/flavor`) conditionne ses hooks, ses scripts `grub.d` et ses changements de l’écran de connexion et du chien de garde, donc un système converti ou étranger n’est pas touché (dans `sunshine-base` 0.9-99, publié). L’installateur texte efface chaque boîte de dialogue à sa fermeture (un test d’écran par pty le couvre) et garde le terminal pour les graphiques de progression. Ces parties de l’image seront dans la prochaine ISO ; l’ISO n’est pas encore publiée. Le convertisseur qui transforme un autre système basé sur Arch en SunshineOS, [sunshineos-repo](https://github.com/tak0dan/sunshineos-repo), utilise maintenant le vrai canal signé, enregistre ce qu’il change et a `--undo` ; son propre README dit ce qui a été vérifié ou non.

### Points de restauration

`snapper` prend des instantanés chronologiques, `snap-pac` encadre chaque mise à jour de paquets par un instantané *pre* et un instantané *post*, et `grub-btrfs` les liste comme entrées démarrables dans le menu GRUB. Quelque chose s’est cassé ? Redémarrez, choisissez « Sunshine OS snapshots » dans le menu de démarrage, puis restaurez depuis Btrfs Assistant.

### Protection de l’identité

Une mise à jour ordinaire du paquet `filesystem` d’Arch remettrait le système en « Arch Linux ». Le hook pacman `sunshine-identity` rétablit l’identité Sunshine OS, de sorte que `fastfetch`, `os-release` et l’écran de connexion restent corrects.

### Sunshine Store

Une seule application pour pacman, l’AUR et Flatpak. Les paquets installés sont marqués et les sources sont distinguées par couleur. Source : [tak0dan/sunshine-store](https://github.com/tak0dan/sunshine-store).

## Un système installé qui ne peut plus se mettre à jour

Les systèmes installés depuis une ISO de 2026 (`sunshine-base` 0.9 ou plus récent) peuvent rester bloqués sur l’un de trois points, car la clé de signature, le canal de paquets et les fichiers écrits par la synchronisation des outils ont évolué après leur installation :

| Ce que dit `sunshine-update` | Ce qui ne va pas |
|---|---|
| `not a good signature by a trusted key`, `the manifest signature is not valid: refusing this release` | le système ne fait confiance qu’à d’anciennes clés de signature (clé 2026 antérieure à 2026-D) et la version actuelle est signée par 2026-D |
| `cannot resolve "sunshine-starmap>=..." a dependency of "sunshine-base"` | un paquet mis à jour depuis sa propre source est plus ancien que ce que demande le paquet de base (`sunshine-base` 0.9-50 et suivants ne demandent aucune version minimale) |
| `sunshine-base: /usr/share/... exists in filesystem` | les fichiers que la synchronisation des outils a installés en simples copies appartiennent maintenant au paquet `sunshine-base`, et l’ancien programme de mise à jour ne peut pas les reprendre |

**La solution tient en un script.** Il n’a besoin que de ce qu’un tel système possède déjà (bash, curl, gnupg, pacman, repo-keys) :

```sh
curl -fsSLO https://raw.githubusercontent.com/tak0dan/SunshineOS/main/tools/sunshine-recover.sh
bash sunshine-recover.sh --check      # read only: shows the three facts above for this system
sudo bash sunshine-recover.sh         # fixes it (asks once), then runs sunshine-update
```

Ce qu’il fait, dans cet ordre, en s’arrêtant à la première étape qui échoue :

1. **Confiance.** Télécharge la clé publique du canal actuel via HTTPS et ne l’accepte que si son empreinte complète est exactement
   `D529E172B85954614BE625CDA74372511A583EBA` (2026-D). L’épingle dans `/etc/repo-keys/sunshine.pins`, puis laisse `repo-keys` vérifier l’historique signé des clés et la
   base du dépôt. Si cela échoue, l’épinglage est de nouveau retiré. Comparez l’empreinte ci-dessus à celle des versions du projet avant de l’exécuter.
2. **Canal.** Pointe `[sunshine]` dans `/etc/pacman.conf` vers `repo-2026d` (l’ancien fichier est conservé sous `pacman.conf.pre-recover`) et actualise les bases.
3. **Mise à niveau.** Installe `sunshine-keyring` (il apporte le nouveau `channels.conf` et les épinglages, donc cela n’a plus jamais à être refait), puis lance la mise à niveau complète. Les seuls fichiers
   qu’il écrase sont de simples copies de fichiers de `sunshine-base` ou `sunshine-keyring` qu’aucun paquet ne possède ; tout autre conflit l’arrête avec la liste.
4. **Mise à jour.** Lance `sunshine-update`.

Faites la même chose à la main si vous préférez : récupérez `sunshine.gpg` depuis la version `repo-2026d`, vérifiez son empreinte avec `gpg --show-keys`, ajoutez l’empreinte à
`/etc/repo-keys/sunshine.pins`, lancez `sudo repo-keys sync --name sunshine --url https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d --populate-trusted /usr/share/pacman/keyrings/sunshine-2026-trusted`,
remplacez la ligne `Server =` de `[sunshine]` par la même adresse, puis `sudo pacman -Syu`.

Si le script s’arrête malgré tout, rien n’a été supprimé : ses dernières lignes disent quelle étape et pourquoi. Les systèmes de l’ancien canal `repo-2026c` passent par le même script.
Branchez d’abord le chargeur ; une mise à niveau de paquets interrompue à mi-chemin est la seule chose que rien ici ne peut réparer.

Les versions récentes de `sunshine-update` traitent aussi ces cas d’elles-mêmes : elles actualisent les clés de signature avant les outils, font confiance à la clé actuelle via
`sunshine-trust-repair` (une récupération épinglée et vérifiée), écartent les paquets aux dépendances cassées et les listent à la fin, demandent avant d’arrêter un gestionnaire de paquets
en cours d’exécution et reprennent les simples copies de fichiers de `sunshine-base`. Le script ci-dessus est destiné aux systèmes dont le programme de mise à jour est antérieur.

## Compilez-le vous-même

Nécessite : Docker (votre utilisateur dans le groupe `docker`), `git`, `rsync`, environ 30 Go de disque libre (la compilation avertit sous 25 Go ; une compilation laisse 15 Go de données de travail dans un volume Docker) et une connexion réseau. Rien n’est installé ni modifié sur l’hôte.

```sh
git clone https://github.com/tak0dan/SunshineOS
cd SunshineOS
./make-iso.sh          # clean checkout -> ISO in out/ (resumes where it stopped if re-run)
./make-iso.sh --clean  # rebuild image, AUR packages and the Hyprland payload from scratch
```

`make-iso.sh` exécute ces étapes, dont chacune peut aussi être lancée séparément :

| étape | script | résultat |
|------|--------|--------|
| 1. image du constructeur | `docker build -t sunshineos-builder .` | Conteneur Arch avec archiso |
| 2. paquets AUR | `build-aur.sh` (liste issue de `tools/aur-list.sh`) | dépôt pacman local dans `repo/` |
| 3. charge utile Hyprland | `tools/import-end4.sh`, `tools/build-venv.sh` | dotfiles, dépôt de paquets hors ligne et venv Python dans `profile/airootfs/usr/share/sunshine/hyprland/` |
| 4. l’ISO | `build.sh` | `out/*.iso` |

Certains paquets de `profile/packages.x86_64` et de `hyprland/packages.txt` ne sont pas dans les dépôts officiels. `tools/aur-list.sh` détermine lesquels, et `build-aur.sh` les compile depuis l’AUR (ou depuis `pkgs/<name>/PKGBUILD` quand il y en a un local). Les paquets et téléchargements sont mis en cache dans `cache/` (modifiable avec `SUNSHINE_CACHE`) ; les journaux vont dans `logs/`. Les scripts rendent toute la sortie à votre propre utilisateur, donc `sudo` n’est pas nécessaire.

Si une dépendance AUR disparaît en amont, ajoutez un remplaçant à `DEAD_DEP` en haut de `make-iso.sh` (ou corrigez le `PKGBUILD` dans `pkgs/`).

### Compiler avec Docker Compose

`docker/` compose l’ISO à partir de sources fraîchement récupérées et la teste en la démarrant ; voir [docker/README.md](docker/README.md).

### Tester avant la compilation lente

Une ISO de version prend bien plus de temps qu’une compilation de test à cause de sa compression. La plupart des problèmes apparaissent sans elle :

```sh
FAST=1 ./build.sh     # test image, light compression, written to out/fast/
test/smoke.sh         # boots it headless in QEMU with no network (about 3 minutes)
```

`test/smoke.sh` vérifie que le système démarre et se stabilise hors ligne, qu’il n’y a aucune unité en échec, que les fichiers des paquets ont gardé leurs permissions, que D-Bus, NetworkManager et le gestionnaire d’affichage fonctionnent et que la session de bureau démarre (capture dans `test/tmp/smoke/`). Lancez-le avant chaque compilation de version. Les autres scripts de `test/` démarrent l’ISO dans QEMU en UEFI ou BIOS, attachent des disques jetables et pilotent l’installateur.

## Publication

Le téléchargement principal est la distribution Cloudflare via GitHub Releases. Un moteur JavaScript uniquement navigateur sur le site web est la voie secondaire : il récupère et assemble les parties publiées dans la page, bien que les règles CORS du navigateur puissent le bloquer sur certains réseaux. Les scripts de téléchargement par plateforme sont la voie tertiaire.

```sh
tools/release-github.sh     # split out/*.iso into parts and create the GitHub Release (DRY=1 to preview)
SITE_DIR=<clone of the site repo> DOWNLOAD_URL=<Worker URL> JSON_ONLY=1 tools/release-github.sh   # write the release into the site's release.json
```

- `worker/iso-download.js` est le code du Worker (à déployer dans le tableau de bord Cloudflare ; il lit le `release.json` du site).
- Le nom publié est `SunshineOS_<D>.<M>.<months>.<big>.<small>_<Release|Beta|Testing>_<date>.iso` : `<D>.<M>` et `<months>` viennent d’une date d’ancrage de numérotation conservée dans un fichier local `ANCHOR` ignoré par git (`<D>.<M>` en est le jour et le mois, `<months>` le nombre de mois entiers jusqu’à la date de la version) ; `<big>.<small>` sont les compteurs de génération du fichier `VERSION` ; le canal est `Release` sauf si `SUNSHINE_CHANNEL=Beta|Testing`. Seuls les fichiers `Release` sont servis par le bouton de téléchargement.
- **Suns.** La distribution publiée est une seule ISO partagée avec toutes les Suns sélectionnées via la Starmap. Une ISO distincte pour une Sun peut être construite pour diagnostiquer l’installateur de façon isolée, mais c’est un artefact de test privé qui n’est pas publié. La maturité de la version s’exprime par le canal de l’ISO partagée (`Release`, `Beta` ou `Testing`).
- Le site web liste l’ISO partagée de la Starmap et ses profils de compression. Le moteur uniquement navigateur et les scripts par plateforme sont d’autres moyens de récupérer ces mêmes parties publiées.
- Pour joindre les parties à la main : `cat SunshineOS_*.iso.part* > SunshineOS.iso`, puis `sha256sum -c` avec le fichier `.sha256`.
- Le site web lit `release.json`, donc la version, le nom de fichier, l’architecture et la taille de son bouton correspondent toujours à la version la plus récente.

## Organisation du dépôt

| Chemin | Rôle |
| --- | --- |
| `profile/` | Le profil archiso : `packages.x86_64`, `profiledef.sh`, `pacman.conf`, configurations de démarrage (`grub/`, `syslinux/`, `efiboot/`) et `airootfs/` (les fichiers du système live) |
| `profile/airootfs/usr/local/bin/` | Les commandes Sunshine et les étapes de l’installateur |
| `profile/airootfs/etc/calamares/` | Configuration, modules et habillage de l’installateur |
| `hyprland/` | Liste de paquets de la charge utile Hyprland |
| `overlay/` | La source de vérité des fichiers posés sur le système : `system/` (copié dans `profile/airootfs/` par `tools/sync-overlay.sh` à chaque compilation ; les copies ne sont pas suivies), `skel/` (les réglages de l’utilisateur par défaut), `sirius/` (uniquement pour l’édition Sirius) |
| `pkgs/` | `PKGBUILD` des paquets locaux, dont les éditions (`sunshine-edition-*`), les Moons (`sunshine-moon-*`), la carte stellaire (`sunshine-starmap`) et la compilation de Calamares avec les modules Sunshine (construite depuis la version upstream) |
| `catalogue/` | Le catalogue d’applications (`apps.toml`) et ses textes traduits (`i18n/<langue>.toml`) |
| `branding/` | Logos, icônes, fonds d’écran, sources du thème GRUB |
| `build.sh`, `make-iso.sh`, `build-aur.sh`, `Dockerfile` | La compilation en conteneur |
| `sunshineos-wsl-build.sh` | Constructeur du système de fichiers racine WSL 2 : paquets de `profile/`, overlays de `overlay/`, sortie `sunshineos.rootfs.tar.zst` |
| `tools/` | Scripts d’import, de génération d’illustrations, de venv et de publication |
| `test/` | `vbox.sh` (une VM de test VirtualBox que vous et les scripts utilisez ensemble : fenêtre plus contrôle de l’invité, SSH et presse-papiers partagé), `static.sh` (à lancer avant chaque compilation ; nécessite des copies de `sunshine-keyring` et `sunshineos-repo`, définissez `SUNSHINE_KEYRING_SRC` et `SUNSHINE_REPO_SRC` : accord du canal de signature, syntaxe shell, démarrage des applications Python, pas de `tr` masqué, pas de `$variables` dans les commandes de Calamares, pas de dérive entre `overlay/system` et `profile/airootfs`), `wsl-static.sh` (syntaxe et simulation sans privilèges du constructeur WSL), ainsi que des tests de démarrage, d’installation et de fumée avec QEMU et des disques jetables |
| `worker/` | Cloudflare Worker qui sert l’ISO comme un seul fichier |

Le site web se trouve dans [tak0dan/sunshineos-site](https://github.com/tak0dan/sunshineos-site). La configuration Hyprland vient de [Sunshine_end4_Dots](https://github.com/tak0dan/Sunshine_end4_Dots), basé sur [dots-hyprland d’end-4](https://github.com/end-4/dots-hyprland).

## Licences

- **Code :** GPL-3.0-or-later ([LICENSE](LICENSE)).
- **Service réseau** (`worker/`, le Worker de téléchargement) : AGPL-3.0-or-later ([worker/LICENSE](worker/LICENSE)).
- **Images** et autres éléments graphiques : [SunshineOS Image License](https://github.com/tak0dan/sunshine-plasma-theme/blob/main/usr/share/licenses/sunshine-plasma-theme/WALLPAPERS-LICENSE), et non les licences du code.
- Les éléments tiers conservent les licences et mentions de leurs propriétaires.

---

## Stay with Ukraine

[![#StayWithUkraine](https://img.shields.io/badge/%F0%9F%87%BA%F0%9F%87%A6-%23StayWithUkraine-0057b7?style=for-the-badge&labelColor=ffd700)](https://unitedhelpukraine.org/how-you-can-help/)

<img src="docs/img/ukraine.svg" alt="L’Ukraine, pays du créateur, a été envahie par la russie en 2014 puis de nouveau, à grande échelle, en 2022. La guerre continue. #russiaIsATerroristState" width="100%">

[Boutcha](https://en.wikipedia.org/wiki/Bucha_massacre) · [Irpin](https://en.wikipedia.org/wiki/Battle_of_Irpin) · [Crimée](https://en.wikipedia.org/wiki/Annexation_of_Crimea_by_the_Russian_Federation) · [Donetsk et Louhansk](https://en.wikipedia.org/wiki/War_in_Donbas) · [Tatars de Crimée](https://en.wikipedia.org/wiki/Deportation_of_the_Crimean_Tatars) · [Enfants enlevés](https://en.wikipedia.org/wiki/Deportation_of_Ukrainian_children_to_Russia) · [Crimes de guerre](https://en.wikipedia.org/wiki/Russian_war_crimes) · [L’invasion à grande échelle](https://en.wikipedia.org/wiki/Russian_invasion_of_Ukraine)

**[Comment vous pouvez aider →](https://unitedhelpukraine.org/how-you-can-help/)**

<p align="center"><b>#StayWithUkraine</b> &nbsp;·&nbsp; <b>#russiaIsATerroristState</b></p>
