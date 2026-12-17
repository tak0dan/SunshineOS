// SPDX-License-Identifier: GPL-3.0-or-later
#include "DbPassViewStep.h"

#include "DbPassPage.h"

#include "GlobalStorage.h"
#include "JobQueue.h"
#include "ViewManager.h"

#include "utils/Logger.h"

#include <QPointer>
#include <QTimer>

CALAMARES_PLUGIN_FACTORY_DEFINITION( DbPassViewStepFactory, registerPlugin< DbPassViewStep >(); )

// Where the sunshineapps job picks the hash up. The password itself is never put into global storage.
static const char SECRET_FILE[] = "/run/sunshine-installer/db-auth";

DbPassViewStep::DbPassViewStep( QObject* parent )
    : Calamares::ViewStep( parent )
    , m_page( new DbPassPage )
{
    connect( m_page, &DbPassPage::completeChanged, this, [ this ] { emit nextStatusChanged( isNextEnabled() ); } );
    if ( auto* views = Calamares::ViewManager::instance() )  // without it the direction stays unknown and the page is simply shown
    {
        connect( views,
                 &Calamares::ViewManager::currentStepChanged,
                 this,
                 [ this, views ] { m_lastStep = views->currentStepIndex(); } );
    }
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
    if ( !m_page->needed() )
    {
        skipIfNothingToSet();
    }
}

void DbPassViewStep::skipIfNothingToSet()
{
    // onActivate runs before currentStepChanged: m_lastStep is still the page the user came from
    auto* views = Calamares::ViewManager::instance();
    if ( !views )
    {
        return;
    }
    const int mine = views->currentStepIndex();
    if ( m_lastStep < 0 || m_lastStep == mine )
    {
        return;  // direction unknown: the page stays and says there is nothing to set
    }
    const bool forward = m_lastStep < mine;
    QPointer< Calamares::ViewManager > guard( views );
    QTimer::singleShot( 0,
                        views,
                        [ guard, forward, mine ]
                        {
                            if ( guard && guard->currentStepIndex() == mine )  // still on this page: nobody moved meanwhile
                            {
                                forward ? guard->next() : guard->back();
                            }
                        } );
}

void DbPassViewStep::onLeave()
{
    if ( !m_page->save( QString::fromLatin1( SECRET_FILE ) ) )
    {
        cWarning() << "sunshinedbpass: the choice could not be saved; the password is asked again when the database is set up";
    }
}
