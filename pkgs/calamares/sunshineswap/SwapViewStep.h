// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class SwapPage;

class PLUGINDLLEXPORT SwapViewStep : public Calamares::ViewStep
{
    Q_OBJECT

public:
    explicit SwapViewStep( QObject* parent = nullptr );
    ~SwapViewStep() override;

    QString prettyName() const override;
    QString prettyStatus() const override;
    QWidget* createSummaryWidget() const override;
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
    SwapPage* m_page;
};

CALAMARES_PLUGIN_FACTORY_DECLARATION( SwapViewStepFactory )
