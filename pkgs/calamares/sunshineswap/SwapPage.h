// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QString>
#include <QVariantMap>
#include <QWidget>

class QGroupBox;
class QLabel;
class QRadioButton;
class QSpinBox;

// Disk swap: none, with or without hibernation; as large as the RAM, twice the RAM, or any whole number of GiB.
class SwapPage : public QWidget
{
    Q_OBJECT

public:
    SwapPage( quint64 ramBytes, quint64 largestDiskBytes, QWidget* parent = nullptr );

    static int wholeGiB( quint64 bytes );  // rounded up: the kernel reports a little less than the fitted RAM
    static quint64 largestDisk( const QString& sysBlock );

    void setRequiredGiB( double gib );  // what the system itself needs on the disk
    bool complete() const;
    QString mode() const;  // none | swap | hibernate
    int sizeGiB() const;   // 0 without disk swap
    QVariantMap value() const;
    QString summary() const;

signals:
    void completeChanged();

private:
    void update_();

    int m_ram;
    int m_disk;  // 0: unknown
    double m_required = 0;
    QRadioButton* m_none;
    QRadioButton* m_swap;
    QRadioButton* m_hibernate;
    QGroupBox* m_sizes;
    QRadioButton* m_same;
    QRadioButton* m_double;
    QRadioButton* m_custom;
    QSpinBox* m_spin;
    QLabel* m_note;
    QLabel* m_warning;
};
