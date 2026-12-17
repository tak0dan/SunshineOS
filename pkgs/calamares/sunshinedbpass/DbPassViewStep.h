// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class DbPassPage;

class PLUGINDLLEXPORT DbPassViewStep : public Calamares::ViewStep
{
    Q_OBJECT

public:
    explicit DbPassViewStep( QObject* parent = nullptr );
    ~DbPassViewStep() override;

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
    // Nothing to set: the page is passed over in the direction the user was going (never when that cannot be told, so nobody is trapped)
    void skipIfNothingToSet();
    DbPassPage* m_page;
    int m_lastStep = -1;  // the page shown before this one was activated (updated at every currentStepChanged)
};

CALAMARES_PLUGIN_FACTORY_DECLARATION( DbPassViewStepFactory )
