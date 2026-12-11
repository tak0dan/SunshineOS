// SPDX-License-Identifier: GPL-3.0-or-later
#include "SwapViewStep.h"

#include "SwapPage.h"

#include "GlobalStorage.h"
#include "JobQueue.h"

#include <sys/sysinfo.h>

CALAMARES_PLUGIN_FACTORY_DEFINITION( SwapViewStepFactory, registerPlugin< SwapViewStep >(); )

static quint64 ramBytes()
{
    struct sysinfo i;
    return sysinfo( &i ) == 0 ? quint64( i.totalram ) * i.mem_unit : 0;
}

SwapViewStep::SwapViewStep( QObject* parent )
    : Calamares::ViewStep( parent )
    , m_page( new SwapPage( ramBytes() ) )
{
    connect( m_page, &SwapPage::completeChanged, this, [ this ] { emit nextStatusChanged( isNextEnabled() ); } );
}

SwapViewStep::~SwapViewStep()
{
    if ( m_page && m_page->parent() == nullptr )
    {
        m_page->deleteLater();
    }
}

QString SwapViewStep::prettyName() const { return tr( "Swap" ); }
QString SwapViewStep::prettyStatus() const { return m_page->summary(); }
QWidget* SwapViewStep::widget() { return m_page; }
QWidget* SwapViewStep::createSummaryWidget() const { return m_page->createDiskPicture(); }
bool SwapViewStep::isNextEnabled() const { return m_page->complete(); }
bool SwapViewStep::isBackEnabled() const { return true; }
bool SwapViewStep::isAtBeginning() const { return true; }
bool SwapViewStep::isAtEnd() const { return true; }
Calamares::JobList SwapViewStep::jobs() const { return {}; }
void SwapViewStep::setConfigurationMap( const QVariantMap& ) {}

void SwapViewStep::onActivate()
{
    const auto* gs = Calamares::JobQueue::instance()->globalStorage();
    // sunshineRootBytes: added to the partition module by 0003-partition-publish-root-size.patch
    m_page->setSpace( gs->value( QStringLiteral( "requiredStorageGiB" ) ).toDouble(),
                      gs->value( QStringLiteral( "sunshineRootBytes" ) ).toULongLong(),
                      gs->value( QStringLiteral( "sunshineEfiBytes" ) ).toULongLong() );
    emit nextStatusChanged( isNextEnabled() );
}

void SwapViewStep::onLeave()
{
    Calamares::JobQueue::instance()->globalStorage()->insert( QStringLiteral( "sunshineSwap" ), m_page->value() );
}
