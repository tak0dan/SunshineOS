[English](../FIRST-AID.md) · [Українська](../FIRST-AID.uk.md) · [Español](../es/FIRST-AID.md) · Français

# Quelque chose ne va pas. Que faire ?

Toutes les commandes ci-dessous existent dans Sunshine OS et ont été exécutées dans une machine virtuelle. Commencez par le haut ; arrêtez-vous quand le problème a disparu.

| Situation | Faites ceci |
|---|---|
| **L’ordinateur ne démarre pas** (écran noir, erreur GRUB, « no initramfs ») | Démarrez sur la clé USB Sunshine OS et choisissez « session live ». Ouvrez la fenêtre Welcome et cliquez sur **Repair an installed system** (ou lancez `sudo sunshine-rescue repair`). Il trouve votre système, vérifie le disque, reconstruit les fichiers du noyau et le menu de démarrage, et garde un journal dans `/var/log/sunshine/` de votre système. Redémarrez sans la clé. |
| **Écran noir juste après le logo** | Dans le menu de démarrage, choisissez **graphismes sûrs (nomodeset)**. Puis lancez `sudo sunshine-drivers detect` ; si vous avez NVIDIA : `sudo sunshine-drivers install`. |
| **J’ai oublié mon mot de passe** | Session live : `sudo sunshine-rescue passwd VOTRENOM`. |
| **Une mise à jour a cassé quelque chose** | Dans le menu de démarrage, choisissez un point de restauration (systèmes btrfs), ou lancez `sunshine-snapshot list` et restaurez. Puis `sudo sunshine-doctor --fix`. |
| **La mise à jour s’arrête avec des erreurs de clés ou de base** | `sudo sunshine-fix-pacman`, puis de nouveau `sunshine-update`. |
| **Le bureau a l’air bizarre** (icônes manquantes, pas de panneau, mauvaises couleurs) | `sunshine-reset-plasma` (vos réglages sont d’abord sauvegardés ; `--undo` les rétablit). |
| **Pas de son / pas de réseau / pas d’image sur le deuxième écran / graphismes lents / disque plein** | `sunshine-fix audio`, `sunshine-fix network`, `sunshine-fix display`, `sunshine-fix gpu`, `sunshine-fix storage` (ou `sunshine-fix all`). |
| **Je ne sais pas ce qui ne va pas** | `sudo sunshine-doctor` (contrôle en lecture seule) et `sunshine-support` (crée un rapport sans vos données personnelles, à envoyer à la personne qui vous aide). |
| **Mauvais noyau au démarrage / je veux un autre noyau** | `sudo sunshine-kernel list`, `sudo sunshine-kernel install linux-lts`, `sudo sunshine-kernel default linux-lts`. |
| **Les jeux tournent mal** | `sudo sunshine-gaming install`, `sudo sunshine-performance on` ; dans les options de lancement de Steam : `sunshine-game-run %command%`. |
| **Je veux un autre bureau** | `sudo sunshine-desktops list`, `sudo sunshine-desktops install gnome` ; choisissez-le sur l’écran de connexion. |
| **Je veux protéger mes fichiers** | `sunshine-backup init /chemin/du/dossier-de-sauvegarde`, puis `sunshine-backup run` ; `sunshine-backup schedule on` pour une sauvegarde quotidienne. |
| **Libérer les 1,1 Go de l’image de secours sur disque** (« SunshineOS Live Rescue » dans le menu de démarrage ; seules les anciennes installations l’ont, les mises à jour la gardent) | `sudo sunshine-rescue-boot remove` supprime l’image et ses entrées de démarrage ; elles ne reviennent pas. Utilisez-le plutôt que de supprimer le fichier à la main, ce qui laisse une entrée de démarrage incapable de démarrer. |

## Bon à savoir
- `sudo sunshine-doctor --fix` crée d’abord un point de restauration (btrfs), ne répare que ce qui est sûr et ne supprime jamais vos fichiers.
- Les outils se mettent à jour eux-mêmes : `sunshine-update` récupère d’abord les outils signés les plus récents. `sudo sunshine-toolsync status` affiche la version, `rollback` annule la dernière mise à jour des outils.
- Le pare-feu est actif (connexions entrantes refusées, KDE Connect et la découverte autorisés). Ouvrez un port avec `sudo ufw allow PORT` ; désactivez-le définitivement avec `sudo touch /etc/sunshine/no-firewall`.
- Une réparation impossible à faire en sécurité s’arrête et le dit ; elle ne devine jamais une partition et n’écrase jamais `fstab` à l’aveugle.
