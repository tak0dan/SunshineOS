# Sunshine OS: disk swap and hibernation. Copied into Calamares' src/modules and built with it. The sunshineswapjob module creates it.
calamares_add_plugin(sunshineswap
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        SwapViewStep.cpp
        SwapPage.cpp
    SHARED_LIB
)
