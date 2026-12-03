// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class UpgradePage;

class PLUGINDLLEXPORT SunshineUpgradeViewStep : public Calamares::ViewStep
{
    Q_OBJECT

public:
    explicit SunshineUpgradeViewStep( QObject* parent = nullptr );
    ~SunshineUpgradeViewStep() override;

    QString prettyName() const override;
    QWidget* widget() override;
    bool isNextEnabled() const override;
    bool isBackEnabled() const override;
    bool isAtBeginning() const override;
    bool isAtEnd() const override;
    void onActivate() override;
    Calamares::JobList jobs() const override;
    void setConfigurationMap( const QVariantMap& configurationMap ) override;

private:
    UpgradePage* m_page;
};

CALAMARES_PLUGIN_FACTORY_DECLARATION( SunshineUpgradeViewStepFactory )
