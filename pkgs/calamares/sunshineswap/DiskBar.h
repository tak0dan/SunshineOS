// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QPainter>
#include <QWidget>

// What the disk will look like: the EFI partition, the system partition and the swap file inside it.
class DiskBar : public QWidget
{
public:
    struct Part
    {
        QString text;
        double gib;
        QColor colour;
    };

    explicit DiskBar( QWidget* parent = nullptr )
        : QWidget( parent )
    {
    }

    void setParts( const QList< Part >& parts )
    {
        m_parts = parts;
        setVisible( !parts.isEmpty() );
        updateGeometry();
        update();
    }

    QSize sizeHint() const override { return { 400, 28 + int( m_parts.size() ) * ( fontMetrics().height() + 6 ) }; }
    QSize minimumSizeHint() const override { return sizeHint(); }

protected:
    void paintEvent( QPaintEvent* ) override
    {
        double total = 0;
        for ( const Part& p : m_parts )
        {
            total += p.gib;
        }
        if ( total <= 0 )
        {
            return;
        }
        QPainter painter( this );
        painter.setPen( Qt::NoPen );
        // every part stays visible, however small: each gets 24 pixels, the rest is shared by size
        const int spare = qMax( 0, width() - 24 * int( m_parts.size() ) );
        int x = 0;
        for ( const Part& p : m_parts )
        {
            const int w = 24 + int( spare * p.gib / total );
            painter.fillRect( x, 0, w - 2, 22, p.colour );
            x += w;
        }
        const int line = fontMetrics().height() + 6;
        int y = 30;
        for ( const Part& p : m_parts )
        {
            painter.fillRect( 0, y + 3, 12, 12, p.colour );
            painter.setPen( palette().color( QPalette::WindowText ) );
            painter.drawText( QRect( 20, y, width() - 20, line ), Qt::AlignLeft | Qt::AlignVCenter, p.text );
            y += line;
        }
    }

private:
    QList< Part > m_parts;
};
