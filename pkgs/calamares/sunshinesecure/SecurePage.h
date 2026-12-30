// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QString>
#include <QWidget>

class QLabel;
class QLineEdit;
class QRadioButton;

// "Protection": two equal choices. Basic = the stock Arch login hash (yescrypt), nothing else is touched. Peppered = the login hash also depends on a
// secret key; its recovery code is shown here and must be acknowledged (its last 4 characters typed back) before Next is possible.
// Nothing is mandatory and nothing is changed on the computer by this page: it only writes the code into a 0600 file in /run for the install job.
class SecurePage : public QWidget
{
    Q_OBJECT

public:
    explicit SecurePage( QWidget* parent = nullptr );

    void setDefaultPeppered( bool peppered );
    bool peppered() const;
    bool complete() const;
    // Writes the code (peppered and acknowledged) to `path` with mode 0600, or removes the file. False when it could not be written.
    bool save( const QString& path ) const;
    // Text in the language of the session from the sunshine-secure catalogue (uk, es, fr); the English text when there is none.
    static QString L( const QString& english );
    static QString parseCode( const QByteArray& generated );  // the code out of `sunshine-secure gen-code` output, empty when it is not one
    static bool acknowledged( const QString& code, const QString& typed );

signals:
    void completeChanged();

private:
    void choiceChanged();
    void generate();
    QRadioButton* m_basic;
    QRadioButton* m_pepper;
    QLabel* m_explain;
    QLabel* m_code;
    QLabel* m_ackText;
    QLineEdit* m_ack;
    QLabel* m_problem;
    QString m_generated;
};
