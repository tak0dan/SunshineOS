# Sunshine OS: the "upgrade the installed system" page. Copied into Calamares' src/modules and built with it.
calamares_add_plugin(sunshineupgrade
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        SunshineUpgradeViewStep.cpp
        UpgradePage.cpp
    SHARED_LIB
)
