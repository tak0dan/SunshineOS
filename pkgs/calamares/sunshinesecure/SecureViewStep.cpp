// SPDX-License-Identifier: GPL-3.0-or-later
#include "SecureViewStep.h"

#include "SecurePage.h"

#include "utils/Logger.h"

CALAMARES_PLUGIN_FACTORY_DEFINITION( SecureViewStepFactory, registerPlugin< SecureViewStep >(); )

// Where the install job (sunshine-secure-setup) picks the acknowledged recovery code up. No file = basic protection = the job does nothing.
static const char CODE_FILE[] = "/run/sunshine-installer/secure-code";

SecureViewStep::SecureViewStep( QObject* parent )
    : Calamares::ViewStep( parent )
    , m_page( new SecurePage )
{
    connect( m_page, &SecurePage::completeChanged, this, [ this ] { emit nextStatusChanged( isNextEnabled() ); } );
}

SecureViewStep::~SecureViewStep()
{
    if ( m_page && m_page->parent() == nullptr )
    {
        m_page->deleteLater();
    }
}

QString SecureViewStep::prettyName() const { return tr( "Protection" ); }
QString SecureViewStep::prettyStatus() const
{
    return m_page->peppered() ? SecurePage::L( QStringLiteral( "Password: extra protection (pepper), recovery code saved" ) )
                              : SecurePage::L( QStringLiteral( "Password: basic protection" ) );
}
QWidget* SecureViewStep::widget() { return m_page; }
bool SecureViewStep::isNextEnabled() const { return m_page->complete(); }
bool SecureViewStep::isBackEnabled() const { return true; }
bool SecureViewStep::isAtBeginning() const { return true; }
bool SecureViewStep::isAtEnd() const { return true; }
Calamares::JobList SecureViewStep::jobs() const { return {}; }

void SecureViewStep::setConfigurationMap( const QVariantMap& configurationMap )
{
    // sunshinesecure.conf: defaultPeppered (false = the page opens on basic protection)
    m_page->setDefaultPeppered( configurationMap.value( QStringLiteral( "defaultPeppered" ), false ).toBool() );
}

void SecureViewStep::onLeave()
{
    if ( !m_page->save( QString::fromLatin1( CODE_FILE ) ) )
    {
        cWarning() << "sunshinesecure: the choice could not be saved; the system is installed with basic protection";
    }
}
