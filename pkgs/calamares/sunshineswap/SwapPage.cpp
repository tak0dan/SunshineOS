// SPDX-License-Identifier: GPL-3.0-or-later
#include "SwapPage.h"

#include <QGroupBox>
#include <QLabel>
#include <QRadioButton>
#include <QVBoxLayout>

static const quint64 GiB = 1024ULL * 1024 * 1024;

int SwapPage::wholeGiB( quint64 bytes ) { return int( ( bytes + GiB - 1 ) / GiB ); }

SwapPage::SwapPage( quint64 ramBytes, bool uefi, QWidget* parent )
    : QWidget( parent )
    , m_ram( qMax( 1, wholeGiB( ramBytes ) ) )
    , m_uefi( uefi )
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
    v->addWidget( kinds );

    m_sizes = new QGroupBox( tr( "Size" ) );
    auto* s = new QVBoxLayout( m_sizes );
    m_same = radio( tr( "Same as the RAM: %1 GiB" ).arg( m_ram ), "sizeRam", s );
    m_double = radio( tr( "Twice the RAM: %1 GiB" ).arg( 2 * m_ram ), "sizeDouble", s );
    v->addWidget( m_sizes );

    m_note = new QLabel( m_uefi
        ? tr( "UEFI install: the plan includes a 2 GiB EFI System Partition mounted at /boot/efi and a Btrfs system partition mounted at /. /home is a Btrfs subvolume, not a separate partition. The selected swap is a file inside the system partition. If you encrypt the disk, the swap is encrypted with it." )
        : tr( "BIOS install: no EFI System Partition is needed. The plan uses a Btrfs system partition mounted at /. /home is a Btrfs subvolume, not a separate partition. The selected swap is a file inside the system partition. If you encrypt the disk, the swap is encrypted with it." ) );
    m_note->setWordWrap( true );
    m_warning = new QLabel;
    m_warning->setObjectName( QStringLiteral( "swapWarning" ) );
    m_warning->setWordWrap( true );
    v->addWidget( m_note );
    v->addWidget( m_warning );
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

void SwapPage::setSpace( double requiredGiB, quint64 rootBytes )
{
    m_required = requiredGiB;
    m_target = int( rootBytes / GiB );
    update_();
}

// an unknown target passes here: the sunshineswapjob@check step still tests it after mounting
bool SwapPage::complete() const { return sizeGiB() == 0 || m_target == 0 || sizeGiB() + m_required <= m_target; }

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

void SwapPage::update_()
{
    m_sizes->setVisible( !m_none->isChecked() );
    QString w;
    if ( !complete() )
    {
        w = tr( "<b>This swap does not fit.</b> The system needs about %1 GiB and the swap %2 GiB, but the system partition has "
                "%3 GiB. Choose \"No swap on the disk\" (or the RAM size, if you picked twice), or go back and pick a bigger disk or partition." )
                .arg( m_required )
                .arg( sizeGiB() )
                .arg( m_target );
    }
    m_warning->setText( w );
    emit completeChanged();
}
