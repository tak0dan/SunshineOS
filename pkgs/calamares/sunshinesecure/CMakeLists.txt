# Sunshine OS: the "Protection" page (basic or peppered passwords + recovery code). Copied into Calamares' src/modules and built with it.
calamares_add_plugin(sunshinesecure
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        SecureViewStep.cpp
        SecurePage.cpp
    SHARED_LIB
)
