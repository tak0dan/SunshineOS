// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QHash>
#include <QAbstractButton>
#include <QJsonObject>
#include <QSet>
#include <QStringList>
#include <QVariantList>
#include <QWidget>

class QCheckBox;
class QLabel;
class QVBoxLayout;

class AppsPage : public QWidget {
  Q_OBJECT
public:
  explicit AppsPage(QWidget *parent = nullptr);
  void load(const QString &choiceFile, const QString &appsFile,
            const QString &flavorsDir, const QString &selectionFile,
            const QString &mode = QStringLiteral("apps"),
            const QString &desktopPrimaryFile = {},
            const QString &desktopAdditionalFile = {});
  // What the installer has right now ("online", "cpu-v3"): an app whose "needs" list names anything else is not offered.
  void setCapabilities(const QSet<QString> &capabilities) { m_capabilities = capabilities; }
  bool valid() const;
  QString status() const;
  bool persist();
  bool writesPackageOperations() const { return m_mode == QStringLiteral("apps"); }
  QVariantList packageOperations() const;
signals:
  void validChanged();

private:
  void selectionChanged(const QString &appId, bool checked);
  void updateLocksAndStatus();
  QString platformForSun(const QString &sun) const;
  QStringList dependencies(const QString &appId) const;
  bool loadDesktopSelections(const QString &desktopPrimaryFile,
                             const QString &desktopAdditionalFile);
  QJsonObject m_appsById;
  QHash<QString, QAbstractButton *> m_checks;
  QSet<QString> m_selected;
  QSet<QString> m_capabilities;
  QString m_sun;
  QStringList m_moons;
  QString m_platform;
  QString m_selectionFile;
  QString m_mode = QStringLiteral("apps");
  QString m_desktopPrimaryFile;
  QString m_desktopAdditionalFile;
  QString m_primaryDesktop;
  QString m_error;
  bool m_loadOk = false;
  bool m_persistOk = false;
  QLabel *m_status = nullptr;
  QVBoxLayout *m_content = nullptr;
};
