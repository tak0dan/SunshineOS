# Sunshine's native app chooser. It inserts packageOperations for Calamares' packages job.
calamares_add_plugin(sunshineappsview
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        AppsPage.cpp
        AppsViewStep.cpp
    SHARED_LIB
)
