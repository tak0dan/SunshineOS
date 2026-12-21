// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class AppsPage;

class PLUGINDLLEXPORT SunshineAppsViewStep : public Calamares::ViewStep {
  Q_OBJECT
public:
  explicit SunshineAppsViewStep(QObject *parent = nullptr);
  ~SunshineAppsViewStep() override;
  QString prettyName() const override;
  QString prettyStatus() const override;
  QWidget *widget() override;
  bool isNextEnabled() const override;
  bool isBackEnabled() const override;
  bool isAtBeginning() const override;
  bool isAtEnd() const override;
  void onActivate() override;
  void onLeave() override;
  Calamares::JobList jobs() const override;
  void setConfigurationMap(const QVariantMap &configurationMap) override;

private:
  AppsPage *m_page;
  QString m_choiceFile = QStringLiteral("/run/sunshine-flavor");
  QString m_appsFile = QStringLiteral("/usr/share/sunshine/apps.json");
  QString m_selectionFile = QStringLiteral("/run/sunshine-installer/apps.json");
  QString m_flavorsDir = QStringLiteral("/usr/share/sunshine/flavors");
  QString m_mode = QStringLiteral("apps");
  QString m_desktopPrimaryFile = QStringLiteral("/run/sunshine-installer/desktop-primary.json");
  QString m_desktopAdditionalFile = QStringLiteral("/run/sunshine-installer/desktop-additional.json");
};

CALAMARES_PLUGIN_FACTORY_DECLARATION(SunshineAppsViewStepFactory)
