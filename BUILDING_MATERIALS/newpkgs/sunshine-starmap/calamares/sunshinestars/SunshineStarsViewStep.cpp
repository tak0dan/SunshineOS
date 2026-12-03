// SPDX-License-Identifier: GPL-3.0-or-later
#include "SunshineStarsViewStep.h"

#include "StarMap.h"
#include "utils/Logger.h"

#include <QFile>

CALAMARES_PLUGIN_FACTORY_DEFINITION( SunshineStarsViewStepFactory, registerPlugin< SunshineStarsViewStep >(); )

SunshineStarsViewStep::SunshineStarsViewStep( QObject* parent )
    : Calamares::ViewStep( parent )
    , m_page( new StarMapPage )
{
    emit nextStatusChanged( true );
}

SunshineStarsViewStep::~SunshineStarsViewStep()
{
    if ( m_page && m_page->parent() == nullptr )
    {
        m_page->deleteLater();
    }
}

QString SunshineStarsViewStep::prettyName() const { return tr( "Your Sun" ); }
QString SunshineStarsViewStep::prettyStatus() const { return tr( "Flavor: <b>%1</b>" ).arg( m_page->chosenName() ); }
QWidget* SunshineStarsViewStep::widget() { return m_page; }
bool SunshineStarsViewStep::isNextEnabled() const { return true; }
bool SunshineStarsViewStep::isBackEnabled() const { return true; }
bool SunshineStarsViewStep::isAtBeginning() const { return true; }
bool SunshineStarsViewStep::isAtEnd() const { return true; }
void SunshineStarsViewStep::onActivate() { m_page->setFocus(); }
Calamares::JobList SunshineStarsViewStep::jobs() const { return {}; }

void SunshineStarsViewStep::onLeave()
{
    QFile f( m_choiceFile );
    if ( f.open( QIODevice::WriteOnly | QIODevice::Truncate ) )
    {
        f.write( m_page->chosen().toUtf8() + '\n' );
    }
    else
    {
        cWarning() << "sunshinestars: cannot write" << m_choiceFile;
    }
}

void SunshineStarsViewStep::setConfigurationMap( const QVariantMap& configurationMap )
{
    const QString choice = configurationMap.value( "choice" ).toString();
    if ( !choice.isEmpty() )
    {
        m_choiceFile = choice;
    }
    const QString folder = configurationMap.value( "flavors" ).toString();
    m_page->load( folder.isEmpty() ? QStringLiteral( "/usr/share/sunshine/flavors" ) : folder );
}
