# Sunshine OS assets

The visual side of Sunshine OS: the Plasma theme, start menu, top-bar widgets, window decoration, Kvantum style, colour scheme, splash (look-and-feel) and the default visual configs (kwin, GTK, Kando, Kate, terminals).

    share/   goes to ~/.local/share/   (plasma/desktoptheme, plasma/plasmoids, plasma/look-and-feel, aurorae/themes, Kvantum, color-schemes)
    config/  goes to ~/.config/        (kwinrc, kdeglobals, plasmarc, ksplashrc, kglobalshortcutsrc, gtk-3.0, gtk-4.0, kando, ...)

`sunshine-restore-visuals` (the "Restore visuals" button in Sunshine Welcome) pulls this repository and applies it; offline it applies what is
installed. This repository is generated from the Sunshine OS sources (`tools/publish-assets.sh`); change things there.
The Global Theme includes the current nine-ray Sunshine splash. After installation, choose **Restore visuals** in Sunshine Welcome or run
`sunshine-restore-visuals`; offline, it reapplies the installed theme and configuration.

## Licences

Code, configuration and theme SVGs: GPL-3.0-or-later ([LICENSE](LICENSE); the Plasma theme carries its own `NOTICE`). Other images (logo art, splash sheets,
screenshots): [SunshineOS Image License](IMAGES-LICENSE);
copies already released under another licence keep it. Third-party material keeps its owners' notices: the Kvantum style follows
Win11OS-kde by yeyushengfan258 and work by Vince Liuice (GPL-3.0); icons: Fluent icon theme by vinceliuice (GPL-3.0).

![menu](menu.png)
![Sunshine OS Plasma splash preview](splash.png)
