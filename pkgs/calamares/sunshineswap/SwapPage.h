// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QString>
#include <QVariantMap>
#include <QWidget>

class QGroupBox;
class QLabel;
class QRadioButton;

// Disk swap: none, with or without hibernation; as large as the RAM (the default, without hibernation) or twice the RAM.
class SwapPage : public QWidget
{
    Q_OBJECT

public:
    explicit SwapPage( quint64 ramBytes, bool uefi = false, QWidget* parent = nullptr );

    static int wholeGiB( quint64 bytes );  // rounded up: the kernel reports a little less than the fitted RAM

    // what the system itself needs, and the size of the chosen root partition (0: unknown)
    void setSpace( double requiredGiB, quint64 rootBytes );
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
    bool m_uefi;
    int m_target = 0;  // GiB of the chosen root partition, 0: unknown
    double m_required = 0;
    QRadioButton* m_none;
    QRadioButton* m_swap;
    QRadioButton* m_hibernate;
    QGroupBox* m_sizes;
    QRadioButton* m_same;
    QRadioButton* m_double;
    QLabel* m_note;
    QLabel* m_warning;
};
