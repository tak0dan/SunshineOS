// SPDX-License-Identifier: GPL-3.0-or-later
#include "SwapPage.h"

#include <QFile>
#include <QGroupBox>
#include <QProcess>
#include <QLabel>
#include <QRadioButton>
#include <QVBoxLayout>

static const quint64 GiB = 1024ULL * 1024 * 1024;

int SwapPage::wholeGiB( quint64 bytes ) { return int( ( bytes + GiB - 1 ) / GiB ); }

SwapPage::SwapPage( quint64 ramBytes, QWidget* parent )
    : QWidget( parent )
    , m_ram( qMax( 1, wholeGiB( ramBytes ) ) )
{
    auto* v = new QVBoxLayout( this );
    auto* title = new QLabel( tr( "<b>Swap on the disk</b><br>This computer has %1 GiB of RAM. Compressed swap in memory (zram) "
                                  "is always on; swap on the disk comes on top of it." )
                                  .arg( m_ram ) );
    title->setWordWrap( true );
    v->addWidget( title );

    auto radio = []( const QString& text, const char* name, QBoxLayout* into )
    {
        auto* b = new QRadioButton( text );
        b->setObjectName( QString::fromLatin1( name ) );
        into->addWidget( b );
        return b;
    };

    auto* kinds = new QGroupBox( tr( "Kind" ) );
    auto* k = new QVBoxLayout( kinds );
    m_none = radio( tr( "No swap on the disk" ), "swapNone", k );
    m_swap = radio( tr( "Swap without hibernation" ), "swapPlain", k );
    m_hibernate = radio( tr( "Swap with hibernation (save the session to disk and power off)" ), "swapHibernate", k );
    // Hibernation is offered only where sunshine-swap would set it up (research/300 B10): not in a virtual machine (the image was never written
    // there), not under kernel lockdown (Secure Boot), and only with the "disk" sleep state. The same three tests as in sunshine-swap.
    {
        auto readFile = []( const char* path ) { QFile f( path ); return f.open( QIODevice::ReadOnly ) ? QString::fromUtf8( f.readAll() ) : QString(); };
        const QString state = readFile( "/sys/power/state" );
        const QString lockdown = readFile( "/sys/kernel/security/lockdown" );
        const bool vm = QProcess::execute( "systemd-detect-virt", { "-q" } ) == 0;
        if ( vm || lockdown.contains( "[integrity]" ) || lockdown.contains( "[confidentiality]" )
             || ( !state.isEmpty() && !state.split( ' ' ).contains( "disk" ) && !state.contains( "disk" ) ) )
        {
            m_hibernate->hide();
        }
    }
    v->addWidget( kinds );

    m_sizes = new QGroupBox( tr( "Size" ) );
    auto* s = new QVBoxLayout( m_sizes );
    m_same = radio( tr( "Same as the RAM: %1 GiB" ).arg( m_ram ), "sizeRam", s );
    m_double = radio( tr( "Twice the RAM: %1 GiB" ).arg( 2 * m_ram ), "sizeDouble", s );
    v->addWidget( m_sizes );

    m_note = new QLabel( tr( "The swap is a file inside the system partition. If you encrypt the disk, the swap is encrypted with it." ) );
    m_note->setWordWrap( true );
    m_warning = new QLabel;
    m_warning->setObjectName( QStringLiteral( "swapWarning" ) );
    m_warning->setWordWrap( true );
    v->addWidget( m_note );
    v->addWidget( m_warning );
    m_bios = new QLabel;
    m_bios->setObjectName( QStringLiteral( "swapBios" ) );
    m_bios->setWordWrap( true );
    v->addWidget( m_bios );
    m_bar = new DiskBar;
    m_bar->setObjectName( QStringLiteral( "swapDisk" ) );
    v->addWidget( m_bar );
    v->addStretch();

    m_swap->setChecked( true );
    m_same->setChecked( true );
    for ( auto* b : { m_none, m_swap, m_hibernate, m_same, m_double } )
    {
        connect( b, &QRadioButton::toggled, this, &SwapPage::update_ );
    }
    update_();
}

QString SwapPage::mode() const
{
    return m_hibernate->isChecked() ? QStringLiteral( "hibernate" )
        : m_swap->isChecked()       ? QStringLiteral( "swap" )
                                    : QStringLiteral( "none" );
}

int SwapPage::sizeGiB() const
{
    if ( m_none->isChecked() )
    {
        return 0;
    }
    return m_double->isChecked() ? 2 * m_ram : m_ram;
}

void SwapPage::setSpace( double requiredGiB, quint64 rootBytes, quint64 efiBytes )
{
    m_efi = double( efiBytes ) / GiB;
    m_required = requiredGiB;
    // what is left after the file system is made (metadata, reserved blocks): the job measures this with df, about 90 percent of a
    // reused 30 GiB partition. The same ratio is in sunshinediskguard (before anything is written) and sunshine-swap check.
    m_target = int( rootBytes / 10 * 9 / GiB );
    update_();
}

// an unknown target passes here: the sunshineswapjob@check step still tests it after mounting
// the system itself has to fit whatever swap is chosen ("No swap" used to pass an 8 GiB disk)
bool SwapPage::complete() const { return m_target == 0 || sizeGiB() + m_required <= m_target; }

QVariantMap SwapPage::value() const { return { { "mode", mode() }, { "sizeGiB", sizeGiB() } }; }

QString SwapPage::summary() const
{
    if ( mode() == QLatin1String( "none" ) )
    {
        return tr( "No swap on the disk" );
    }
    return ( mode() == QLatin1String( "hibernate" ) ? tr( "%1 GiB of swap, with hibernation" )
                                                    : tr( "%1 GiB of swap, without hibernation" ) )
        .arg( sizeGiB() );
}

QString SwapPage::biosNote() const
{
    return tr( "No EFI partition: this computer starts in BIOS (legacy) mode." );
}

QList< DiskBar::Part > SwapPage::diskParts() const
{
    QList< DiskBar::Part > parts;
    if ( m_target > 0 && complete() )
    {
        if ( m_efi > 0 )
        {
            parts << DiskBar::Part { tr( "EFI partition (/boot/efi): %1 GiB" ).arg( m_efi, 0, 'f', 1 ), m_efi, QColor( "#d9534f" ) };
        }
        parts << DiskBar::Part { tr( "System (/): %1 GiB free for the system and your files" ).arg( m_target - sizeGiB() ),
                                 double( m_target - sizeGiB() ), QColor( "#ffb86b" ) };
        if ( sizeGiB() > 0 )
        {
            parts << DiskBar::Part { tr( "Swap file, inside the system partition: %1 GiB" ).arg( sizeGiB() ), double( sizeGiB() ),
                                     QColor( "#6aa8ff" ) };
        }
    }
    return parts;
}

QWidget* SwapPage::createDiskPicture() const
{
    const auto parts = diskParts();
    if ( parts.isEmpty() )
    {
        return nullptr;
    }
    auto* w = new QWidget;
    auto* v = new QVBoxLayout( w );
    v->setContentsMargins( 0, 0, 0, 0 );
    if ( m_efi <= 0 )
    {
        auto* bios = new QLabel( biosNote() );
        bios->setWordWrap( true );
        v->addWidget( bios );
    }
    auto* bar = new DiskBar;
    bar->setObjectName( QStringLiteral( "summaryDisk" ) );
    bar->setParts( parts );
    v->addWidget( bar );
    return w;
}

void SwapPage::update_()
{
    m_sizes->setVisible( !m_none->isChecked() );
    QString w;
    if ( !complete() )
    {
        w = sizeGiB() == 0
            ? tr( "<b>The system does not fit.</b> It needs about %1 GiB, but the system partition has %2 GiB. Go back and pick a bigger disk or partition." )
                  .arg( m_required )
                  .arg( m_target )
            : tr( "<b>This swap does not fit.</b> The system needs about %1 GiB and the swap %2 GiB, but the system partition has "
                "%3 GiB. Choose \"No swap on the disk\" (or the RAM size, if you picked twice), or go back and pick a bigger disk or partition." )
                .arg( m_required )
                .arg( sizeGiB() )
                .arg( m_target );
    }
    m_warning->setText( w );
    m_bios->setText( m_target > 0 && m_efi <= 0 ? biosNote() : QString() );
    m_bios->setVisible( !m_bios->text().isEmpty() );
    m_bar->setParts( diskParts() );
    emit completeChanged();
}
