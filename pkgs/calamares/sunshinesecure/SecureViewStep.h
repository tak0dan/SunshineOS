// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class SecurePage;

class PLUGINDLLEXPORT SecureViewStep : public Calamares::ViewStep
{
    Q_OBJECT

public:
    explicit SecureViewStep( QObject* parent = nullptr );
    ~SecureViewStep() override;

    QString prettyName() const override;
    QString prettyStatus() const override;
    QWidget* widget() override;
    bool isNextEnabled() const override;
    bool isBackEnabled() const override;
    bool isAtBeginning() const override;
    bool isAtEnd() const override;
    void onLeave() override;
    Calamares::JobList jobs() const override;
    void setConfigurationMap( const QVariantMap& configurationMap ) override;

private:
    SecurePage* m_page;
};

CALAMARES_PLUGIN_FACTORY_DECLARATION( SecureViewStepFactory )
