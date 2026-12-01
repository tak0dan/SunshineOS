// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QString>
#include <QVariant>
#include <QWidget>

class QLabel;
class QLineEdit;

// Asks for the database account's password, only when a database app was ticked. Nothing here logs, and the password never
// leaves this widget: save() writes its mysql_native_password hash to a file only root can read.
class DbPassPage : public QWidget
{
    Q_OBJECT

public:
    explicit DbPassPage( QWidget* parent = nullptr );

    static bool needsPassword( const QVariant& packageOperations );
    static QByteArray nativeHash( const QString& password );

    void setNeeded( bool needed );
    bool needed() const { return m_needed; }
    bool complete() const;
    // Writes (needed and complete) or removes the file. False when it should have been written and could not be.
    bool save( const QString& path ) const;

signals:
    void completeChanged();

private:
    void validate();

    bool m_needed = false;
    QLabel* m_text;
    QWidget* m_form;
    QLineEdit* m_first;
    QLineEdit* m_second;
    QLabel* m_problem;
};
