// SPDX-License-Identifier: GPL-3.0-or-later
#include "DbPassPage.h"

#include <QCryptographicHash>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QLabel>
#include <QLineEdit>
#include <QVBoxLayout>

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

DbPassPage::DbPassPage( QWidget* parent )
    : QWidget( parent )
{
    auto* v = new QVBoxLayout( this );
    m_text = new QLabel;
    m_text->setWordWrap( true );
    m_form = new QWidget;
    auto* form = new QVBoxLayout( m_form );
    form->setContentsMargins( 0, 0, 0, 0 );
    m_first = new QLineEdit;
    m_first->setObjectName( QStringLiteral( "dbPassword" ) );
    m_first->setPlaceholderText( tr( "Database password" ) );
    m_second = new QLineEdit;
    m_second->setObjectName( QStringLiteral( "dbPasswordRepeat" ) );
    m_second->setPlaceholderText( tr( "Repeat the database password" ) );
    m_problem = new QLabel;
    for ( auto* e : { m_first, m_second } )
    {
        e->setEchoMode( QLineEdit::Password );
        form->addWidget( e );
        connect( e, &QLineEdit::textChanged, this, &DbPassPage::validate );
    }
    form->addWidget( m_problem );
    v->addWidget( m_text );
    v->addWidget( m_form );
    v->addStretch();
    setNeeded( false );
}

bool DbPassPage::needsPassword( const QVariant& packageOperations )
{
    const QString wanted = QStringLiteral( "sunshine-app-mysql-workbench" );
    for ( const auto& operation : packageOperations.toList() )
    {
        const auto map = operation.toMap();
        for ( const char* key : { "install", "try_install" } )
        {
            for ( const auto& item : map.value( QString::fromLatin1( key ) ).toList() )
            {
                const auto entry = item.toMap();
                const QString name = entry.isEmpty() ? item.toString()
                                                     : entry.value( "package", entry.value( "name" ) ).toString();
                if ( name == wanted )
                {
                    return true;
                }
            }
        }
    }
    return false;
}

QByteArray DbPassPage::nativeHash( const QString& password )
{
    const QByteArray once = QCryptographicHash::hash( password.toUtf8(), QCryptographicHash::Sha1 );
    return "*" + QCryptographicHash::hash( once, QCryptographicHash::Sha1 ).toHex().toUpper();
}

void DbPassPage::setNeeded( bool needed )
{
    m_needed = needed;
    m_text->setText(
        needed ? tr( "<b>Password for your database account</b><br>MySQL Workbench uses the MariaDB server on this computer. "
                     "Its database account has your user name; choose its password." )
               : tr( "<b>Database password</b><br>No database app is ticked, so there is nothing to set here. Press Next." ) );
    m_form->setVisible( needed );
    validate();
}

bool DbPassPage::complete() const
{
    return !m_needed || ( !m_first->text().isEmpty() && m_first->text() == m_second->text() );
}

void DbPassPage::validate()
{
    const bool differ = !m_second->text().isEmpty() && m_first->text() != m_second->text();
    m_problem->setText( differ ? tr( "The passwords are different." ) : QString() );
    emit completeChanged();
}

bool DbPassPage::save( const QString& path ) const
{
    const QByteArray file = QFile::encodeName( path );
    ::unlink( file.constData() );
    if ( !m_needed || !complete() )
    {
        return true;
    }
    const QString folder = QFileInfo( path ).absolutePath();
    QDir().mkpath( folder );
    ::chmod( QFile::encodeName( folder ).constData(), 0700 );
    const int fd = ::open( file.constData(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600 );
    if ( fd < 0 )
    {
        return false;
    }
    const QByteArray line = nativeHash( m_first->text() ) + '\n';
    const bool written = ::write( fd, line.constData(), static_cast< size_t >( line.size() ) ) == line.size();
    return ::close( fd ) == 0 && written;
}
