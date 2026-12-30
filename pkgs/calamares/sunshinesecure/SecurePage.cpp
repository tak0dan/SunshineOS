// SPDX-License-Identifier: GPL-3.0-or-later
#include "SecurePage.h"

#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QHash>
#include <QLabel>
#include <QLineEdit>
#include <QLocale>
#include <QProcess>
#include <QRadioButton>
#include <QRegularExpression>
#include <QVBoxLayout>

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

QString SecurePage::L( const QString& english )
{
    static QHash< QString, QString > table;
    static bool loaded = false;
    if ( !loaded )
    {
        loaded = true;
        const QString lang = QLocale().name().left( 2 );
        QFile f( QStringLiteral( "/usr/share/sunshine-secure/i18n/" ) + lang + QStringLiteral( ".tsv" ) );
        if ( f.open( QIODevice::ReadOnly ) )
        {
            while ( !f.atEnd() )
            {
                const QString line = QString::fromUtf8( f.readLine() ).trimmed();
                const qsizetype tab = line.indexOf( QLatin1Char( '\t' ) );
                if ( tab > 0 && !line.startsWith( QLatin1Char( '#' ) ) )
                {
                    table.insert( line.left( tab ), line.mid( tab + 1 ) );
                }
            }
        }
    }
    return table.value( english, english );
}

QString SecurePage::parseCode( const QByteArray& generated )
{
    // 58 base32 characters (A-Z, 2-7): version (2 bytes), key (32 bytes), check (2 bytes)
    const QString text = QString::fromLatin1( generated ).trimmed();
    static const QRegularExpression shape( QStringLiteral( "^[A-Z2-7]{58}$" ) );
    return shape.match( text ).hasMatch() ? text : QString();
}

bool SecurePage::acknowledged( const QString& code, const QString& typed )
{
    return code.size() >= 4 && typed.trimmed().toUpper() == code.right( 4 );
}

SecurePage::SecurePage( QWidget* parent )
    : QWidget( parent )
{
    auto* v = new QVBoxLayout( this );
    auto* title = new QLabel( L( QStringLiteral( "<b>Protection of your password</b><br>Both choices are fine. You can change your mind later with sunshine-secure." ) ) );
    title->setWordWrap( true );
    m_basic = new QRadioButton( L( QStringLiteral( "Basic protection: the usual Arch login protection (yescrypt). Nothing else changes." ) ) );
    m_basic->setObjectName( QStringLiteral( "secureBasic" ) );
    m_pepper = new QRadioButton( L( QStringLiteral( "Extra protection: a secret key (pepper) is mixed into your login hash, with a recovery code." ) ) );
    m_pepper->setObjectName( QStringLiteral( "securePepper" ) );
    m_explain = new QLabel;
    m_explain->setWordWrap( true );
    m_code = new QLabel;
    m_code->setObjectName( QStringLiteral( "secureCode" ) );
    m_code->setTextInteractionFlags( Qt::TextSelectableByMouse );
    m_code->setWordWrap( true );
    m_ackText = new QLabel( L( QStringLiteral( "To confirm you saved the code, type its last 4 characters:" ) ) );
    m_ack = new QLineEdit;
    m_ack->setObjectName( QStringLiteral( "secureAck" ) );
    m_ack->setMaxLength( 4 );
    m_problem = new QLabel;
    m_problem->setWordWrap( true );
    for ( auto* w : QList< QWidget* > { title, m_basic, m_pepper, m_explain, m_code, m_ackText, m_ack, m_problem } )
    {
        v->addWidget( w );
    }
    v->addStretch();
    connect( m_basic, &QRadioButton::toggled, this, &SecurePage::choiceChanged );
    connect( m_pepper, &QRadioButton::toggled, this, &SecurePage::choiceChanged );
    connect( m_ack, &QLineEdit::textChanged, this, [ this ] { emit completeChanged(); } );
    m_basic->setChecked( true );
    choiceChanged();
}

void SecurePage::setDefaultPeppered( bool peppered )
{
    ( peppered ? m_pepper : m_basic )->setChecked( true );
}

bool SecurePage::peppered() const { return m_pepper->isChecked(); }

void SecurePage::generate()
{
    if ( !m_generated.isEmpty() )
    {
        return;  // one code per run of the installer: going back and forth must not change what the user wrote down
    }
    QProcess p;
    p.start( QStringLiteral( "/usr/bin/sunshine-secure" ), { QStringLiteral( "gen-code" ) } );
    if ( p.waitForFinished( 15000 ) && p.exitCode() == 0 )
    {
        m_generated = parseCode( p.readAllStandardOutput() );
    }
}

void SecurePage::choiceChanged()
{
    const bool on = m_pepper->isChecked();
    if ( on )
    {
        generate();
    }
    const bool usable = on && !m_generated.isEmpty();
    m_explain->setText( on ? L( QStringLiteral( "Stolen password files cannot be cracked without the key. Write the recovery code on paper and keep it off this computer. "
                                                "If both the key and the code are lost, you cannot log in. Without the code nothing here can be recovered." ) )
                           : L( QStringLiteral( "Your password is stored the way every Arch system stores it. This is a complete, normal system." ) ) );
    m_code->setVisible( usable );
    m_ackText->setVisible( usable );
    m_ack->setVisible( usable );
    m_code->setText( usable ? L( QStringLiteral( "Recovery code (shown once):" ) ) + QStringLiteral( "<br><tt>" ) + m_generated + QStringLiteral( "</tt>" ) : QString() );
    m_problem->setText( on && m_generated.isEmpty() ? L( QStringLiteral( "The recovery code could not be made here; choose basic protection or try again." ) ) : QString() );
    emit completeChanged();
}

bool SecurePage::complete() const
{
    return !m_pepper->isChecked() || ( !m_generated.isEmpty() && acknowledged( m_generated, m_ack->text() ) );
}

bool SecurePage::save( const QString& path ) const
{
    const QByteArray file = QFile::encodeName( path );
    ::unlink( file.constData() );
    if ( !m_pepper->isChecked() || !complete() )
    {
        return true;  // basic protection (or not acknowledged): no file, the install job does nothing
    }
    const QString folder = QFileInfo( path ).absolutePath();
    QDir().mkpath( folder );
    ::chmod( QFile::encodeName( folder ).constData(), 0700 );
    const int fd = ::open( file.constData(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600 );
    if ( fd < 0 )
    {
        return false;
    }
    const QByteArray line = m_generated.toLatin1() + '\n';
    const bool written = ::write( fd, line.constData(), static_cast< size_t >( line.size() ) ) == line.size();
    return ::close( fd ) == 0 && written;
}
