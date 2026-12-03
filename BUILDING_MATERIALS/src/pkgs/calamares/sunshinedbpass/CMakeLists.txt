# Sunshine OS: the password of the database account. Copied into Calamares' src/modules and built with it.
calamares_add_plugin(sunshinedbpass
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        DbPassViewStep.cpp
        DbPassPage.cpp
    SHARED_LIB
)
