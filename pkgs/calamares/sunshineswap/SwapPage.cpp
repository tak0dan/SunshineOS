// SPDX-License-Identifier: GPL-3.0-or-later
#include "SwapPage.h"

#include <QDir>
#include <QFile>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QRadioButton>
#include <QRegularExpression>
#include <QSpinBox>
#include <QVBoxLayout>

static const quint64 GiB = 1024ULL * 1024 * 1024;

int SwapPage::wholeGiB( quint64 bytes ) { return int( ( bytes + GiB - 1 ) / GiB ); }

quint64 SwapPage::largestDisk( const QString& sysBlock )
{
    static const QRegularExpression notADisk( QStringLiteral( "^(loop|ram|zram|sr|fd|dm-|md)" ) );
    quint64 largest = 0;
    for ( const auto& name : QDir( sysBlock ).entryList( QDir::Dirs | QDir::NoDotAndDotDot ) )
    {
        QFile f( sysBlock + '/' + name + QStringLiteral( "/size" ) );
        if ( !notADisk.match( name ).hasMatch() && f.open( QIODevice::ReadOnly ) )
        {
            largest = qMax( largest, f.readAll().trimmed().toULongLong() * 512 );
        }
    }
    return largest;
}

SwapPage::SwapPage( quint64 ramBytes, quint64 largestDiskBytes, QWidget* parent )
    : QWidget( parent )
    , m_ram( qMax( 1, wholeGiB( ramBytes ) ) )
    , m_disk( int( largestDiskBytes / GiB ) )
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
    auto* row = new QHBoxLayout;
    m_custom = new QRadioButton( tr( "Another amount:" ) );
    m_custom->setObjectName( QStringLiteral( "sizeCustom" ) );
    m_spin = new QSpinBox;
    m_spin->setObjectName( QStringLiteral( "sizeGiB" ) );
    m_spin->setAccessibleName( tr( "Swap size in GiB" ) );
    m_spin->setRange( 1, 9999 );
    m_spin->setValue( m_ram );
    m_spin->setSuffix( tr( " GiB" ) );
    row->addWidget( m_custom );
    row->addWidget( m_spin );
    row->addStretch();
    s->addLayout( row );
    v->addWidget( m_sizes );

    m_note = new QLabel( tr( "The swap is a file inside the system partition. If you encrypt the disk, the swap is encrypted with it." ) );
    m_note->setWordWrap( true );
    m_warning = new QLabel;
    m_warning->setObjectName( QStringLiteral( "swapWarning" ) );
    m_warning->setWordWrap( true );
    v->addWidget( m_note );
    v->addWidget( m_warning );
    v->addStretch();

    m_none->setChecked( true );
    m_same->setChecked( true );
    for ( auto* b : { m_none, m_swap, m_hibernate, m_same, m_double, m_custom } )
    {
        connect( b, &QRadioButton::toggled, this, &SwapPage::update_ );
    }
    connect( m_spin, &QSpinBox::valueChanged, this, &SwapPage::update_ );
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
    return m_custom->isChecked() ? m_spin->value() : m_double->isChecked() ? 2 * m_ram : m_ram;
}

void SwapPage::setRequiredGiB( double gib )
{
    m_required = gib;
    update_();
}

// shortcut: only the largest disk is known here; the sunshineswapjob@check step tests the chosen one after mounting
bool SwapPage::complete() const { return sizeGiB() == 0 || m_disk == 0 || sizeGiB() + m_required <= m_disk; }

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
    m_spin->setEnabled( m_custom->isChecked() );
    QStringList w;
    if ( !complete() )
    {
        w << tr( "Too big: the system needs about %1 GiB and the swap %2 GiB, but the largest disk holds %3 GiB." )
                 .arg( m_required )
                 .arg( sizeGiB() )
                 .arg( m_disk );
    }
    if ( mode() == QLatin1String( "hibernate" ) && sizeGiB() < m_ram )
    {
        w << tr( "Warning: the swap is smaller than the RAM. Hibernation fails whenever the memory in use does not fit." );
    }
    m_warning->setText( w.join( QStringLiteral( "<br>" ) ) );
    emit completeChanged();
}
