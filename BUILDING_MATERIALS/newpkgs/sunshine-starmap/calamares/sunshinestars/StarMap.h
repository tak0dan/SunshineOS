// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QColor>
#include <QElapsedTimer>
#include <QStringList>
#include <QTimer>
#include <QVector>
#include <QWidget>

class QLabel;

struct Flavor
{
    QString id, name, tagline, description, note;
    QStringList features;
    QColor color;
    double x = 0.5, y = 0.5, magnitude = 0.6;
    bool available = false;
    int order = 99;
    double glow = 0.0;   // 0: a distant star, 1: your Sun (animated between the two)
    double hover = 0.0;
};

/** The sky: click a star to make it your Sun. */
class StarMap : public QWidget
{
    Q_OBJECT

public:
    explicit StarMap( QWidget* parent = nullptr );
    void setFlavors( const QVector< Flavor >& flavors );
    const Flavor* chosen() const;

signals:
    void chosenChanged();
    void looking( int index );

protected:
    void paintEvent( QPaintEvent* ) override;
    void mouseMoveEvent( QMouseEvent* ) override;
    void mousePressEvent( QMouseEvent* ) override;
    void leaveEvent( QEvent* ) override;
    void keyPressEvent( QKeyEvent* ) override;
    void showEvent( QShowEvent* ) override;
    void hideEvent( QHideEvent* ) override;

public:
    QPointF position( int index ) const;
    const QVector< Flavor >& flavors() const { return m_flavors; }

private:
    void choose( int index );
    int starAt( const QPointF& point ) const;
    void tick();

    QVector< Flavor > m_flavors;
    struct Dust
    {
        double x, y, size, phase, speed;
    };
    QVector< Dust > m_dust;
    QTimer m_timer;
    QElapsedTimer m_clock;
    int m_chosen = -1;
    int m_hovered = -1;
};

/** The sky and, beside it, what the star under the pointer (or your Sun) brings. */
class StarMapPage : public QWidget
{
    Q_OBJECT

public:
    explicit StarMapPage( QWidget* parent = nullptr );
    void load( const QString& folder );
    QString chosen() const;
    QString chosenName() const;

private:
    void describe( int index );

    StarMap* m_map;
    QLabel* m_name;
    QLabel* m_tagline;
    QLabel* m_description;
    QLabel* m_features;
    QLabel* m_state;
};
