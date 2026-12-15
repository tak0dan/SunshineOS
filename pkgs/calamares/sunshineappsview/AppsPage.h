// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <QHash>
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
            const QString &flavorsDir, const QString &selectionFile);
  bool valid() const;
  QString status() const;
  bool persist();
  QVariantList packageOperations() const;
signals:
  void validChanged();

private:
  void selectionChanged(const QString &appId, bool checked);
  void updateLocksAndStatus();
  QString platformForSun(const QString &sun) const;
  QStringList dependencies(const QString &appId) const;
  QJsonObject m_appsById;
  QHash<QString, QCheckBox *> m_checks;
  QSet<QString> m_selected;
  QString m_sun;
  QStringList m_moons;
  QString m_platform;
  QString m_selectionFile;
  QString m_error;
  bool m_loadOk = false;
  bool m_persistOk = false;
  QLabel *m_status = nullptr;
  QVBoxLayout *m_content = nullptr;
};
