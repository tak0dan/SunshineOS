// SPDX-License-Identifier: GPL-3.0-or-later
#include "StarMap.h"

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
#include <QRandomGenerator>
#include <QRadialGradient>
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
}

void StarMap::setFlavors( const QVector< Flavor >& flavors )
{
    m_flavors = flavors;
    for ( int i = 0; i < m_flavors.size(); ++i )
    {
        if ( m_chosen < 0 && m_flavors[ i ].available )
        {
            m_chosen = i;
            m_flavors[ i ].glow = 1.0;
        }
    }
    emit chosenChanged();
    update();
}

const Flavor* StarMap::chosen() const { return m_chosen >= 0 ? &m_flavors.at( m_chosen ) : nullptr; }

QPointF StarMap::position( int index ) const { return { m_flavors[ index ].x * width(), m_flavors[ index ].y * height() }; }

void StarMap::showEvent( QShowEvent* ) { m_timer.start(); }
void StarMap::hideEvent( QHideEvent* ) { m_timer.stop(); }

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
        m_chosen = index;
        emit chosenChanged();
    }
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

    // the constellation: released and future stars in order
    QPen line( QColor( 200, 205, 255, 38 ), 1.0, Qt::DashLine );
    p.setPen( line );
    for ( int i = 1; i < m_flavors.size(); ++i )
    {
        p.drawLine( position( i - 1 ), position( i ) );
    }

    for ( int i = 0; i < m_flavors.size(); ++i )
    {
        const Flavor& f = m_flavors[ i ];
        const QPointF at = position( i );
        const double dim = f.available ? 1.0 : 0.42;
        const double core = 5.0 + 6.0 * f.magnitude + 17.0 * f.glow + 2.5 * f.hover;
        const double breathe = 1.0 + 0.06 * std::sin( t * 2.1 + i ) * f.glow;

        const double halo = core * ( 3.3 + 1.2 * f.glow ) * breathe;
        QRadialGradient g( at, halo );
        QColor c = f.color;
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
            QColor ray = f.color;
            ray.setAlphaF( 0.30 * f.glow );
            p.setPen( QPen( ray, 1.4, Qt::SolidLine, Qt::RoundCap ) );
            for ( int r = 0; r < 16; ++r )
            {
                const double length = core * ( ( r % 2 ) ? 1.85 : 2.35 ) * ( 1.0 + 0.08 * std::sin( t * 3 + r ) );
                p.drawLine( QPointF( core * 1.28, 0 ), QPointF( length, 0 ) );
                p.rotate( 22.5 );
            }
            p.restore();
            // one planet for each thing this Sun brings
            for ( int n = 0; n < f.features.size(); ++n )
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
        QColor edge = f.color;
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
            p.drawText( QRectF( at.x() - 90, at.y() + below + 19, 180, 18 ), Qt::AlignHCenter | Qt::AlignTop, tr( "future release" ) );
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

    auto* card = new QWidget;
    card->setObjectName( "starCard" );
    card->setAttribute( Qt::WA_StyledBackground );
    card->setStyleSheet( "#starCard { background: rgba(255,255,255,14); border: 1px solid rgba(255,255,255,40); border-radius: 18px; }" );
    card->setFixedWidth( 270 );
    auto* inside = new QVBoxLayout( card );
    inside->setContentsMargins( 18, 18, 18, 18 );
    inside->setSpacing( 10 );
    for ( QLabel** label : { &m_name, &m_tagline, &m_description, &m_features, &m_state } )
    {
        *label = new QLabel;
        ( *label )->setWordWrap( true );
        ( *label )->setStyleSheet( "background: transparent;" );
        if ( label != &m_state )
        {
            inside->addWidget( *label );
        }
    }
    inside->addStretch();
    inside->addWidget( m_state );

    auto* row = new QHBoxLayout;
    row->setSpacing( 14 );
    row->addWidget( m_map, 1 );
    row->addWidget( card );
    auto* page = new QVBoxLayout( this );
    page->addWidget( title );
    page->addLayout( row, 1 );
    setFocusProxy( m_map );

    connect( m_map, &StarMap::looking, this, &StarMapPage::describe );
    connect( m_map, &StarMap::chosenChanged, this, [ this ] { describe( -1 ); } );
}

void StarMapPage::describe( int index )
{
    const Flavor* f = index >= 0 ? &m_map->flavors().at( index ) : m_map->chosen();
    if ( !f )
    {
        return;
    }
    m_name->setText( QStringLiteral( "<span style='font-size:20pt; font-weight:700; color:%1'>%2</span>" ).arg( f->color.name(), f->name.toHtmlEscaped() ) );
    m_tagline->setText( QStringLiteral( "<i>%1</i>" ).arg( f->tagline.toHtmlEscaped() ) );
    m_description->setText( f->description.toHtmlEscaped() );
    QString list;
    for ( const auto& item : f->features )
    {
        list += QStringLiteral( "<p style='margin:3px 0'>✦ %1</p>" ).arg( item.toHtmlEscaped() );
    }
    if ( !f->note.isEmpty() )
    {
        list += QStringLiteral( "<p style='color:#b9b4d0'><small>%1</small></p>" ).arg( f->note.toHtmlEscaped() );
    }
    m_features->setText( list );
    const bool mine = m_map->chosen() && f->id == m_map->chosen()->id;
    m_state->setText( !f->available ? tr( "Not released yet" )
                                    : mine ? tr( "<b style='color:#ffc46b'>☀ This is your Sun</b>" ) : tr( "Click to make it your Sun" ) );
}

void StarMapPage::load( const QString& folder )
{
    QVector< Flavor > flavors;
    const QDir dir( folder );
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
        f.name = o.value( "name" ).toString( f.id );
        f.tagline = o.value( "tagline" ).toString();
        f.description = o.value( "description" ).toString();
        f.note = o.value( "needs_network" ).toString();
        for ( const auto& item : o.value( "features" ).toArray() )
        {
            f.features << item.toString();
        }
        f.color = QColor( o.value( "color" ).toString( "#ffffff" ) );
        f.x = std::clamp( o.value( "x" ).toDouble( 0.5 ), 0.08, 0.92 );
        f.y = std::clamp( o.value( "y" ).toDouble( 0.5 ), 0.1, 0.86 );
        f.magnitude = o.value( "magnitude" ).toDouble( 0.6 );
        f.available = o.value( "available" ).toBool( false );
        f.order = o.value( "order" ).toInt( 99 );
        flavors.append( f );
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
    describe( -1 );
}

QString StarMapPage::chosen() const { return m_map->chosen() ? m_map->chosen()->id : QStringLiteral( "sol" ); }
QString StarMapPage::chosenName() const { return m_map->chosen() ? m_map->chosen()->name : QStringLiteral( "Sol" ); }
