// SPDX-License-Identifier: GPL-3.0-or-later
#include "SunshineUpgradeViewStep.h"

#include "UpgradePage.h"

CALAMARES_PLUGIN_FACTORY_DEFINITION( SunshineUpgradeViewStepFactory, registerPlugin< SunshineUpgradeViewStep >(); )

SunshineUpgradeViewStep::SunshineUpgradeViewStep( QObject* parent )
    : Calamares::ViewStep( parent )
    , m_page( new UpgradePage )
{
    connect( m_page, &UpgradePage::navigationChanged, this, [ this ] { emit nextStatusChanged( isNextEnabled() ); } );
}

SunshineUpgradeViewStep::~SunshineUpgradeViewStep()
{
    if ( m_page && m_page->parent() == nullptr )
    {
        m_page->deleteLater();
    }
}

QString SunshineUpgradeViewStep::prettyName() const { return tr( "Upgrade" ); }
QWidget* SunshineUpgradeViewStep::widget() { return m_page; }
// "Next" continues with a fresh installation; while "Upgrade" is chosen this page does the whole job itself.
bool SunshineUpgradeViewStep::isNextEnabled() const { return m_page->freshInstallChosen(); }
bool SunshineUpgradeViewStep::isBackEnabled() const { return !m_page->busyOrDone(); }
bool SunshineUpgradeViewStep::isAtBeginning() const { return true; }
bool SunshineUpgradeViewStep::isAtEnd() const { return true; }
void SunshineUpgradeViewStep::onActivate() { m_page->activate(); }
Calamares::JobList SunshineUpgradeViewStep::jobs() const { return {}; }

void SunshineUpgradeViewStep::setConfigurationMap( const QVariantMap& configurationMap )
{
    const QString engine = configurationMap.value( "engine" ).toString();
    if ( !engine.isEmpty() )
    {
        m_page->setEngine( engine );
    }
}
