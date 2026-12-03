# Sunshine OS: the star map, where the flavor of the system is chosen. Copied into Calamares' src/modules and built with it.
calamares_add_plugin(sunshinestars
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        SunshineStarsViewStep.cpp
        StarMap.cpp
    SHARED_LIB
)
