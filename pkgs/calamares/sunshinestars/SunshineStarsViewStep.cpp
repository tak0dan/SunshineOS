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
    connect( m_page, &StarMapPage::selectionValidityChanged, this,
             [ this ] { emit nextStatusChanged( isNextEnabled() ); } );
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
QString SunshineStarsViewStep::prettyStatus() const
{
    QString status = tr( "Flavor: <b>%1</b>" ).arg( m_page->chosenName().toHtmlEscaped() );
    const QStringList moons = m_page->chosenMoonNames();
    if ( !moons.isEmpty() )
    {
        status += tr( ", moons: %1" ).arg( moons.join( QStringLiteral( ", " ) ).toHtmlEscaped() );
    }
    const QStringList options = m_page->chosenOptionNames();
    if ( !options.isEmpty() ) status += tr( ", settings: %1" ).arg( options.join( QStringLiteral( ", " ) ).toHtmlEscaped() );
    return status;
}
QWidget* SunshineStarsViewStep::widget() { return m_page; }
bool SunshineStarsViewStep::isNextEnabled() const { return m_page->valid(); }
bool SunshineStarsViewStep::isBackEnabled() const { return true; }
bool SunshineStarsViewStep::isAtBeginning() const { return true; }
bool SunshineStarsViewStep::isAtEnd() const { return true; }
void SunshineStarsViewStep::onActivate() { m_page->setFocus(); emit nextStatusChanged( isNextEnabled() ); }
Calamares::JobList SunshineStarsViewStep::jobs() const { return {}; }

void SunshineStarsViewStep::onLeave()
{
    QFile f( m_choiceFile );
    if ( f.open( QIODevice::WriteOnly | QIODevice::Truncate ) )
    {
        if ( f.write( m_page->choiceText().toUtf8() ) < 0 )
        {
            cWarning() << "sunshinestars: cannot write" << m_choiceFile;
        }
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
    const QString methods = configurationMap.value( "methods" ).toString();
    m_methodsFile = methods.isEmpty() ? QStringLiteral( "/usr/share/sunshine/install-methods.json" ) : methods;
    m_page->load( folder.isEmpty() ? QStringLiteral( "/usr/share/sunshine/flavors" ) : folder, m_methodsFile );
    emit nextStatusChanged( isNextEnabled() );
}
