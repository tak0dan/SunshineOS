// SPDX-License-Identifier: GPL-3.0-or-later
#include "StarMap.h"

#include <QApplication>
#include <QCheckBox>
#include <QDir>
#include <QFile>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QKeyEvent>
#include <QLabel>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPixmap>
#include <QRandomGenerator>
#include <QRadialGradient>
#include <QRegularExpression>
#include <QProcess>
#include <QScrollArea>
#include <QLocale>
#include <QSet>
#include <QSlider>
#include <QVBoxLayout>
#include <QtMath>
#include <algorithm>

StarMap::StarMap( QWidget* parent )
    : QWidget( parent )
{
    setMouseTracking( true );
    setFocusPolicy( Qt::StrongFocus );
    setMinimumSize( 420, 320 );
    QRandomGenerator random( 1969 );  // the same sky every time
    for ( int i = 0; i < 320; ++i )
    {
        m_dust.append( { random.generateDouble(), random.generateDouble(), 0.4 + 1.4 * qPow( random.generateDouble(), 3 ),
                         random.generateDouble() * 6.283, 0.4 + 1.8 * random.generateDouble() } );
    }
    m_clock.start();
    m_timer.setInterval( 33 );
    connect( &m_timer, &QTimer::timeout, this, &StarMap::tick );
    m_networkTimer.setInterval( 8000 );
    connect( &m_networkTimer, &QTimer::timeout, this, &StarMap::checkNetworkAvailability );
}

void StarMap::setFlavors( const QVector< Flavor >& flavors )
{
    m_flavors = flavors;
    m_networkReady = false;
    updateAvailability();
    m_chosen = -1;
    for ( int i = 0; i < m_flavors.size(); ++i )
        if ( m_flavors[ i ].available ) { m_chosen = i; m_flavors[ i ].glow = 1.0; break; }
    bool needsNetwork = false;
    for ( const auto& flavor : m_flavors )
    {
        needsNetwork = needsNetwork || ( flavor.released && flavor.networkRequired );
    }
    if ( needsNetwork )
    {
        checkNetworkAvailability();
        m_networkTimer.start();
    }
    emit chosenChanged();
    update();
}

void StarMap::setFilters( int maximumStability, bool onlineOnly )
{
    m_maximumStability = std::clamp( maximumStability, 0, 3 );
    m_onlineOnly = onlineOnly;
    updateAvailability();
    if ( m_chosen < 0 )
    {
        for ( int i = 0; i < m_flavors.size(); ++i )
            if ( m_flavors[ i ].available ) { m_chosen = i; break; }
    }
    emit chosenChanged();
    update();
}

void StarMap::updateAvailability()
{
    for ( auto& flavor : m_flavors )
    {
        flavor.available = flavor.released && flavor.stability >= 0 && flavor.stability <= m_maximumStability
            && matchesInstallMode( flavor ) && ( !flavor.networkRequired || m_networkReady );
    }
}

bool StarMap::matchesInstallMode( const Flavor& flavor ) const
{
    const bool online = flavor.installationMethods.contains( QStringLiteral( "online" ) );
    const bool offline = flavor.installationMethods.contains( QStringLiteral( "offline" ) );
    return m_onlineOnly ? online && !offline : offline;
}

QString StarMap::availabilityReason( const Flavor& flavor ) const
{
    if ( !flavor.released ) return tr( "Preview only; not released yet" );
    static const QStringList levels{ QStringLiteral( "Stable" ), QStringLiteral( "Beta" ), QStringLiteral( "Alpha" ), QStringLiteral( "Preview" ) };
    if ( flavor.stability > m_maximumStability ) return tr( "Raise the stability filter to %1" ).arg( levels.value( flavor.stability ) );
    if ( !matchesInstallMode( flavor ) )
    {
        if ( m_onlineOnly && flavor.installationMethods.contains( QStringLiteral( "offline" ) ) )
            return tr( "This Sun also supports offline installation" );
        return m_onlineOnly ? tr( "No online-only installer is available" ) : tr( "Enable Only Online Installation" );
    }
    if ( flavor.networkRequired && !m_networkReady ) return tr( "Connect to the internet to select this Sun" );
    return {};
}

const Flavor* StarMap::chosen() const { return m_chosen >= 0 ? &m_flavors.at( m_chosen ) : nullptr; }

QPointF StarMap::position( int index ) const { return { m_flavors[ index ].x * width(), m_flavors[ index ].y * height() }; }

void StarMap::showEvent( QShowEvent* ) { m_timer.start(); }
void StarMap::hideEvent( QHideEvent* ) { m_timer.stop(); }

void StarMap::checkNetworkAvailability()
{
    if ( m_networkCheck && m_networkCheck->state() != QProcess::NotRunning )
    {
        return;
    }
    if ( !m_networkCheck )
    {
        m_networkCheck = new QProcess( this );
        m_networkCheck->setProgram( QStringLiteral( "curl" ) );
        m_networkCheck->setArguments( { QStringLiteral( "-fsS" ), QStringLiteral( "--connect-timeout" ),
                                        QStringLiteral( "4" ), QStringLiteral( "--max-time" ), QStringLiteral( "6" ),
                                        QStringLiteral( "https://cache.nixos.org/nix-cache-info" ) } );
        connect( m_networkCheck, qOverload<int, QProcess::ExitStatus>( &QProcess::finished ), this,
                 [ this ]( int code, QProcess::ExitStatus status ) {
            const bool ready = status == QProcess::NormalExit && code == 0;
            if ( ready == m_networkReady )
            {
                return;
            }
            m_networkReady = ready;
            updateAvailability();
            if ( m_chosen < 0 )
            {
                for ( int i = 0; i < m_flavors.size(); ++i )
                {
                    if ( m_flavors[ i ].available )
                    {
                        m_chosen = i;
                        break;
                    }
                }
            }
            emit chosenChanged();
            update();
        } );
    }
    m_networkCheck->start();
}

void StarMap::tick()
{
    for ( int i = 0; i < m_flavors.size(); ++i )
    {
        auto& f = m_flavors[ i ];
        f.glow += ( ( i == m_chosen ? 1.0 : 0.0 ) - f.glow ) * 0.14;
        f.hover += ( ( i == m_hovered ? 1.0 : 0.0 ) - f.hover ) * 0.22;
    }
    update();
}

int StarMap::starAt( const QPointF& point ) const
{
    for ( int i = 0; i < m_flavors.size(); ++i )
    {
        const QPointF d = point - position( i );
        if ( std::hypot( d.x(), d.y() ) < 34 )
        {
            return i;
        }
    }
    return -1;
}

void StarMap::choose( int index )
{
    if ( index >= 0 && m_flavors[ index ].available && index != m_chosen )
    {
        for ( auto& f : m_flavors )  // moons belong to the Sun they were ticked for
        {
            for ( auto& moon : f.moons )
            {
                moon.ticked = false;
            }
        for ( auto& option : f.options )
        {
            option.ticked = false;
        }
        }
        m_chosen = index;
        emit chosenChanged();
    }
}

void StarMap::setMoonTicked( int moon, bool ticked )
{
    if ( m_chosen < 0 || moon < 0 || moon >= m_flavors[ m_chosen ].moons.size() )
    {
        return;
    }
    m_flavors[ m_chosen ].moons[ moon ].ticked = ticked;
    update();
}

QStringList StarMap::tickedMoons() const
{
    QStringList ids;
    if ( m_chosen >= 0 )
    {
        for ( const auto& moon : m_flavors.at( m_chosen ).moons )
        {
            if ( moon.ticked )
            {
                ids << moon.id;
            }
        }
    }
    return ids;
}

QStringList StarMap::tickedMoonNames() const
{
    QStringList names;
    if ( m_chosen >= 0 )
    {
        for ( const auto& moon : m_flavors.at( m_chosen ).moons )
        {
            if ( moon.ticked )
            {
                names << moon.name;
            }
        }
    }
    return names;
}

void StarMap::setOptionTicked( int option, bool ticked )
{
    if ( m_chosen < 0 || option < 0 || option >= m_flavors[ m_chosen ].options.size() ) return;
    m_flavors[ m_chosen ].options[ option ].ticked = ticked;
}

QStringList StarMap::tickedOptions() const
{
    QStringList ids;
    if ( m_chosen >= 0 ) for ( const auto& option : m_flavors.at( m_chosen ).options ) if ( option.ticked ) ids << option.id;
    return ids;
}

QStringList StarMap::tickedOptionNames() const
{
    QStringList names;
    if ( m_chosen >= 0 ) for ( const auto& option : m_flavors.at( m_chosen ).options ) if ( option.ticked ) names << option.name;
    return names;
}

void StarMap::mouseMoveEvent( QMouseEvent* e )
{
    const int at = starAt( e->position() );
    if ( at != m_hovered )
    {
        m_hovered = at;
        setCursor( at >= 0 && m_flavors[ at ].available ? Qt::PointingHandCursor : Qt::ArrowCursor );
        emit looking( at );
    }
}

void StarMap::leaveEvent( QEvent* )
{
    m_hovered = -1;
    emit looking( -1 );
}

void StarMap::mousePressEvent( QMouseEvent* e )
{
    setFocus();
    choose( starAt( e->position() ) );
    emit looking( starAt( e->position() ) );
}

void StarMap::keyPressEvent( QKeyEvent* e )
{
    const int step = ( e->key() == Qt::Key_Right || e->key() == Qt::Key_Down ) ? 1 : ( e->key() == Qt::Key_Left || e->key() == Qt::Key_Up ) ? -1 : 0;
    if ( step == 0 || m_flavors.isEmpty() )
    {
        QWidget::keyPressEvent( e );
        return;
    }
    for ( int n = 1; n <= m_flavors.size(); ++n )
    {
        const int i = ( m_chosen + step * n + m_flavors.size() * n ) % m_flavors.size();
        if ( m_flavors[ i ].available )
        {
            choose( i );
            emit looking( -1 );
            return;
        }
    }
}

void StarMap::paintEvent( QPaintEvent* )
{
    const double t = m_clock.elapsed() / 1000.0;
    QPainter p( this );
    p.setRenderHint( QPainter::Antialiasing );
    QPainterPath frame;
    frame.addRoundedRect( rect(), 18, 18 );
    p.setClipPath( frame );

    QRadialGradient sky( width() * 0.42, height() * 0.45, std::max( width(), height() ) * 0.85 );
    sky.setColorAt( 0.0, QColor( 34, 30, 62 ) );
    sky.setColorAt( 0.55, QColor( 17, 16, 36 ) );
    sky.setColorAt( 1.0, QColor( 7, 7, 17 ) );
    p.fillRect( rect(), sky );

    // two soft nebulae
    const struct
    {
        double x, y, r;
        QColor c;
    } clouds[] = { { 0.72, 0.24, 0.42, QColor( 110, 90, 190, 46 ) }, { 0.2, 0.78, 0.36, QColor( 210, 110, 90, 34 ) } };
    for ( const auto& c : clouds )
    {
        const QPointF at( c.x * width(), c.y * height() );
        QRadialGradient g( at, c.r * width() );
        g.setColorAt( 0, c.c );
        g.setColorAt( 1, QColor( c.c.red(), c.c.green(), c.c.blue(), 0 ) );
        p.fillRect( rect(), g );
    }

    p.setPen( Qt::NoPen );
    for ( const auto& d : m_dust )
    {
        const int alpha = int( 70 + 90 * ( 0.5 + 0.5 * std::sin( t * d.speed + d.phase ) ) * std::min( 1.0, d.size ) );
        p.setBrush( QColor( 225, 228, 255, alpha ) );
        p.drawEllipse( QPointF( d.x * width(), d.y * height() ), d.size, d.size );
    }

    // Constellation edges come from the map data, not from list order.
    QPen line( QColor( 200, 205, 255, 38 ), 1.0, Qt::DashLine );
    p.setPen( line );
    for ( int i = 0; i < m_flavors.size(); ++i )
    {
        for ( const auto& parent : m_flavors[ i ].connectedTo )
        {
            for ( int j = 0; j < m_flavors.size(); ++j )
            {
                if ( m_flavors[ j ].id == parent )
                {
                    p.drawLine( position( i ), position( j ) );
                    break;
                }
            }
        }
    }

    for ( int i = 0; i < m_flavors.size(); ++i )
    {
        const Flavor& f = m_flavors[ i ];
        const QPointF at = position( i );
        const double dim = f.available ? 1.0 : 0.42;
        const QColor displayColor = f.networkRequired && !f.available ? QColor( 119, 122, 139 ) : f.color;
        const double core = 5.0 + 6.0 * f.magnitude + 17.0 * f.glow + 2.5 * f.hover;
        const double breathe = 1.0 + 0.06 * std::sin( t * 2.1 + i ) * f.glow;

        const double halo = core * ( 3.3 + 1.2 * f.glow ) * breathe;
        QRadialGradient g( at, halo );
        QColor c = displayColor;
        c.setAlphaF( ( 0.42 + 0.3 * f.glow + 0.15 * f.hover ) * dim );
        g.setColorAt( 0.0, c );
        c.setAlphaF( 0.12 * dim );
        g.setColorAt( 0.45, c );
        c.setAlphaF( 0.0 );
        g.setColorAt( 1.0, c );
        p.setPen( Qt::NoPen );
        p.setBrush( g );
        p.drawEllipse( at, halo, halo );

        if ( f.glow > 0.03 )
        {
            // corona rays turning slowly
            p.save();
            p.translate( at );
            p.rotate( t * 6.0 );
            QColor ray = displayColor;
            ray.setAlphaF( 0.30 * f.glow );
            p.setPen( QPen( ray, 1.4, Qt::SolidLine, Qt::RoundCap ) );
            for ( int r = 0; r < 16; ++r )
            {
                const double length = core * ( ( r % 2 ) ? 1.85 : 2.35 ) * ( 1.0 + 0.08 * std::sin( t * 3 + r ) );
                p.drawLine( QPointF( core * 1.28, 0 ), QPointF( length, 0 ) );
                p.rotate( 22.5 );
            }
            p.restore();
            // one moon on its own orbit for each ticked moon (unticked ones are not drawn)
            for ( int n = 0; n < f.moons.size(); ++n )
            {
                if ( !f.moons[ n ].ticked )
                {
                    continue;
                }
                const double rx = core * 2.6 + 12.0 * n, ry = rx * 0.46;
                p.save();
                p.translate( at );
                p.rotate( -14 + 7 * ( n % 3 ) );
                p.setPen( QPen( QColor( 255, 232, 194, int( 44 * f.glow ) ), 1.0 ) );
                p.setBrush( Qt::NoBrush );
                p.drawEllipse( QPointF( 0, 0 ), rx, ry );
                const double angle = t * ( 1.1 - 0.09 * n ) + n * 1.9;
                const QPointF spot( rx * std::cos( angle ), ry * std::sin( angle ) );
                const double radius = 4.0 + ( n % 3 );
                p.setPen( Qt::NoPen );
                p.setBrush( QColor( 255, 232, 194, int( 40 * f.glow ) ) );
                p.drawEllipse( spot, radius * 2.2, radius * 2.2 );
                p.setBrush( QColor( 255, 232, 194, int( 90 * f.glow ) ) );
                p.drawEllipse( spot, radius * 1.5, radius * 1.5 );
                p.setBrush( QColor( 255, 232, 194, int( 255 * f.glow ) ) );
                p.drawEllipse( spot, radius, radius );
                p.restore();
            }
            // one planet for each thing this Sun brings (when it has no moons)
            for ( int n = 0; n < ( f.moons.isEmpty() ? f.features.size() : 0 ); ++n )
            {
                const double rx = core * 2.7 + 17.0 * n, ry = rx * 0.46;
                QColor orbit( 230, 232, 255, int( 52 * f.glow ) );
                p.setPen( QPen( orbit, 1.0 ) );
                p.setBrush( Qt::NoBrush );
                p.save();
                p.translate( at );
                p.rotate( -14 );
                p.drawEllipse( QPointF( 0, 0 ), rx, ry );
                const double angle = t * ( 0.75 - 0.14 * n ) + n * 2.1;
                p.setPen( Qt::NoPen );
                QColor planet = QColor::fromHslF( float( std::fmod( 0.08 + 0.27 * n, 1.0 ) ), 0.6f, 0.72f );
                planet.setAlphaF( f.glow );
                p.setBrush( planet );
                p.drawEllipse( QPointF( rx * std::cos( angle ), ry * std::sin( angle ) ), 4.2, 4.2 );
                p.restore();
            }
        }

        QRadialGradient body( at - QPointF( core * 0.25, core * 0.3 ), core * 1.25 );
        QColor bright = QColor( 255, 253, 246 );
        bright.setAlphaF( dim );
        QColor edge = displayColor;
        edge.setAlphaF( dim );
        body.setColorAt( 0.0, bright );
        body.setColorAt( 1.0, edge );
        p.setPen( Qt::NoPen );
        p.setBrush( body );
        p.drawEllipse( at, core, core );

        if ( !f.available )
        {
            p.setPen( QPen( QColor( 220, 222, 255, int( 70 + 80 * f.hover ) ), 1.0, Qt::DotLine ) );
            p.setBrush( Qt::NoBrush );
            p.drawEllipse( at, core + 9, core + 9 );
        }

        QFont name = font();
        name.setPointSizeF( 11.0 + 3.0 * f.glow );
        name.setBold( f.glow > 0.5 );
        p.setFont( name );
        p.setPen( QColor( 244, 240, 255, int( 235 * ( f.available ? 1.0 : 0.55 ) ) ) );
        const double below = core + 14 + 26 * f.glow;
        p.drawText( QRectF( at.x() - 90, at.y() + below, 180, 24 ), Qt::AlignHCenter | Qt::AlignTop, f.name );
        if ( !f.available )
        {
            name.setPointSizeF( 8.5 );
            name.setBold( false );
            p.setFont( name );
            p.setPen( QColor( 200, 202, 235, 120 ) );
            QString reason = availabilityReason( f );
            if ( reason.startsWith( tr( "Raise the stability filter" ) ) ) reason = tr( "higher stability" );
            else if ( reason == tr( "No online-only installer is available" ) ) reason = tr( "offline installer only" );
            else if ( reason == tr( "This Sun also supports offline installation" ) ) reason = tr( "online and offline installer" );
            else if ( reason == tr( "Enable Only Online Installation" ) ) reason = tr( "online installer only" );
            else if ( reason == tr( "Connect to the internet to select this Sun" ) ) reason = tr( "internet required" );
            else reason = tr( "unreleased" );
            p.drawText( QRectF( at.x() - 90, at.y() + below + 19, 180, 18 ), Qt::AlignHCenter | Qt::AlignTop, reason );
        }
    }
}

StarMapPage::StarMapPage( QWidget* parent )
    : QWidget( parent )
{
    auto* title = new QLabel( tr( "<span style='font-size:18pt; font-weight:600'>Choose your Sun</span><br>"
                                  "Every star is a flavor of Sunshine OS. Click one, or use the arrow keys." ) );
    title->setWordWrap( true );
    m_map = new StarMap;

    auto* filters = new QWidget;
    auto* filterLayout = new QVBoxLayout( filters );
    filterLayout->setContentsMargins( 0, 0, 0, 0 );
    filterLayout->setSpacing( 4 );
    auto* maturity = new QHBoxLayout;
    auto* maturityTitle = new QLabel( tr( "Release stability" ) );
    maturityTitle->setStyleSheet( "font-weight: 700; color: #ffe8c2;" );
    m_stabilityName = new QLabel;
    m_stabilityName->setMinimumWidth( 70 );
    maturity->addWidget( maturityTitle );
    maturity->addStretch();
    maturity->addWidget( m_stabilityName );
    m_stabilitySlider = new QSlider( Qt::Horizontal );
    m_stabilitySlider->setRange( 0, 3 );
    m_stabilitySlider->setTickPosition( QSlider::TicksBelow );
    m_stabilitySlider->setTickInterval( 1 );
    m_stabilitySlider->setAccessibleName( tr( "Release stability filter" ) );
    m_stabilitySlider->setToolTip( tr( "Show Suns at this stability level and more stable levels." ) );
    auto* levels = new QHBoxLayout;
    levels->setContentsMargins( 0, 0, 0, 0 );
    for ( const auto& level : { tr( "Stable" ), tr( "Beta" ), tr( "Alpha" ), tr( "Preview" ) } )
    {
        auto* label = new QLabel( level );
        label->setStyleSheet( "color: #b9b4d0; font-size: 8pt;" );
        levels->addWidget( label, 1, Qt::AlignHCenter );
    }
    auto* methodRow = new QHBoxLayout;
    m_onlineOnly = new QCheckBox( tr( "Only Online Installation" ) );
    m_onlineOnly->setToolTip( tr( "When off, show Suns that also support offline installation." ) );
    m_installMethodName = new QLabel;
    m_installMethodName->setStyleSheet( "color: #b9b4d0;" );
    methodRow->addWidget( m_onlineOnly );
    methodRow->addStretch();
    methodRow->addWidget( m_installMethodName );
    filterLayout->addLayout( maturity );
    filterLayout->addWidget( m_stabilitySlider );
    filterLayout->addLayout( levels );
    filterLayout->addLayout( methodRow );
    connect( m_stabilitySlider, &QSlider::valueChanged, this, [ this ] { applyFilters(); } );
    connect( m_onlineOnly, &QCheckBox::toggled, this, [ this ] { applyFilters(); } );

    auto* card = new QWidget;
    card->setObjectName( "starCard" );
    card->setAttribute( Qt::WA_StyledBackground );
    card->setStyleSheet( "#starCard { background: rgba(255,255,255,14); border: 1px solid rgba(255,255,255,40); border-radius: 18px; }" );
    card->setFixedWidth( 290 );
    auto* inside = new QVBoxLayout( card );
    inside->setContentsMargins( 18, 18, 10, 18 );
    inside->setSpacing( 10 );
    for ( QLabel** label : { &m_name, &m_tagline, &m_description, &m_features, &m_state, &m_moonsTitle } )
    {
        *label = new QLabel;
        ( *label )->setWordWrap( true );
        ( *label )->setStyleSheet( "background: transparent;" );
    }
    m_moonsTitle->setStyleSheet( "background: transparent; color: #ffe8c2; font-weight: 700;" );
    m_moonsTitle->hide();

    // everything under the tagline scrolls, so nothing is clipped however many moons a Sun has
    m_scroll = new QScrollArea;
    m_scroll->setWidgetResizable( true );
    m_scroll->setFrameShape( QFrame::NoFrame );
    m_scroll->setHorizontalScrollBarPolicy( Qt::ScrollBarAlwaysOff );
    m_scroll->setFocusPolicy( Qt::NoFocus );
    m_scroll->setStyleSheet( "QScrollArea { background: transparent; border: none; }"
                             "QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }"
                             "QScrollBar::handle:vertical { background: #8a7a62; border-radius: 4px; min-height: 24px; }"
                             "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
                             "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }" );
    m_scroll->viewport()->setAutoFillBackground( false );
    auto* scrolled = new QWidget;
    scrolled->setObjectName( "starScrolled" );
    scrolled->setStyleSheet( "#starScrolled { background: transparent; }" );
    auto* list = new QVBoxLayout( scrolled );
    list->setContentsMargins( 0, 0, 8, 0 );
    list->setSpacing( 10 );
    list->addWidget( m_description );
    list->addWidget( m_features );
    list->addWidget( m_moonsTitle );
    m_moonsHost = new QWidget;
    m_moonsHost->setStyleSheet( "background: transparent;" );
    m_moonsHost->setLayout( new QVBoxLayout );
    m_moonsHost->layout()->setContentsMargins( 0, 0, 0, 0 );
    m_moonsHost->layout()->setSpacing( 0 );
    list->addWidget( m_moonsHost );
    list->addStretch();
    m_scroll->setWidget( scrolled );

    inside->addWidget( m_name );
    m_logo = new QLabel;
    m_logo->setAlignment( Qt::AlignCenter );
    m_logo->setFixedSize( 96, 96 );
    m_logo->setStyleSheet( "background: transparent;" );
    inside->insertWidget( 0, m_logo, 0, Qt::AlignHCenter );
    inside->addWidget( m_tagline );
    inside->addWidget( m_scroll, 1 );
    inside->addWidget( m_state );

    auto* row = new QHBoxLayout;
    row->setSpacing( 14 );
    row->addWidget( m_map, 1 );
    row->addWidget( card );
    auto* page = new QVBoxLayout( this );
    page->addWidget( title );
    page->addWidget( filters );
    page->addLayout( row, 1 );
    setFocusProxy( m_map );

    connect( m_map, &StarMap::looking, this, &StarMapPage::describe );
    connect( m_map, &StarMap::chosenChanged, this, [ this ] {
        const auto& flavors = m_map->flavors();
        for ( int fi = 0; fi < m_boxes.size(); ++fi )  // reflect model state after Sun or availability changes
        {
            for ( int mi = 0; mi < m_boxes[ fi ].size(); ++mi )
            {
                QCheckBox* box = m_boxes[ fi ][ mi ];
                const QSignalBlocker blocker( box );
                const bool ticked = fi < flavors.size() && mi < flavors[ fi ].moons.size() && flavors[ fi ].moons[ mi ].ticked;
                box->setChecked( ticked );
            }
            for ( int oi = 0; oi < m_optionBoxes[ fi ].size(); ++oi )
            {
                QCheckBox* box = m_optionBoxes[ fi ][ oi ];
                const QSignalBlocker blocker( box );
                const bool ticked = fi < flavors.size() && oi < flavors[ fi ].options.size() && flavors[ fi ].options[ oi ].ticked;
                box->setChecked( ticked );
            }
        }
        describe( -1 );
        emit selectionValidityChanged();
    } );
    // Tab to a tick box deep in the list: scroll it into view
    connect( qApp, &QApplication::focusChanged, this, [ this ]( QWidget*, QWidget* now ) {
        if ( now && m_scroll->widget()->isAncestorOf( now ) )
        {
            m_scroll->ensureWidgetVisible( now );
        }
    } );
}

void StarMapPage::buildMoonPanels()
{
    for ( QWidget* panel : m_panels )
    {
        if ( panel )
        {
            panel->hide();
            panel->deleteLater();
        }
    }
    m_panels.clear();
    m_boxes.clear();
    m_optionBoxes.clear();
    const auto& flavors = m_map->flavors();
    for ( int fi = 0; fi < flavors.size(); ++fi )
    {
        const Flavor& f = flavors.at( fi );
        QWidget* panel = nullptr;
        QVector< QCheckBox* > boxes;
        QVector< QCheckBox* > optionBoxes;
        if ( !f.moons.isEmpty() || !f.options.isEmpty() )
        {
            panel = new QWidget;
            panel->setStyleSheet( "QWidget { background: transparent; }"
                                  "QCheckBox { color: #efe5d0; font-weight: 700; spacing: 8px; }"
                                  "QCheckBox:focus { color: #ffffff; }"
                                  "QCheckBox:disabled { color: #8a7a62; }"
                                  "QCheckBox::indicator { width: 15px; height: 15px; border: 1px solid #8a7a62; border-radius: 4px; background: #1d1526; }"
                                  "QCheckBox::indicator:checked { background: #ff9654; border-color: #ffe8c2; }"
                                  "QCheckBox::indicator:focus { border-color: #ffe8c2; }"
                                  "QCheckBox::indicator:disabled { border-color: #4a4052; background: #17101e; }"
                                  "QLabel { color: #8a7a62; font-size: 8pt; font-weight: 400; }" );
            auto* column = new QVBoxLayout( panel );
            column->setContentsMargins( 0, 0, 0, 0 );
            column->setSpacing( 8 );
            for ( int mi = 0; mi < f.moons.size(); ++mi )
            {
                const Moon& moon = f.moons.at( mi );
                auto* box = new QCheckBox( moon.name );
                box->setToolTip( moon.description );
                box->setAccessibleDescription( moon.description );
                connect( box, &QCheckBox::toggled, this, [ this, fi, mi ]( bool on ) {
                    if ( fi == m_map->chosenIndex() )  // only your own Sun's moons can be ticked
                    {
                        m_map->setMoonTicked( mi, on );
                    }
                } );
                auto* text = new QLabel( moon.description );
                text->setWordWrap( true );
                text->setToolTip( moon.description );
                text->setContentsMargins( 24, 0, 0, 0 );
                column->addWidget( box );
                column->addWidget( text );
                boxes << box;
            }
            if ( !f.options.isEmpty() )
            {
                auto* heading = new QLabel( tr( "System settings (off by default)" ) );
                heading->setStyleSheet( "color: #ffe8c2; font-weight: 700;" );
                column->addWidget( heading );
            }
            for ( int oi = 0; oi < f.options.size(); ++oi )
            {
                const SunOption& option = f.options.at( oi );
                auto* box = new QCheckBox( option.name );
                box->setToolTip( option.description );
                box->setAccessibleDescription( option.description );
                connect( box, &QCheckBox::toggled, this, [ this, fi, oi ]( bool on ) {
                    if ( fi == m_map->chosenIndex() ) m_map->setOptionTicked( oi, on );
                } );
                auto* text = new QLabel( option.description );
                text->setWordWrap( true );
                text->setToolTip( option.description );
                text->setContentsMargins( 24, 0, 0, 0 );
                column->addWidget( box );
                column->addWidget( text );
                optionBoxes << box;
            }
            panel->hide();
            m_moonsHost->layout()->addWidget( panel );
        }
        m_panels << panel;
        m_boxes << boxes;
        m_optionBoxes << optionBoxes;
    }
}

void StarMapPage::describe( int index )
{
    const int shown = index >= 0 ? index : m_map->chosenIndex();
    const Flavor* f = shown >= 0 && shown < m_map->flavors().size() ? &m_map->flavors().at( shown ) : nullptr;
    if ( !f )
    {
        if ( m_loadOk )
        {
            m_name->clear();
            m_logo->clear();
            m_tagline->clear();
            m_description->clear();
            m_features->clear();
            m_state->setText( tr( "No released Sun matches these filters." ) );
        }
        return;
    }
    const bool mine = shown == m_map->chosenIndex();
    const bool hasMoons = !f->moons.isEmpty();
    const bool hasOptions = !f->options.isEmpty();
    m_name->setText( QStringLiteral( "<span style='font-size:20pt; font-weight:700; color:%1'>%2</span>" ).arg( f->color.name(), f->name.toHtmlEscaped() ) );
    const QPixmap logo( f->logoPath );
    m_logo->setPixmap( logo.isNull() ? QPixmap() : logo.scaled( 88, 88, Qt::KeepAspectRatio, Qt::SmoothTransformation ) );
    m_logo->setVisible( !logo.isNull() );
    m_tagline->setText( QStringLiteral( "<i>%1</i>" ).arg( f->tagline.toHtmlEscaped() ) );
    m_description->setText( f->description.toHtmlEscaped() );
    QString list;
    if ( !hasMoons )
    {
        for ( const auto& item : f->features )
        {
            list += QStringLiteral( "<p style='margin:3px 0'>✦ %1</p>" ).arg( item.toHtmlEscaped() );
        }
    }
    if ( !f->note.isEmpty() )
    {
        list += QStringLiteral( "<p style='color:#b9b4d0'><small>%1</small></p>" ).arg( f->note.toHtmlEscaped() );
    }
    m_features->setText( list );
    m_features->setVisible( !list.isEmpty() );

    for ( int i = 0; i < m_panels.size(); ++i )
    {
        if ( m_panels[ i ] )
        {
            m_panels[ i ]->setEnabled( i == shown && mine );  // a star under the pointer is only described
            m_panels[ i ]->setVisible( i == shown );
        }
        for ( QCheckBox* box : m_optionBoxes.value( i ) )
        {
            box->setEnabled( i == shown && mine );
        }
    }
    m_moonsTitle->setVisible( hasMoons || hasOptions );
    m_moonsTitle->setText( mine ? tr( "Optional moons and system settings" ) : tr( "Options (make this your Sun to select them)" ) );

    m_state->setText( !f->available ? m_map->availabilityReason( *f )
                                    : mine ? tr( "<b style='color:#ffc46b'>☀ This is your Sun</b>" ) : tr( "Click to make it your Sun" ) );
}

void StarMapPage::applyFilters()
{
    if ( !m_loadOk ) return;
    const int level = std::clamp( m_stabilitySlider->value(), 0, int( m_stabilityLevels.size() ) - 1 );
    m_stabilityName->setText( m_stabilityLevels.value( level ).toUpper() );
    m_installMethodName->setText( m_onlineOnly->isChecked() ? m_onlineOnlyFilterName : m_bothModesFilterName );
    m_map->setFilters( level, m_onlineOnly->isChecked() );
    emit selectionValidityChanged();
}

void StarMapPage::load( const QString& folder, const QString& methodsFile )
{
    m_loadOk = false;
    QFile methodData( methodsFile );
    auto invalidMethods = [ this ]( const QString& message ) {
        m_state->setText( message );
        m_name->clear();
        m_logo->clear();
        m_tagline->clear();
        m_description->clear();
        m_features->clear();
        m_map->setFlavors( {} );
    };
    if ( !methodData.open( QIODevice::ReadOnly ) )
    {
        invalidMethods( tr( "Installer method data is missing. This installation cannot continue." ) );
        return;
    }
    QJsonParseError methodsError;
    const QJsonObject methodRoot = QJsonDocument::fromJson( methodData.readAll(), &methodsError ).object();
    if ( methodsError.error != QJsonParseError::NoError || methodRoot.value( "schema_version" ).toInt() != 1 )
    {
        invalidMethods( tr( "Installer method data is invalid. This installation cannot continue." ) );
        return;
    }
    const QJsonArray stability = methodRoot.value( "stability_levels" ).toArray();
    m_stabilityLevels.clear();
    for ( const auto& item : stability ) m_stabilityLevels << item.toString();
    if ( m_stabilityLevels != QStringList{ QStringLiteral( "stable" ), QStringLiteral( "beta" ), QStringLiteral( "alpha" ), QStringLiteral( "preview" ) } )
    {
        invalidMethods( tr( "Installer stability levels are missing or out of order." ) );
        return;
    }
    m_defaultStability = m_stabilityLevels.indexOf( methodRoot.value( "default_stability" ).toString() );
    if ( m_defaultStability < 0 )
    {
        invalidMethods( tr( "The default installer stability is invalid." ) );
        return;
    }
    QSet<QString> filterIds;
    bool hasOfflineFilter = false, hasOnlineFilter = false, hasDefaultFilter = false;
    for ( const auto& item : methodRoot.value( "filters" ).toArray() )
    {
        const auto filter = item.toObject();
        const QString id = filter.value( "id" ).toString();
        if ( id.isEmpty() || filterIds.contains( id ) )
        {
            invalidMethods( tr( "Installer method filters contain an empty or duplicate ID." ) );
            return;
        }
        filterIds.insert( id );
        if ( id == QStringLiteral( "online-and-offline" ) && filter.value( "require" ).toString() == QStringLiteral( "offline" ) )
        {
            hasOfflineFilter = !filter.value( "name" ).toString().isEmpty();
            m_bothModesFilterName = filter.value( "name" ).toString();
        }
        if ( id == QStringLiteral( "online-only" ) && filter.value( "require" ).toString() == QStringLiteral( "online-only" ) )
        {
            hasOnlineFilter = !filter.value( "name" ).toString().isEmpty();
            m_onlineOnlyFilterName = filter.value( "name" ).toString();
        }
        if ( filter.value( "default" ).toBool() )
        {
            if ( hasDefaultFilter )
            {
                invalidMethods( tr( "Installer method filters have more than one default." ) );
                return;
            }
            hasDefaultFilter = true;
            if ( id != QStringLiteral( "online-and-offline" ) && id != QStringLiteral( "online-only" ) )
            {
                invalidMethods( tr( "Installer method data has an unknown default filter." ) );
                return;
            }
            m_defaultOnlineOnly = id == QStringLiteral( "online-only" );
        }
    }
    if ( !hasOfflineFilter || !hasOnlineFilter || !hasDefaultFilter || filterIds.size() != 2 )
    {
        invalidMethods( tr( "Installer method filters are incomplete." ) );
        return;
    }
    m_onlineOnly->setText( m_onlineOnlyFilterName );
    const QJsonObject sunMethods = methodRoot.value( "suns" ).toObject();
    if ( sunMethods.isEmpty() )
    {
        invalidMethods( tr( "Installer methods do not list any Suns." ) );
        return;
    }

    // Translations: <folder>/i18n/<language>.json, { sun: { tagline, description, needs_network, features[], moons{id:{name,description}}, options{...} } }.
    // A missing file, Sun or key keeps the English text of the flavor file.
    QJsonObject translations;
    {
        QFile tfile( QDir( folder ).filePath( QStringLiteral( "i18n/" ) + QLocale().name().left( 2 ) + QStringLiteral( ".json" ) ) );
        if ( QLocale().name().left( 2 ) != QStringLiteral( "en" ) && tfile.open( QIODevice::ReadOnly ) )
        {
            translations = QJsonDocument::fromJson( tfile.readAll() ).object();
        }
    }
    const auto text = []( const QJsonObject& mine, const QString& key, const QString& english ) {
        const QString value = mine.value( key ).toString();
        return value.isEmpty() ? english : value;
    };
    QVector< Flavor > flavors;
    const QDir dir( folder );
    const QRegularExpression idPattern( QStringLiteral( "^[a-z0-9-]{1,30}$" ) );
    for ( const auto& name : dir.entryList( { "*.json" }, QDir::Files, QDir::Name ) )
    {
        QFile file( dir.filePath( name ) );
        if ( !file.open( QIODevice::ReadOnly ) )
        {
            continue;
        }
        const auto o = QJsonDocument::fromJson( file.readAll() ).object();
        if ( o.value( "id" ).toString().isEmpty() )
        {
            continue;
        }
        Flavor f;
        f.id = o.value( "id" ).toString();
        f.logoPath = dir.filePath( f.id + QStringLiteral( "/logo.png" ) );
        f.name = o.value( "name" ).toString( f.id );
        const QJsonObject mine = translations.value( f.id ).toObject();
        f.tagline = text( mine, "tagline", o.value( "tagline" ).toString() );
        f.description = text( mine, "description", o.value( "description" ).toString() );
        f.note = text( mine, "needs_network", o.value( "needs_network" ).toString() );
        const QJsonArray englishFeatures = o.value( "features" ).toArray();
        const QJsonArray myFeatures = mine.value( "features" ).toArray();
        for ( int n = 0; n < englishFeatures.size(); ++n )
        {
            // the translated list is used only when it has as many items as the English one
            f.features << ( myFeatures.size() == englishFeatures.size() ? myFeatures.at( n ) : englishFeatures.at( n ) ).toString();
        }
        for ( const auto& item : o.value( "connected_to" ).toArray() )
        {
            const QString parent = item.toString();
            if ( idPattern.match( parent ).hasMatch() && !f.connectedTo.contains( parent ) ) f.connectedTo << parent;
        }
        for ( const auto& item : o.value( "moons" ).toArray() )  // malformed entries are skipped
        {
            if ( f.moons.size() >= 12 || !item.isObject() )
            {
                continue;
            }
            const auto m = item.toObject();
            Moon moon;
            moon.id = m.value( "id" ).toString();
            if ( !idPattern.match( moon.id ).hasMatch() )
            {
                continue;
            }
            bool seen = false;
            for ( const auto& other : f.moons )
            {
                seen = seen || other.id == moon.id;
            }
            if ( seen )
            {
                continue;
            }
            const QJsonObject myMoon = mine.value( "moons" ).toObject().value( moon.id ).toObject();
            moon.name = text( myMoon, "name", m.value( "name" ).toString( moon.id ) );
            if ( moon.name.isEmpty() )
            {
                moon.name = moon.id;
            }
            moon.description = text( myMoon, "description", m.value( "description" ).toString() );
            f.moons.append( moon );
        }
        for ( const auto& item : o.value( "options" ).toArray() )
        {
            if ( f.options.size() >= 8 || !item.isObject() ) continue;
            const auto value = item.toObject();
            SunOption option;
            option.id = value.value( "id" ).toString();
            if ( !idPattern.match( option.id ).hasMatch() ) continue;
            bool duplicate = false;
            for ( const auto& other : f.options ) duplicate = duplicate || other.id == option.id;
            if ( duplicate ) continue;
            const QJsonObject myOption = mine.value( "options" ).toObject().value( option.id ).toObject();
            option.name = text( myOption, "name", value.value( "name" ).toString( option.id ) );
            option.description = text( myOption, "description", value.value( "description" ).toString() );
            f.options.append( option );
        }
        f.color = QColor( o.value( "color" ).toString( "#ffffff" ) );
        f.x = std::clamp( o.value( "x" ).toDouble( 0.5 ), 0.08, 0.92 );
        f.y = std::clamp( o.value( "y" ).toDouble( 0.5 ), 0.1, 0.86 );
        f.magnitude = o.value( "magnitude" ).toDouble( 0.6 );
        f.released = o.value( "available" ).toBool( false );
        f.stability = m_stabilityLevels.indexOf( o.value( "stability" ).toString() );
        if ( f.stability < 0 || !sunMethods.contains( f.id ) )
        {
            invalidMethods( tr( "Sun %1 has no valid stability or installation method data." ).arg( f.id ) );
            return;
        }
        for ( const auto& method : sunMethods.value( f.id ).toArray() )
        {
            const QString methodId = method.toString();
            if ( methodId != QStringLiteral( "online" ) && methodId != QStringLiteral( "offline" ) )
            {
                invalidMethods( tr( "Sun %1 has an unsupported installation method." ).arg( f.id ) );
                return;
            }
            if ( !f.installationMethods.contains( methodId ) ) f.installationMethods << methodId;
        }
        if ( f.installationMethods.isEmpty() )
        {
            invalidMethods( tr( "Sun %1 has no installation method." ).arg( f.id ) );
            return;
        }
        f.networkRequired = o.value( "network_required" ).toBool( f.id == QStringLiteral( "sirius" ) ||
                                                                  f.id == QStringLiteral( "eirwen" ) );
        f.order = o.value( "order" ).toInt( 99 );
        flavors.append( f );
    }
    for ( const auto& id : sunMethods.keys() )
    {
        const bool found = std::any_of( flavors.cbegin(), flavors.cend(), [ &id ]( const Flavor& flavor ) { return flavor.id == id; } );
        if ( !found )
        {
            invalidMethods( tr( "Installer methods refer to an unknown Sun: %1" ).arg( id ) );
            return;
        }
    }
    std::stable_sort( flavors.begin(), flavors.end(), []( const Flavor& a, const Flavor& b ) { return a.order < b.order; } );
    if ( flavors.isEmpty() )  // never leave the installer without a choice
    {
        Flavor sol;
        sol.id = QStringLiteral( "sol" );
        sol.name = QStringLiteral( "Sol" );
        sol.color = QColor( "#ffc46b" );
        sol.available = true;
        flavors.append( sol );
    }
    m_map->setFlavors( flavors );
    m_stabilitySlider->setValue( m_defaultStability );
    m_onlineOnly->setChecked( m_defaultOnlineOnly );
    m_loadOk = true;
    applyFilters();
    buildMoonPanels();
    describe( -1 );
}

QString StarMapPage::chosen() const { return m_map->chosen() ? m_map->chosen()->id : QString(); }
QString StarMapPage::chosenName() const { return m_map->chosen() ? m_map->chosen()->name : QString(); }
QStringList StarMapPage::chosenMoons() const { return m_map->tickedMoons(); }
QStringList StarMapPage::chosenMoonNames() const { return m_map->tickedMoonNames(); }
QStringList StarMapPage::chosenOptions() const { return m_map->tickedOptions(); }
QStringList StarMapPage::chosenOptionNames() const { return m_map->tickedOptionNames(); }

QString StarMapPage::choiceText() const
{
    return chosen() + QLatin1Char( '\n' ) + chosenMoons().join( QLatin1Char( ' ' ) ) + QLatin1Char( '\n' )
        + chosenOptions().join( QLatin1Char( ' ' ) ) + QLatin1Char( '\n' );
}
