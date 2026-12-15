// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QColor>
#include <QElapsedTimer>
#include <QStringList>
#include <QTimer>
#include <QVector>
#include <QWidget>

class QCheckBox;
class QLabel;
class QScrollArea;
class QProcess;

/** An optional add-on orbiting a Sun; ticked in the installer. */
struct Moon
{
    QString id, name, description;
    bool ticked = false;
};

/** An opt-in system setting offered when choosing a Sun. */
struct SunOption
{
    QString id, name, description;
    bool ticked = false;
};

struct Flavor
{
    QString id, name, tagline, description, note, logoPath;
    QStringList features;
    QVector< Moon > moons;
    QVector< SunOption > options;
    QStringList connectedTo;
    QColor color;
    QColor accent;  // optional second colour (invalid when the Sun has none)
    double x = 0.5, y = 0.5, magnitude = 0.6;
    bool available = false;
    bool released = false;
    bool networkRequired = false;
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
    int chosenIndex() const { return m_chosen; }
    /** Tick or untick a moon (index into the chosen Sun's moons). */
    void setMoonTicked( int moon, bool ticked );
    /** Ids of the ticked moons of the chosen Sun, in JSON order. */
    QStringList tickedMoons() const;
    QStringList tickedMoonNames() const;
    void setOptionTicked( int option, bool ticked );
    QStringList tickedOptions() const;
    QStringList tickedOptionNames() const;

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
    void checkNetworkAvailability();

    QVector< Flavor > m_flavors;
    struct Dust
    {
        double x, y, size, phase, speed;
    };
    QVector< Dust > m_dust;
    QTimer m_timer;
    QTimer m_networkTimer;
    QProcess* m_networkCheck = nullptr;
    bool m_networkReady = false;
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
    /** Ids of the ticked moons of the chosen Sun, in JSON order. */
    QStringList chosenMoons() const;
    QStringList chosenMoonNames() const;
    QStringList chosenOptions() const;
    QStringList chosenOptionNames() const;
    /** The text of the choice file: the sun id, and a second line with the moon ids when any is ticked. */
    QString choiceText() const;

private:
    void describe( int index );
    void buildMoonPanels();

    StarMap* m_map;
    QScrollArea* m_scroll;
    QLabel* m_moonsTitle;
    QWidget* m_moonsHost;
    QVector< QWidget* > m_panels;  // one per flavor; null for a Sun without moons
    QVector< QVector< QCheckBox* > > m_boxes;
    QVector< QVector< QCheckBox* > > m_optionBoxes;
    QLabel* m_name;
    QLabel* m_logo;
    QLabel* m_tagline;
    QLabel* m_description;
    QLabel* m_features;
    QLabel* m_state;
};
