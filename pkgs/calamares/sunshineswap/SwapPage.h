// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "DiskBar.h"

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
    explicit SwapPage( quint64 ramBytes, QWidget* parent = nullptr );

    static int wholeGiB( quint64 bytes );  // rounded up: the kernel reports a little less than the fitted RAM

    // what the system itself needs, and the sizes of the chosen root and EFI partitions (0: unknown, or no EFI)
    void setSpace( double requiredGiB, quint64 rootBytes, quint64 efiBytes = 0 );
    bool complete() const;
    QString mode() const;  // none | swap | hibernate
    int sizeGiB() const;   // 0 without disk swap
    QVariantMap value() const;
    QString summary() const;
    QWidget* createDiskPicture() const;  // for the Summary page: the bar of this page, null when the disk is unknown

signals:
    void completeChanged();

private:
    void update_();
    QString biosNote() const;
    QList< DiskBar::Part > diskParts() const;

    int m_ram;
    int m_target = 0;  // GiB of the chosen root partition, 0: unknown
    double m_efi = 0;  // GiB of the EFI partition, 0: none
    double m_required = 0;
    QRadioButton* m_none;
    QRadioButton* m_swap;
    QRadioButton* m_hibernate;
    QGroupBox* m_sizes;
    QRadioButton* m_same;
    QRadioButton* m_double;
    QLabel* m_note;
    QLabel* m_warning;
    QLabel* m_bios;
    DiskBar* m_bar;
};
