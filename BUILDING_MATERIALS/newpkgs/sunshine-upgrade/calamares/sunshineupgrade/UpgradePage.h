// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QJsonArray>
#include <QProcess>
#include <QWidget>
#include <memory>

class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPlainTextEdit;
class QPushButton;
class QRadioButton;
class QStackedWidget;
class QTemporaryFile;

class UpgradePage : public QWidget
{
    Q_OBJECT

public:
    explicit UpgradePage( QWidget* parent = nullptr );
    ~UpgradePage() override;

    void setEngine( const QString& path ) { m_engine = path; }
    void activate();
    bool freshInstallChosen() const;
    bool busyOrDone() const { return m_busy || m_done; }

signals:
    void navigationChanged();

private:
    void buildChoice();
    void detect();
    void loadPackages();
    void choiceChanged();
    void validate();
    void showStep( int step );
    void start();
    void finished( int code );
    QString device() const;

    QString m_engine = QStringLiteral( "/usr/bin/sunshine-upgrade" );
    QStackedWidget* m_stack;
    QStackedWidget* m_steps;
    QPushButton* m_previous;
    QPushButton* m_continue;
    bool m_listing = true;
    QRadioButton* m_fresh;
    QRadioButton* m_upgrade;
    QWidget* m_options;
    QComboBox* m_systems;
    QLabel* m_summary;
    QRadioButton* m_preserve;
    QRadioButton* m_merge;
    QLineEdit* m_user;
    QLineEdit* m_pass;
    QLineEdit* m_pass2;
    QLineEdit* m_filter;
    QListWidget* m_packages;
    QLabel* m_problem;
    QPushButton* m_start;
    QLabel* m_status;
    QPlainTextEdit* m_log;
    QPushButton* m_after;
    QProcess* m_run = nullptr;
    std::unique_ptr< QTemporaryFile > m_secret;
    std::unique_ptr< QTemporaryFile > m_plan;
    QJsonArray m_found;
    bool m_detected = false;
    bool m_busy = false;
    bool m_done = false;
};
