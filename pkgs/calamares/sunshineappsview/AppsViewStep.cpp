// SPDX-License-Identifier: GPL-3.0-or-later
#include "AppsViewStep.h"

#include "AppsPage.h"
#include "GlobalStorage.h"
#include "JobQueue.h"
#include "utils/Logger.h"

#include <QFile>
#include <QProcess>

CALAMARES_PLUGIN_FACTORY_DEFINITION(SunshineAppsViewStepFactory,
                                    registerPlugin<SunshineAppsViewStep>();)

SunshineAppsViewStep::SunshineAppsViewStep(QObject *parent)
    : Calamares::ViewStep(parent), m_page(new AppsPage) {
  connect(m_page, &AppsPage::validChanged, this,
          [this] { emit nextStatusChanged(isNextEnabled()); });
}

SunshineAppsViewStep::~SunshineAppsViewStep() {
  if (m_page && m_page->parent() == nullptr)
    m_page->deleteLater();
}

QString SunshineAppsViewStep::prettyName() const {
  if (m_mode == QStringLiteral("primary")) return tr("Main desktop");
  if (m_mode == QStringLiteral("additional")) return tr("Additional desktops");
  return tr("Apps");
}
QString SunshineAppsViewStep::prettyStatus() const { return m_page->status(); }
QWidget *SunshineAppsViewStep::widget() { return m_page; }
bool SunshineAppsViewStep::isNextEnabled() const { return m_page->valid(); }
bool SunshineAppsViewStep::isBackEnabled() const { return true; }
bool SunshineAppsViewStep::isAtBeginning() const { return true; }
bool SunshineAppsViewStep::isAtEnd() const { return true; }
Calamares::JobList SunshineAppsViewStep::jobs() const { return {}; }

void SunshineAppsViewStep::onActivate() {
  QSet<QString> capabilities;
  // sunshinenetprobe may not have run yet: this is the network state the welcome page found
  if (Calamares::JobQueue::instance()->globalStorage()->value(QStringLiteral("hasInternet")).toBool())
    capabilities.insert(QStringLiteral("online"));
  QProcess cpu;
  cpu.start(QStringLiteral("/usr/local/bin/sunshine-repos"), {QStringLiteral("cpu-level")});
  if (cpu.waitForFinished(5000) && cpu.exitStatus() == QProcess::NormalExit && cpu.exitCode() == 0 &&
      !cpu.readAllStandardOutput().trimmed().isEmpty())
    capabilities.insert(QStringLiteral("cpu-v3"));
  m_page->setCapabilities(capabilities);
  m_page->load(m_choiceFile, m_appsFile, m_flavorsDir, m_selectionFile, m_mode,
               m_desktopPrimaryFile, m_desktopAdditionalFile);
  emit nextStatusChanged(isNextEnabled());
}

void SunshineAppsViewStep::onLeave() {
  if (!m_page->persist()) {
    QFile::remove(m_selectionFile);
    cWarning() << "sunshineappsview: could not persist app selection";
    return;
  }
  if (!m_page->writesPackageOperations())
    return;
  Calamares::JobQueue::instance()->globalStorage()->insert(
      QStringLiteral("packageOperations"), m_page->packageOperations());
}

void SunshineAppsViewStep::setConfigurationMap(const QVariantMap &map) {
  if (map.contains("choice"))
    m_choiceFile = map.value("choice").toString();
  if (map.contains("apps"))
    m_appsFile = map.value("apps").toString();
  if (map.contains("selection"))
    m_selectionFile = map.value("selection").toString();
  if (map.contains("flavors"))
    m_flavorsDir = map.value("flavors").toString();
  if (map.contains("mode"))
    m_mode = map.value("mode").toString();
  if (map.contains("desktop_primary"))
    m_desktopPrimaryFile = map.value("desktop_primary").toString();
  if (map.contains("desktop_additional"))
    m_desktopAdditionalFile = map.value("desktop_additional").toString();
}
