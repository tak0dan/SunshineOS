// SPDX-License-Identifier: GPL-3.0-or-later
#include "DbPassViewStep.h"

#include "DbPassPage.h"

#include "GlobalStorage.h"
#include "JobQueue.h"
#include "utils/Logger.h"

CALAMARES_PLUGIN_FACTORY_DEFINITION( DbPassViewStepFactory, registerPlugin< DbPassViewStep >(); )

// Where the sunshineapps job picks the hash up. The password itself is never put into global storage.
static const char SECRET_FILE[] = "/run/sunshine-installer/db-auth";

DbPassViewStep::DbPassViewStep( QObject* parent )
    : Calamares::ViewStep( parent )
    , m_page( new DbPassPage )
{
    connect( m_page, &DbPassPage::completeChanged, this, [ this ] { emit nextStatusChanged( isNextEnabled() ); } );
}

DbPassViewStep::~DbPassViewStep()
{
    if ( m_page && m_page->parent() == nullptr )
    {
        m_page->deleteLater();
    }
}

QString DbPassViewStep::prettyName() const { return tr( "Database" ); }
QString DbPassViewStep::prettyStatus() const { return m_page->needed() ? tr( "Database account: password chosen" ) : QString(); }
QWidget* DbPassViewStep::widget() { return m_page; }
bool DbPassViewStep::isNextEnabled() const { return m_page->complete(); }
bool DbPassViewStep::isBackEnabled() const { return true; }
bool DbPassViewStep::isAtBeginning() const { return true; }
bool DbPassViewStep::isAtEnd() const { return true; }
Calamares::JobList DbPassViewStep::jobs() const { return {}; }
void DbPassViewStep::setConfigurationMap( const QVariantMap& ) {}

void DbPassViewStep::onActivate()
{
    const auto* storage = Calamares::JobQueue::instance()->globalStorage();
    m_page->setNeeded( DbPassPage::needsPassword( storage->value( QStringLiteral( "packageOperations" ) ) ) );
    emit nextStatusChanged( isNextEnabled() );
}

void DbPassViewStep::onLeave()
{
    if ( !m_page->save( QString::fromLatin1( SECRET_FILE ) ) )
    {
        cWarning() << "sunshinedbpass: the choice could not be saved; the password is asked again when the database is set up";
    }
}
