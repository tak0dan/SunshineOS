// SPDX-License-Identifier: GPL-3.0-or-later
#include "UpgradePage.h"

#include <QButtonGroup>
#include <QComboBox>
#include <QDir>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QRadioButton>
#include <QRegularExpression>
#include <QScrollBar>
#include <QStackedWidget>
#include <QTemporaryFile>
#include <QVBoxLayout>

namespace
{
QLabel* wrapped( const QString& text )
{
    auto* l = new QLabel( text );
    l->setWordWrap( true );
    return l;
}
}  // namespace

UpgradePage::UpgradePage( QWidget* parent )
    : QWidget( parent )
{
    m_stack = new QStackedWidget;
    auto* outer = new QVBoxLayout( this );
    outer->addWidget( m_stack );
    buildChoice();

    auto* progress = new QWidget;
    auto* pl = new QVBoxLayout( progress );
    m_status = wrapped( QString() );
    m_log = new QPlainTextEdit;
    m_log->setReadOnly( true );
    m_log->setMaximumBlockCount( 5000 );
    m_log->setFont( QFont( QStringLiteral( "monospace" ) ) );
    m_after = new QPushButton;
    m_after->hide();
    pl->addWidget( m_status );
    pl->addWidget( m_log, 1 );
    pl->addWidget( m_after, 0, Qt::AlignRight );
    m_stack->addWidget( progress );
}

UpgradePage::~UpgradePage() = default;

void UpgradePage::buildChoice()
{
    auto* page = new QWidget;
    auto* v = new QVBoxLayout( page );
    v->addWidget( wrapped( tr( "<b>Sunshine OS is already installed on this computer.</b>" ) ) );
    m_upgrade = new QRadioButton( tr( "Upgrade it and keep my files" ) );
    m_fresh = new QRadioButton( tr( "Install from scratch (press Next; you choose the disk later)" ) );
    auto* what = new QButtonGroup( page );
    what->addButton( m_upgrade );
    what->addButton( m_fresh );
    m_upgrade->setChecked( true );
    v->addWidget( m_upgrade );
    v->addWidget( m_fresh );

    m_systems = new QComboBox;
    m_summary = wrapped( tr( "Looking for installed systems…" ) );
    v->addWidget( m_systems );
    v->addWidget( m_summary );

    // After the system: first the packages to keep, then the accounts.
    m_options = new QWidget;
    auto* options = new QVBoxLayout( m_options );
    options->setContentsMargins( 0, 0, 0, 0 );
    m_steps = new QStackedWidget;
    options->addWidget( m_steps );
    auto* packagesStep = new QWidget;
    auto* accountsStep = new QWidget;
    auto* right = new QVBoxLayout( packagesStep );
    auto* left = new QVBoxLayout( accountsStep );
    right->setContentsMargins( 0, 0, 0, 0 );
    left->setContentsMargins( 0, 0, 0, 0 );
    m_steps->addWidget( packagesStep );
    m_steps->addWidget( accountsStep );

    left->addWidget( wrapped( tr( "<b>Step 2 of 2: people who used this system</b>" ) ) );
    m_preserve = new QRadioButton( tr( "Keep their accounts, passwords and home folders" ) );
    m_merge = new QRadioButton( tr( "Merge all home folders into the new account" ) );
    auto* users = new QButtonGroup( page );
    users->addButton( m_preserve );
    users->addButton( m_merge );
    m_preserve->setChecked( true );
    left->addWidget( m_preserve );
    left->addWidget( m_merge );
    left->addWidget( wrapped( tr( "<small>Merging joins folders with the same name and adds the owner's name to every file, "
                                  "for example “report (alice).pdf”. Hidden settings go to “Merged settings”.</small>" ) ) );
    left->addWidget( wrapped( tr( "<b>New account</b> (created in both cases)" ) ) );
    m_user = new QLineEdit;
    m_user->setPlaceholderText( tr( "User name" ) );
    m_pass = new QLineEdit;
    m_pass->setPlaceholderText( tr( "Password" ) );
    m_pass->setEchoMode( QLineEdit::Password );
    m_pass2 = new QLineEdit;
    m_pass2->setPlaceholderText( tr( "Repeat the password" ) );
    m_pass2->setEchoMode( QLineEdit::Password );
    for ( auto* e : { m_user, m_pass, m_pass2 } )
    {
        left->addWidget( e );
        connect( e, &QLineEdit::textChanged, this, &UpgradePage::validate );
    }
    left->addStretch();

    right->addWidget( wrapped( tr( "<b>Step 1 of 2: packages to keep</b><br><small>Programs you installed that the new system does not include. "
                                   "Tick the ones you want. Those that cannot be installed now are installed at the first update.</small>" ) ) );
    m_filter = new QLineEdit;
    m_filter->setPlaceholderText( tr( "Search" ) );
    m_packages = new QListWidget;
    auto* all = new QPushButton( tr( "Tick all shown" ) );
    auto* none = new QPushButton( tr( "Untick all shown" ) );
    auto* buttons = new QHBoxLayout;
    buttons->addWidget( all );
    buttons->addWidget( none );
    buttons->addStretch();
    right->addWidget( m_filter );
    right->addWidget( m_packages, 1 );
    right->addLayout( buttons );
    auto tickShown = [ this ]( Qt::CheckState state )
    {
        for ( int i = 0; i < m_packages->count(); ++i )
        {
            if ( !m_packages->item( i )->isHidden() )
            {
                m_packages->item( i )->setCheckState( state );
            }
        }
    };
    connect( all, &QPushButton::clicked, this, [ tickShown ] { tickShown( Qt::Checked ); } );
    connect( none, &QPushButton::clicked, this, [ tickShown ] { tickShown( Qt::Unchecked ); } );
    connect( m_filter, &QLineEdit::textChanged, this,
             [ this ]( const QString& text )
             {
                 for ( int i = 0; i < m_packages->count(); ++i )
                 {
                     m_packages->item( i )->setHidden( !m_packages->item( i )->text().contains( text, Qt::CaseInsensitive ) );
                 }
             } );
    v->addWidget( m_options, 1 );

    auto* bottom = new QHBoxLayout;
    m_problem = wrapped( QString() );
    m_previous = new QPushButton( tr( "Back to the packages" ) );
    m_continue = new QPushButton( tr( "Continue to the accounts" ) );
    m_start = new QPushButton( tr( "Upgrade now" ) );
    m_start->setEnabled( false );
    bottom->addWidget( m_problem, 1 );
    bottom->addWidget( m_previous );
    bottom->addWidget( m_continue );
    bottom->addWidget( m_start );
    v->addLayout( bottom );

    connect( m_upgrade, &QRadioButton::toggled, this, &UpgradePage::choiceChanged );
    connect( m_systems, &QComboBox::currentIndexChanged, this, &UpgradePage::loadPackages );
    connect( m_start, &QPushButton::clicked, this, &UpgradePage::start );
    connect( m_previous, &QPushButton::clicked, this, [ this ] { showStep( 0 ); } );
    connect( m_continue, &QPushButton::clicked, this, [ this ] { showStep( 1 ); } );
    showStep( 0 );
    m_stack->addWidget( page );
}

bool UpgradePage::freshInstallChosen() const { return !busyOrDone() && ( m_fresh->isChecked() || ( m_detected && m_found.isEmpty() ) ); }

void UpgradePage::activate()
{
    if ( !m_detected )
    {
        detect();
    }
    emit navigationChanged();
}

void UpgradePage::showStep( int step )
{
    m_steps->setCurrentIndex( step );
    validate();
}

void UpgradePage::choiceChanged()
{
    m_options->setEnabled( m_upgrade->isChecked() );
    validate();
    emit navigationChanged();
}

void UpgradePage::detect()
{
    auto* p = new QProcess( this );
    connect( p, &QProcess::finished, this,
             [ this, p ]
             {
                 m_found = QJsonDocument::fromJson( p->readAllStandardOutput() ).array();
                 m_detected = true;
                 for ( const auto& value : m_found )
                 {
                     const auto o = value.toObject();
                     m_systems->addItem( QStringLiteral( "%1 — %2" ).arg( o.value( "release" ).toString(), o.value( "device" ).toString() ) );
                 }
                 if ( m_found.isEmpty() )
                 {
                     m_summary->setText( tr( "No installed Sunshine OS was found. Press Next to install." ) );
                     m_fresh->setChecked( true );
                 }
                 p->deleteLater();
                 validate();
                 emit navigationChanged();
             } );
    p->start( m_engine, { "detect", "--json" } );
}

QString UpgradePage::device() const
{
    const int i = m_systems->currentIndex();
    return i >= 0 && i < m_found.size() ? m_found.at( i ).toObject().value( "device" ).toString() : QString();
}

void UpgradePage::loadPackages()
{
    const int i = m_systems->currentIndex();
    if ( i < 0 || i >= m_found.size() )
    {
        return;
    }
    const auto o = m_found.at( i ).toObject();
    QStringList names;
    for ( const auto& u : o.value( "users" ).toArray() )
    {
        names << u.toObject().value( "name" ).toString();
    }
    QString flavor = o.value( "flavor" ).toString( QStringLiteral( "sol" ) );
    flavor[ 0 ] = flavor.at( 0 ).toUpper();
    QString text = tr( "Accounts: %1. File system: %2. Its Sun stays %3. Nothing is formatted; the old system is kept until you remove it." )
                       .arg( names.isEmpty() ? tr( "none" ) : names.join( ", " ), o.value( "fs" ).toString(), flavor );
    if ( o.value( "encrypted" ).toBool() )
    {
        text += tr( "<br><b>This system is encrypted: upgrading in place is not supported yet.</b>" );
    }
    m_summary->setText( text );
    m_listing = true;     // "Continue" waits for the list: nobody skips past packages that were not shown yet
    showStep( 0 );
    m_packages->clear();
    m_packages->addItem( tr( "Reading the installed packages…" ) );
    auto* p = new QProcess( this );
    const QString dev = device();
    connect( p, &QProcess::finished, this,
             [ this, p, dev ]( int code )
             {
                 if ( dev == device() )
                 {
                     m_packages->clear();
                     const auto rows = QJsonDocument::fromJson( p->readAllStandardOutput() ).array();
                     for ( const auto& row : rows )
                     {
                         const auto r = row.toObject();
                         auto* item = new QListWidgetItem( r.value( "name" ).toString(), m_packages );
                         item->setData( Qt::UserRole, r.value( "name" ).toString() );
                         item->setToolTip( r.value( "origin" ).toString() );
                         item->setFlags( item->flags() | Qt::ItemIsUserCheckable );
                         item->setCheckState( Qt::Unchecked );
                     }
                     if ( code != 0 )
                     {
                         auto* failed = new QListWidgetItem(
                             tr( "The installed packages could not be read: none of them can be kept here." ), m_packages );
                         failed->setFlags( Qt::ItemIsEnabled );
                     }
                     m_listing = false;
                     validate();
                 }
                 p->deleteLater();
             } );
    p->start( m_engine, { "packages", dev, "--json" } );
    validate();
}

void UpgradePage::validate()
{
    QString problem;
    static const QRegularExpression valid( QStringLiteral( "^[a-z_][a-z0-9_-]{0,30}$" ) );
    const int i = m_systems->currentIndex();
    const auto o = i >= 0 && i < m_found.size() ? m_found.at( i ).toObject() : QJsonObject();
    bool taken = false;
    for ( const auto& u : o.value( "users" ).toArray() )
    {
        taken = taken || u.toObject().value( "name" ).toString() == m_user->text();
    }
    if ( o.isEmpty() || o.value( "encrypted" ).toBool() )
    {
        problem = QStringLiteral( " " );
    }
    else if ( !m_user->text().isEmpty() && !valid.match( m_user->text() ).hasMatch() )
    {
        problem = tr( "User names use lowercase letters, digits, - and _." );
    }
    else if ( taken )
    {
        problem = tr( "That account exists already: the new account needs a new name." );
    }
    else if ( m_pass->text() != m_pass2->text() )
    {
        problem = tr( "The passwords are different." );
    }
    else if ( m_user->text().isEmpty() || m_pass->text().isEmpty() )
    {
        problem = QStringLiteral( " " );
    }
    const bool accounts = m_steps->currentIndex() == 1;
    const bool usable = !o.isEmpty() && !o.value( "encrypted" ).toBool() && m_upgrade->isChecked() && !m_busy;
    m_problem->setText( accounts ? problem : QString() );
    m_previous->setVisible( accounts );
    m_continue->setVisible( !accounts );
    m_start->setVisible( accounts );
    m_continue->setEnabled( usable && !m_listing );
    m_start->setEnabled( usable && accounts && problem.isEmpty() );
}

void UpgradePage::start()
{
    const auto answer = QMessageBox::question(
        this, tr( "Upgrade now?" ),
        tr( "The system on %1 will be replaced by the new one. Your files stay. %2\n\nBack up anything you cannot lose before continuing." )
            .arg( device(), m_merge->isChecked() ? tr( "All home folders will be merged into %1." ).arg( m_user->text() ) : QString() ) );
    if ( answer != QMessageBox::Yes )
    {
        return;
    }
    // QTemporaryFile is created readable by its owner (root) only; the password never appears on a command line.
    m_secret = std::make_unique< QTemporaryFile >( QDir::tempPath() + "/sunshine-upgrade-secret-XXXXXX" );
    m_plan = std::make_unique< QTemporaryFile >( QDir::tempPath() + "/sunshine-upgrade-plan-XXXXXX" );
    if ( !m_secret->open() || !m_plan->open() )
    {
        m_problem->setText( tr( "Could not create temporary files." ) );
        return;
    }
    m_secret->write( m_pass->text().toUtf8() + '\n' );
    m_secret->flush();
    QJsonArray keep;
    for ( int i = 0; i < m_packages->count(); ++i )
    {
        auto* item = m_packages->item( i );
        if ( item->checkState() == Qt::Checked && !item->data( Qt::UserRole ).toString().isEmpty() )
        {
            keep.append( item->data( Qt::UserRole ).toString() );
        }
    }
    const QJsonObject plan { { "device", device() },
                             { "users_mode", m_merge->isChecked() ? "merge" : "preserve" },
                             { "new_user", m_user->text() },
                             { "password_file", m_secret->fileName() },
                             { "packages", keep } };
    m_plan->write( QJsonDocument( plan ).toJson() );
    m_plan->flush();
    m_pass->clear();
    m_pass2->clear();

    m_busy = true;
    emit navigationChanged();
    m_stack->setCurrentIndex( 1 );
    m_status->setText( tr( "<b>Upgrading. Do not turn the computer off or close the installer.</b>" ) );
    m_run = new QProcess( this );
    m_run->setProcessChannelMode( QProcess::MergedChannels );
    connect( m_run, &QProcess::readyRead, this,
             [ this ]
             {
                 QString text = QString::fromUtf8( m_run->readAll() );
                 text.remove( QRegularExpression( QStringLiteral( "\x1b\\[[0-9;?]*[A-Za-z]" ) ) );
                 text.replace( '\r', '\n' );
                 m_log->moveCursor( QTextCursor::End );
                 m_log->insertPlainText( text );
                 m_log->verticalScrollBar()->setValue( m_log->verticalScrollBar()->maximum() );
             } );
    connect( m_run, &QProcess::finished, this, [ this ]( int code ) { finished( code ); } );
    // As its own systemd unit the upgrade keeps running (and can still undo itself) even if this window is closed.
    m_run->start( "systemd-run", { "--pipe", "--wait", "--collect", "--quiet", "--unit=sunshine-upgrade", m_engine, "apply", m_plan->fileName() } );
}

void UpgradePage::finished( int code )
{
    m_busy = false;
    m_done = code == 0;
    m_secret.reset();
    m_plan.reset();
    m_after->show();
    m_after->disconnect();
    if ( code == 0 )
    {
        m_status->setText( tr( "<b>Upgrade finished.</b> Remove the installation medium and restart." ) );
        m_after->setText( tr( "Restart now" ) );
        connect( m_after, &QPushButton::clicked, this, [] { QProcess::startDetached( "systemctl", { "reboot" } ); } );
    }
    else
    {
        m_status->setText( tr( "<b>The upgrade did not finish.</b> The log says what happened and whether the previous system was restored. "
                               "Full log: /var/log/sunshine-install.log" ) );
        m_after->setText( tr( "Back" ) );
        connect( m_after, &QPushButton::clicked, this,
                 [ this ]
                 {
                     m_after->hide();
                     m_stack->setCurrentIndex( 0 );
                     validate();
                 } );
    }
    emit navigationChanged();
}
