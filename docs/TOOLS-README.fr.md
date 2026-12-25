[English](README.md) | [Українська](README.uk.md) | [Español](README.es.md) | [Français](README.fr.md)

# sunshine-tools

Les outils de [Sunshine OS](https://github.com/tak0dan/SunshineOS), disposés exactement comme ils sont installés (`usr/local/bin/...`).
Chaque système Sunshine OS les récupère avec `sunshine-toolsync`, que `sunshine-update` exécute en premier : un outil de réparation corrigé aujourd'hui fonctionne sur
tous les systèmes installés demain, sans nouvelle ISO et sans attendre un paquet.

| Outil | Ce qu'il fait |
|------|--------------|
| `sunshine-update` | met à jour le système, l'AUR, Flatpak (et Nix sur Sirius) ; classe les miroirs ; récupère d'abord les outils les plus récents |
| `sunshine-doctor` | vérifie l'identité, le gestionnaire de paquets, le démarrage, le disque, les services, les instantanés ; `--fix` répare ce qui est sûr ; `--json` liste chaque constat avec une gravité (critical/high/low/info, sunshine-health fusionné) ; `--before-update` est ce que le programme de mise à jour exécute en premier (code 3 seulement pour critical) |
| `sunshine-rescue` | depuis la **session live** : trouve le système installé (LUKS, btrfs `@`), le monte et répare la base de données des paquets, le noyau, l'initramfs, GRUB, fstab ; réinitialise les mots de passe ; fsck ; chroot |
| `sunshine-fix-pacman` | répare pacman : verrous, trousseau de clés, miroirs, bases de données, l'assistant AUR |
| `sunshine-fix` | un domaine à la fois (`network audio display gpu storage`) et préréglages de réparation (`keyring reset-audio reinstall-native fullfix reset-snapper`) : chacun affiche son plan et nécessite `--yes` ou un oui tapé ; `reset-snapper` nécessite son propre mot |
| `sunshine-interventions` | correctifs préalables à la mise à jour pour les pannes connues ; les fichiers arrivent avec la publication signée des outils, s'exécutent une fois après un point de restauration, seulement quand le manifeste signé les liste (`run`, `list`, `--dry-run`) ; format dans `usr/share/sunshine/interventions.d/README` |
| `sunshine-conflicts` | anticipe les conflits de `pacman -Su` et ne répond qu'aux paires du `pacman-replaces.tsv` signé (`--ask 4`) ; une paire inconnue n'obtient jamais de réponse |
| `sunshine-support` | le rapport de support expurgé ; `--forum` affiche un bloc ```, `--upload` l'envoie à `support_paste_url` (https, aucun par défaut) après un aperçu et un oui tapé |
| `sunshine-downgrade` | revient à une version plus ancienne d'un paquet : le cache d'abord, puis l'Arch Linux Archive (signature vérifiée), point de restauration d'abord |
| `sunshine-boot-repair` | réparation de GRUB et de l'initramfs sur le système en cours d'exécution |
| `sunshine-kernel` | plusieurs noyaux côte à côte (linux, lts, zen, hardened, CachyOS ...), entrée par défaut, suppression |
| `sunshine-performance` | un seul interrupteur pour zram, sysctl, ordonnanceurs d'E/S, earlyoom, ananicy, TRIM, journal ; `bench` montre les chiffres |
| `sunshine-gaming` | pile graphique pour le GPU détecté, Steam, Proton, Lutris, Gamemode, MangoHud, Gamescope, réglages |
| `sunshine-desktops` | installe KDE, GNOME, Xfce, Cinnamon, MATE, Budgie, LXQt, COSMIC, i3, Sway, Hyprland, niri, Openbox, Qtile, bspwm, Awesome à côté de Plasma |
| `sunshine-sddm-theme` | sélectionne le thème de connexion Sunshine de SDDM dans un drop-in, laisse la connexion automatique et les sessions tranquilles, `undo` remet l'ancien |
| `sunshine-welcome`, `sunshine-apps` | points d'entrée graphiques |

Les points de restauration (`sunshine-snapshot`) et la boîte à outils (`sunshine-toolbox`) sont des paquets distincts dans `[sunshine]`, pas des fichiers de ce dépôt.
Ce dépôt est généré : modifiez ce texte dans `docs/TOOLS-README.md` du dépôt Sunshine OS.

## Comment fonctionne une publication

`tools/publish-tools.sh` dans le dépôt Sunshine OS rassemble les fichiers, écrit `manifest.json` (version + SHA-256 et mode de chaque fichier)
et signe le manifeste et l'archive (`--build`, avec le répertoire de clés donné en paramètre) ; `--publish` remplace les ressources de la publication
`tools-2026d`. `sunshine-toolsync update` télécharge le manifeste, vérifie la signature avec `repo-keys` par rapport aux clés auxquelles ce système fait confiance
actuellement (épingles du paquet `sunshine-keyring` et déclarations de clés acceptées), et n'installe un fichier
que si son SHA-256 correspond au manifeste signé **et** que son chemin est l'un des chemins Sunshine. Les fichiers modifiés sont sauvegardés
(`/var/lib/sunshine/tools-backup`) pour que `sunshine-toolsync rollback` remette les précédents.

Convertir n'importe quel système Arch : ajoutez le dépôt `[sunshine]` depuis [sunshineos-repo](https://github.com/tak0dan/sunshineos-repo), installez `sunshine-base`
(ou exécutez `sunshine-converge`), puis `sunshine-update` garde les outils à jour.

`sunshine-converge --convert` sélectionne aussi le thème de connexion Sunshine de SDDM, dans un drop-in sous `/etc/sddm.conf.d/` qui ne contient que
`[Theme] Current=sunshine`. La connexion automatique, le répertoire des sessions et tous les autres réglages de connexion sont laissés intacts. Si un autre thème avait été choisi,
son fichier est d'abord copié vers `<file>.pre-sunshine`. Annulez le changement avec `sudo sunshine-sddm-theme undo` (ou supprimez
`/etc/sddm.conf.d/zz-sunshine-theme.conf`) ; l'ancien thème revient avec la sauvegarde.

La publication précédente `tools` reste telle quelle, pour les systèmes qui font encore confiance à la clé précédente ; ils passent à la nouvelle par une mise à jour de paquet.

## Licence

Code : GPL-3.0-or-later ([texte](https://github.com/tak0dan/SunshineOS/blob/main/LICENSE)). Le matériel tiers conserve ses propres mentions.

## Rapports de travail

Chaque action sur ces outils est consignée dans [WORK_REPORTS.md](https://github.com/tak0dan/SunshineOS/blob/main/docs/WORK_REPORTS.md), et les nouveaux rapports y sont écrits.
Chaque rapport est un en-tête `[Device]-[git local name]-[email]-[user]-[date]-[task]-[commit message]:` suivi d'une description détaillée, des tests, des résultats, des dépendances, des étapes suivantes (le cas échéant) et de notes supplémentaires.
