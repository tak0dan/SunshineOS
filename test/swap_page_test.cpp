// The installer's swap page, offscreen: sizes, warnings, what it hands to the job. Built and run by test/swap-page.sh.
// With a directory as argument it also saves screenshots there.
#include "SwapPage.h"

#include <QApplication>
#include <QDir>
#include <QFile>
#include <QLabel>
#include <QRadioButton>
#include <QSpinBox>
#include <QTemporaryDir>
#include <cstdio>

#define CHECK( x ) do { if ( !( x ) ) { std::printf( "FAIL line %d: %s\n", __LINE__, #x ); return 1; } } while ( 0 )

int main( int argc, char** argv )
{
    QApplication app( argc, argv );
    const quint64 G = 1024ULL * 1024 * 1024;
    CHECK( SwapPage::wholeGiB( 16165432ULL * 1024 ) == 16 );
    CHECK( SwapPage::wholeGiB( 4 * G ) == 4 );

    QTemporaryDir sys;
    for ( auto d : { std::pair { "sda", 100 }, std::pair { "nvme0n1", 200 }, std::pair { "loop0", 900 }, std::pair { "zram0", 900 } } )
    {
        QDir( sys.path() ).mkdir( d.first );
        QFile f( sys.path() + '/' + d.first + "/size" );
        CHECK( f.open( QIODevice::WriteOnly ) );
        f.write( QByteArray::number( qulonglong( d.second * G / 512 ) ) + '\n' );
    }
    CHECK( SwapPage::largestDisk( sys.path() ) == 200 * G );

    SwapPage p( 16165432ULL * 1024, 40 * G );
    p.setRequiredGiB( 15 );
    auto pick = [ &p ]( const char* name ) { p.findChild< QRadioButton* >( name )->setChecked( true ); };
    auto warning = [ &p ] { return p.findChild< QLabel* >( "swapWarning" )->text(); };
    auto shot = [ & ]( const char* name )
    {
        if ( argc > 1 )
        {
            p.resize( 760, 580 );
            p.grab().save( QString( argv[ 1 ] ) + '/' + name + ".png" );
        }
    };
    CHECK( p.mode() == "none" && p.sizeGiB() == 0 && p.complete() );
    CHECK( p.value().value( "mode" ) == "none" );
    shot( "swap-none" );
    pick( "swapHibernate" );
    CHECK( p.sizeGiB() == 16 && p.complete() && warning().isEmpty() );
    CHECK( p.value().value( "sizeGiB" ).toInt() == 16 );
    pick( "sizeDouble" );
    CHECK( p.sizeGiB() == 32 && !p.complete() && warning().contains( "Too big" ) );
    shot( "swap-too-big" );
    pick( "sizeCustom" );
    p.findChild< QSpinBox* >( "sizeGiB" )->setValue( 8 );
    CHECK( p.sizeGiB() == 8 && p.complete() && warning().contains( "smaller than the RAM" ) );
    shot( "swap-small" );
    pick( "swapPlain" );
    CHECK( p.mode() == "swap" && warning().isEmpty() && p.summary().contains( "without hibernation" ) );
    pick( "swapNone" );
    CHECK( p.sizeGiB() == 0 && p.complete() );
    std::printf( "swap page ok\n" );
    return 0;
}
