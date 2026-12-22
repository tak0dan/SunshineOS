#include "StarMap.h"

#include <QApplication>
#include <QCheckBox>
#include <QDir>
#include <QFile>
#include <QSlider>
#include <QTemporaryDir>
#include <QTest>

#include <cstdlib>
#include <iostream>

namespace
{
void require( bool condition, const char* message )
{
    if ( !condition )
    {
        std::cerr << message << '\n';
        std::exit( 1 );
    }
}

void writeFile( const QString& path, const QByteArray& contents )
{
    QFile file( path );
    require( file.open( QIODevice::WriteOnly ), "could not write test fixture" );
    file.write( contents );
}

QCheckBox* checkbox( StarMapPage& page, const QString& text )
{
    for ( auto* box : page.findChildren< QCheckBox* >() )
        if ( box->text() == text ) return box;
    return nullptr;
}

void clickSun( StarMapPage& page, const QString& id )
{
    auto* map = page.findChild< StarMap* >();
    require( map != nullptr, "Starmap widget is missing" );
    for ( int index = 0; index < map->flavors().size(); ++index )
        if ( map->flavors()[ index ].id == id )
        {
            QTest::mouseClick( map, Qt::LeftButton, Qt::NoModifier, map->position( index ).toPoint() );
            QApplication::processEvents();
            return;
        }
    require( false, "requested Sun is missing" );
}
}

int main( int argc, char** argv )
{
    QApplication app( argc, argv );
    QTemporaryDir fixture;
    require( fixture.isValid(), "could not create fixture directory" );
    const QString flavors = fixture.filePath( "flavors" );
    require( QDir().mkpath( flavors ), "could not create flavors directory" );
    writeFile( flavors + "/beta-sun.json", R"json({
      "id":"beta-sun","name":"Beta Sun","available":true,"stability":"beta","order":0,
      "color":"#ffc46b","x":0.3,"y":0.5,"moons":[{"id":"beta-moon","name":"Beta Moon","description":"bundle"}],
      "options":[{"id":"beta-option","name":"Beta Option","description":"setting"}]
    })json" );
    writeFile( flavors + "/online-sun.json", R"json({
      "id":"online-sun","name":"Online Sun","available":true,"stability":"stable","order":1,
      "color":"#ffc46b","x":0.7,"y":0.5,"moons":[{"id":"online-moon","name":"Online Moon","description":"bundle"}],
      "options":[{"id":"online-option","name":"Online Option","description":"setting"}]
    })json" );
    const QString methods = fixture.filePath( "install-methods.json" );
    writeFile( methods, R"json({
      "schema_version":1,"stability_levels":["stable","beta","alpha","preview"],"default_stability":"stable",
      "filters":[
        {"id":"online-and-offline","name":"Online and Offline installation","require":"offline","default":true},
        {"id":"online-only","name":"Only Online Installation","require":"online-only","default":false}
      ],
      "suns":{"beta-sun":["online","offline"],"online-sun":["online"]}
    })json" );

    StarMapPage page;
    page.show();
    page.load( flavors, methods );
    QApplication::processEvents();
    auto* stability = page.findChild< QSlider* >();
    auto* onlineOnly = checkbox( page, "Only Online Installation" );
    require( stability && onlineOnly, "filter controls are missing" );
    require( !page.valid(), "no Sun should be available in the default Stable + offline filter" );

    stability->setValue( 1 );
    QApplication::processEvents();
    require( page.valid() && page.chosen() == "beta-sun", "Beta should unlock at the Beta threshold" );
    clickSun( page, "beta-sun" );
    auto* betaMoon = checkbox( page, "Beta Moon" );
    auto* betaOption = checkbox( page, "Beta Option" );
    require( betaMoon && betaOption, "Beta bundle controls are missing" );
    betaMoon->setChecked( true );
    betaOption->setChecked( true );
    stability->setValue( 0 );
    QApplication::processEvents();
    require( !page.valid(), "filtering out the selected Beta Sun must disable Next" );
    require( betaMoon->isChecked() && betaOption->isChecked(), "stability filtering must preserve visible Moon and option ticks" );
    require( page.chosenMoons() == QStringList{ "beta-moon" } && page.chosenOptions() == QStringList{ "beta-option" },
             "stability filtering changed submitted Moon or option IDs" );
    stability->setValue( 1 );
    QApplication::processEvents();
    require( page.valid() && betaMoon->isChecked() && betaOption->isChecked(), "restoring Beta must restore the same selected choices" );

    QTest::qWait( 100 );
    onlineOnly->setChecked( true );
    QApplication::processEvents();
    require( !page.valid(), "dual-mode Beta must not match the online-only filter" );
    clickSun( page, "online-sun" );
    require( page.chosen() == "online-sun", "clicking Online Sun must change the selected Sun" );
    auto* onlineMoon = checkbox( page, "Online Moon" );
    auto* onlineOption = checkbox( page, "Online Option" );
    require( onlineMoon && onlineOption, "online-only Sun controls are missing" );
    onlineMoon->setChecked( true );
    onlineOption->setChecked( true );
    onlineOnly->setChecked( false );
    QApplication::processEvents();
    require( !page.valid(), "offline-capable filter must hide an online-only Sun" );
    require( onlineMoon->isChecked() && onlineOption->isChecked(), "method filtering must preserve visible Moon and option ticks" );
    onlineOnly->setChecked( true );
    QApplication::processEvents();
    require( page.valid() && onlineMoon->isChecked() && onlineOption->isChecked(), "restoring online-only must restore the same selected choices" );

    page.load( flavors, fixture.filePath( "missing-methods.json" ) );
    require( !page.valid(), "missing installation-method JSON must fail closed" );

    const QString networkFlavors = fixture.filePath( "network-flavors" );
    require( QDir().mkpath( networkFlavors ), "could not create network fixture directory" );
    writeFile( networkFlavors + "/eirwen.json", R"json({
      "id":"eirwen","name":"Eirwen","available":true,"stability":"alpha","network_required":true,"order":0,
      "color":"#b8efff","x":0.5,"y":0.3,"moons":[],"options":[]
    })json" );
    const QString networkMethods = fixture.filePath( "network-methods.json" );
    writeFile( networkMethods, R"json({
      "schema_version":1,"stability_levels":["stable","beta","alpha","preview"],"default_stability":"stable",
      "filters":[
        {"id":"online-and-offline","name":"Online and Offline installation","require":"offline","default":true},
        {"id":"online-only","name":"Only Online Installation","require":"online-only","default":false}
      ],
      "suns":{"eirwen":["online"]}
    })json" );
    StarMapPage networkPage;
    networkPage.load( networkFlavors, networkMethods );
    auto* networkStability = networkPage.findChild< QSlider* >();
    auto* networkOnly = checkbox( networkPage, "Only Online Installation" );
    require( networkStability && networkOnly, "network-required Sun filter controls are missing" );
    networkStability->setValue( 2 );
    networkOnly->setChecked( true );
    QTest::qWait( 100 );
    const bool networkExpected = qEnvironmentVariableIntValue( "SUNSHINE_TEST_NETWORK_AVAILABLE" ) == 1;
    require( networkPage.valid() == networkExpected, "network-required Eirwen availability does not follow the probe result" );
    std::cout << "Starmap filter UI regression checks passed\n";
}
