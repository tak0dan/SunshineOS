// The installer's swap page, offscreen: sizes, warnings, what it hands to the job. Built and run by test/swap-page.sh.
// With a directory as argument it also saves screenshots there.
#include "SwapPage.h"

#include <QApplication>
#include <QLabel>
#include <QRadioButton>
#include <cstdio>

#define CHECK( x ) do { if ( !( x ) ) { std::printf( "FAIL line %d: %s\n", __LINE__, #x ); return 1; } } while ( 0 )

int main( int argc, char** argv )
{
    QApplication app( argc, argv );
    const quint64 G = 1024ULL * 1024 * 1024;
    CHECK( SwapPage::wholeGiB( 16165432ULL * 1024 ) == 16 );
    CHECK( SwapPage::wholeGiB( 4 * G ) == 4 );

    SwapPage p( 16165432ULL * 1024 );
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
    // the default: 1x RAM, without hibernation; an unknown target does not block
    CHECK( p.mode() == "swap" && p.sizeGiB() == 16 && p.complete() && warning().isEmpty() );
    CHECK( p.value().value( "mode" ) == "swap" && p.value().value( "sizeGiB" ).toInt() == 16 );
    p.setSpace( 15, 40 * G );
    CHECK( p.complete() );
    shot( "swap-default" );
    pick( "sizeDouble" );
    CHECK( p.sizeGiB() == 32 && !p.complete() && warning().contains( "does not fit" ) );
    // the default itself does not fit: nothing is reduced or switched off behind the user's back
    pick( "sizeRam" );
    p.setSpace( 15, 30 * G );
    CHECK( p.mode() == "swap" && p.sizeGiB() == 16 && !p.complete() && warning().contains( "No swap on the disk" ) );
    shot( "swap-default-too-big" );
    pick( "swapHibernate" );
    CHECK( p.mode() == "hibernate" && !p.complete() );
    pick( "swapNone" );
    CHECK( p.sizeGiB() == 0 && p.complete() && warning().isEmpty() );
    CHECK( p.value().value( "mode" ) == "none" );
    shot( "swap-none" );
    CHECK( p.findChildren< QRadioButton* >().size() == 5 );
    bool biosPlan = false;
    for ( auto* label : p.findChildren< QLabel* >() ) biosPlan = biosPlan || label->text().contains( "BIOS install" );
    CHECK( biosPlan );
    SwapPage uefi( 4 * G, true );
    bool uefiPlan = false;
    for ( auto* label : uefi.findChildren< QLabel* >() ) uefiPlan = uefiPlan || label->text().contains( "UEFI install" );
    CHECK( uefiPlan );
    std::printf( "swap page ok\n" );
    return 0;
}
