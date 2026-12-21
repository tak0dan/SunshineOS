// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class StarMapPage;

class PLUGINDLLEXPORT SunshineStarsViewStep : public Calamares::ViewStep
{
    Q_OBJECT

public:
    explicit SunshineStarsViewStep( QObject* parent = nullptr );
    ~SunshineStarsViewStep() override;

    QString prettyName() const override;
    QString prettyStatus() const override;
    QWidget* widget() override;
    bool isNextEnabled() const override;
    bool isBackEnabled() const override;
    bool isAtBeginning() const override;
    bool isAtEnd() const override;
    void onActivate() override;
    void onLeave() override;
    Calamares::JobList jobs() const override;
    void setConfigurationMap( const QVariantMap& configurationMap ) override;

private:
    StarMapPage* m_page;
    QString m_choiceFile = QStringLiteral( "/run/sunshine-flavor" );
    QString m_methodsFile = QStringLiteral( "/usr/share/sunshine/install-methods.json" );
};

CALAMARES_PLUGIN_FACTORY_DECLARATION( SunshineStarsViewStepFactory )
