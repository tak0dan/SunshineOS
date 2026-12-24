// SPDX-License-Identifier: GPL-3.0-or-later
#include "AppsPage.h"

#include <QCheckBox>
#include <QButtonGroup>
#include <QDir>
#include <QFile>
#include <QFileDevice>
#include <QFileInfo>
#include <QGroupBox>
#include <QJsonArray>
#include <QJsonDocument>
#include <QLabel>
#include <QRegularExpression>
#include <QSaveFile>
#include <QRadioButton>
#include <QScrollArea>
#include <QSignalBlocker>
#include <QVBoxLayout>
#include <QLocale>
#include <QVariantList>
#include <QVariantMap>
#include <functional>
#include <unistd.h>

// Name and description in the installer language: app["i18n"][language] = {name, description}; a missing language or key keeps the English text.
static QJsonObject localized(QJsonObject app) {
  const QJsonObject mine = app.value("i18n").toObject().value(QLocale().name().left(2)).toObject();
  for (const char *key : {"name", "description"})
    if (!mine.value(key).toString().isEmpty())
      app.insert(key, mine.value(key));
  return app;
}

AppsPage::AppsPage(QWidget *parent) : QWidget(parent) {
  auto *layout = new QVBoxLayout(this);
  m_status = new QLabel(this);
  m_status->setWordWrap(true);
  layout->addWidget(m_status);
  auto *scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  auto *contents = new QWidget(scroll);
  m_content = new QVBoxLayout(contents);
  m_content->setAlignment(Qt::AlignTop);
  scroll->setWidget(contents);
  layout->addWidget(scroll, 1);
}

QString AppsPage::platformForSun(const QString &sun) const {
  if (sun == QStringLiteral("eirwen"))
    return QStringLiteral("nixos");
  if (sun == QStringLiteral("midra"))
    return QStringLiteral("gentoo");
  return QStringLiteral("arch");
}

void AppsPage::load(const QString &choiceFile, const QString &appsFile,
                    const QString &flavorsDir, const QString &selectionFile,
                    const QString &mode, const QString &desktopPrimaryFile,
                    const QString &desktopAdditionalFile) {
  m_error.clear();
  m_selected.clear();
  m_checks.clear();
  m_appsById = {};
  m_selectionFile = selectionFile;
  m_mode = mode;
  m_desktopPrimaryFile = desktopPrimaryFile;
  m_desktopAdditionalFile = desktopAdditionalFile;
  m_loadOk = false;
  m_persistOk = false;
  QFile::remove(m_selectionFile);
  while (auto *item = m_content->takeAt(0)) {
    delete item->widget();
    delete item;
  }
  QFile choice(choiceFile);
  if (!choice.open(QIODevice::ReadOnly)) {
    m_error = tr("The selected Sun is not available. Go back to the Starmap "
                 "and choose a Sun.");
    updateLocksAndStatus();
    return;
  }
  const auto lines =
      QString::fromUtf8(choice.readAll()).split(QLatin1Char('\n'));
  m_sun = lines.value(0).trimmed();
  m_moons = lines.value(1).split(QRegularExpression(QStringLiteral("[ ,\\t]+")),
                                 Qt::SkipEmptyParts);
  if (m_sun.isEmpty() || !QFileInfo::exists(flavorsDir + QLatin1Char('/') +
                                            m_sun + QStringLiteral(".json"))) {
    m_error = tr("The selected Sun configuration could not be read.");
    updateLocksAndStatus();
    return;
  }
  m_platform = platformForSun(m_sun);

  QFile data(appsFile);
  if (!data.open(QIODevice::ReadOnly)) {
    m_error = tr("The app catalogue is missing from this installer.");
    updateLocksAndStatus();
    return;
  }
  QJsonParseError parseError;
  const auto appRoot =
      QJsonDocument::fromJson(data.readAll(), &parseError).object();
  if (parseError.error != QJsonParseError::NoError ||
      !appRoot.value("apps").isArray()) {
    m_error = tr("The app catalogue is invalid.");
    updateLocksAndStatus();
    return;
  }
  for (const auto &value : appRoot.value("apps").toArray()) {
    const auto app = localized(value.toObject());
    const auto id = app.value("id").toString();
    if (id.isEmpty() || m_appsById.contains(id)) {
      m_error = tr("The app catalogue has duplicate or empty IDs.");
      updateLocksAndStatus();
      return;
    }
    m_appsById.insert(id, app);
  }

  QFile flavorFile(flavorsDir + QLatin1Char('/') + m_sun +
                   QStringLiteral(".json"));
  if (!flavorFile.open(QIODevice::ReadOnly)) {
    m_error = tr("The selected Sun configuration could not be opened.");
    updateLocksAndStatus();
    return;
  }
  const auto flavor =
      QJsonDocument::fromJson(flavorFile.readAll(), &parseError).object();
  if (parseError.error != QJsonParseError::NoError ||
      !flavor.value("available").toBool()) {
    m_error = tr("This Sun is not available in the current release.");
    updateLocksAndStatus();
    return;
  }
  m_loadOk = true;
  const auto moonObjects = flavor.value("moons").toArray();

  if (m_mode == QStringLiteral("primary") ||
      m_mode == QStringLiteral("additional")) {
    if (m_platform != QStringLiteral("arch")) {
      m_status->setText(tr("This Sun uses its native desktop configuration; "
                           "separate desktop bundles are not offered here."));
      m_persistOk = persist();
      emit validChanged();
      return;
    }
    const auto desktop = flavor.value("desktop_selection").toObject();
    const QString primaryId = desktop.value("primary").toString();
    QStringList defaults;
    if (m_mode == QStringLiteral("primary")) {
      defaults << desktop.value("primary").toString();
    } else {
      for (const auto &item : desktop.value("additional").toArray())
        defaults << item.toString();
    }
    for (const auto &moonId : m_moons) {
      bool foundMoon = false;
      for (const auto &item : moonObjects) {
        const auto moon = item.toObject();
        if (moon.value("id").toString() != moonId)
          continue;
        foundMoon = true;
        const auto selection = moon.value("desktop_selection").toObject();
        if (m_mode == QStringLiteral("additional"))
          for (const auto &extra : selection.value("additional").toArray())
            defaults << extra.toString();
      }
      if (!foundMoon) {
        m_error = tr("The Starmap selected a Moon that does not belong to this Sun.");
        updateLocksAndStatus();
        return;
      }
    }
    if (m_mode == QStringLiteral("primary") && defaults.size() != 1) {
      m_error = tr("This Sun needs exactly one preselected primary desktop.");
      updateLocksAndStatus();
      return;
    }
    QHash<QString, QJsonObject> desktopApps;
    for (const auto &value : appRoot.value("apps").toArray()) {
      const auto app = localized(value.toObject());
      if (app.value("group").toString() == QStringLiteral("Desktops") &&
          !app.value("packages").toObject().value(m_platform).toArray().isEmpty())
        desktopApps.insert(app.value("id").toString(), app);
    }
    for (const auto &id : defaults)
      if (!desktopApps.contains(id)) {
        m_error = tr("The Sun refers to an unknown desktop bundle: %1").arg(id);
        updateLocksAndStatus();
        return;
      }
    m_content->addWidget(new QLabel(
        m_mode == QStringLiteral("primary")
            ? tr("Choose one primary desktop. This is the default session after installation.")
            : tr("Optional desktop and window manager bundles start preselected for this Sun and its Moons. You can remove them here."),
        this));
    QButtonGroup *primaryGroup = nullptr;
    if (m_mode == QStringLiteral("primary")) {
      primaryGroup = new QButtonGroup(this);
      primaryGroup->setExclusive(true);
    }
    for (auto it = desktopApps.cbegin(); it != desktopApps.cend(); ++it) {
      const auto id = it.key();
      if (m_mode == QStringLiteral("additional") && id == primaryId)
        continue;
      const auto app = it.value();
      QAbstractButton *button = nullptr;
      if (m_mode == QStringLiteral("primary")) {
        auto *radio = new QRadioButton(app.value("name").toString(), this);
        primaryGroup->addButton(radio);
        button = radio;
      } else {
        button = new QCheckBox(app.value("name").toString(), this);
      }
      button->setToolTip(app.value("description").toString());
      button->setChecked(defaults.contains(id));
      m_checks.insert(id, button);
      m_content->addWidget(button);
      connect(button, &QAbstractButton::toggled, this,
              [this, id](bool checked) {
                if (checked)
                  m_selected.insert(id);
                else
                  m_selected.remove(id);
                updateLocksAndStatus();
                m_persistOk = persist();
                emit validChanged();
              });
    }
    m_selected = QSet<QString>(defaults.cbegin(), defaults.cend());
    updateLocksAndStatus();
    m_persistOk = persist();
    emit validChanged();
    return;
  }

  if (m_mode != QStringLiteral("apps")) {
    m_error = tr("Unknown installer selection mode: %1").arg(m_mode);
    updateLocksAndStatus();
    return;
  }

  QSet<QString> defaults;
  for (const auto &id : flavor.value("apps").toArray())
    defaults.insert(id.toString());
  for (const auto &moonId : m_moons) {
    bool found = false;
    for (const auto &value : moonObjects) {
      const auto moon = value.toObject();
      if (moon.value("id").toString() != moonId)
        continue;
      found = true;
      for (const auto &id : moon.value("apps").toArray())
        defaults.insert(id.toString());
    }
    if (!found) {
      m_error =
          tr("The Starmap selected a Moon that does not belong to this Sun.");
      updateLocksAndStatus();
      return;
    }
  }

  QHash<QString, QList<QJsonObject>> groups;
  for (const auto &id : defaults) {
    if (!m_appsById.contains(id)) {
      m_error = tr("The selected Sun refers to an unknown app: %1").arg(id);
      updateLocksAndStatus();
      return;
    }
  }
  for (const auto &id : defaults) {
    const auto app = m_appsById.value(id).toObject();
    const auto packageList =
        app.value("packages").toObject().value(m_platform).toArray();
    if (packageList.isEmpty()) {
      m_error =
          tr("The selected Sun includes an app that is unsupported on %1: %2")
              .arg(m_platform, app.value("name").toString());
      updateLocksAndStatus();
      return;
    }
    m_selected.insert(id);
  }
  // Arch-based Suns retain the established catalogue defaults as well as
  // their Sun/Moon bundles. Eirwen uses its own explicit Nix app defaults.
  if (m_platform == QStringLiteral("arch")) {
    for (const auto &value : appRoot.value("apps").toArray()) {
      const auto app = value.toObject();
      if (app.value("selected").toBool() && !app.value("packages")
                                                 .toObject()
                                                 .value(m_platform)
                                                 .toArray()
                                                 .isEmpty())
        m_selected.insert(app.value("id").toString());
    }
  }
  if (!loadDesktopSelections(desktopPrimaryFile, desktopAdditionalFile)) {
    updateLocksAndStatus();
    return;
  }
  QSet<QString> visiting, visited;
  std::function<bool(const QString &)> addDependencies =
      [&](const QString &id) {
        if (visiting.contains(id)) {
          m_error = tr("The app catalogue contains a dependency cycle at %1.")
                        .arg(id);
          return false;
        }
        if (visited.contains(id))
          return true;
        visiting.insert(id);
        for (const auto &dep : dependencies(id)) {
          if (!m_appsById.contains(dep) || m_appsById.value(dep)
                                               .toObject()
                                               .value("packages")
                                               .toObject()
                                               .value(m_platform)
                                               .toArray()
                                               .isEmpty()) {
            m_error = tr("A selected app requires a missing or incompatible "
                         "dependency: %1")
                          .arg(dep);
            return false;
          }
          m_selected.insert(dep);
          if (!addDependencies(dep))
            return false;
        }
        visiting.remove(id);
        visited.insert(id);
        return true;
      };
  const auto initialSelection = m_selected.values();
  for (const auto &id : initialSelection)
    if (!addDependencies(id)) {
      updateLocksAndStatus();
      return;
    }

  for (const auto &value : appRoot.value("apps").toArray()) {
    const auto app = value.toObject();
    const auto id = app.value("id").toString();
    const auto packageList =
        app.value("packages").toObject().value(m_platform).toArray();
    if (packageList.isEmpty() ||
        app.value("group").toString() == QStringLiteral("Desktops"))
      continue;
    if (m_platform == QStringLiteral("gentoo"))
      continue;
    bool offered = true;
    for (const auto &need : app.value("needs").toArray())
      offered = offered && m_capabilities.contains(need.toString());
    if (!offered)
      continue;
    groups[app.value("group").toString()].append(app);
  }
  QStringList groupNames = groups.keys();
  groupNames.sort();
  for (const auto &groupName : groupNames) {
    auto *box = new QGroupBox(groupName, this);
    auto *vbox = new QVBoxLayout(box);
    for (const auto &app : groups.value(groupName)) {
      const auto id = app.value("id").toString();
      auto *check = new QCheckBox(app.value("name").toString(), box);
      check->setToolTip(app.value("description").toString());
      check->setChecked(m_selected.contains(id));
      check->setProperty("appId", id);
      m_checks.insert(id, check);
      vbox->addWidget(check);
      connect(check, &QCheckBox::toggled, this,
              [this, id](bool checked) { selectionChanged(id, checked); });
    }
    m_content->addWidget(box);
  }
  if (m_platform == QStringLiteral("gentoo")) {
    // Midra (beta) installs Gentoo with the Plasma desktop; extra apps are
    // added after the first boot with pacman -S (sunshine-portage).
    m_error = tr("Midra (beta) installs the Plasma desktop only. Add more "
                 "apps after the first boot with: pacman -S <name>");
    m_selected.clear();
    for (auto *check : m_checks) {
      check->setChecked(false);
      check->setEnabled(false);
    }
  }
  updateLocksAndStatus();
  m_persistOk = persist();
}

QStringList AppsPage::dependencies(const QString &appId) const {
  QStringList result;
  for (const auto &value :
       m_appsById.value(appId).toObject().value("depends_on").toArray())
    result.append(value.toString());
  return result;
}

bool AppsPage::loadDesktopSelections(const QString &desktopPrimaryFile,
                                     const QString &desktopAdditionalFile) {
  if (m_platform != QStringLiteral("arch"))
    return true;
  const auto read = [this](const QString &path, const QString &expectedMode,
                           int minCount, int maxCount) -> QStringList {
    QFile file(path);
    if (path.isEmpty() || !file.open(QIODevice::ReadOnly)) {
      m_error = tr("Desktop selection data is missing. Return to the desktop selection pages.");
      return {};
    }
    QJsonParseError error;
    const auto root = QJsonDocument::fromJson(file.readAll(), &error).object();
    if (error.error != QJsonParseError::NoError ||
        root.value("sun").toString() != m_sun ||
        root.value("mode").toString() != expectedMode ||
        !root.value("moons").isArray() || !root.value("selected").isArray()) {
      m_error = tr("Desktop selection data does not match the selected Sun and Moons.");
      return {};
    }
    QStringList moons;
    for (const auto &moon : root.value("moons").toArray()) {
      if (!moon.isString()) {
        m_error = tr("Desktop selection data has an invalid Moon list.");
        return {};
      }
      moons << moon.toString();
    }
    QStringList selectedMoons = m_moons;
    moons.removeDuplicates();
    selectedMoons.removeDuplicates();
    moons.sort();
    selectedMoons.sort();
    if (moons != selectedMoons) {
      m_error = tr("Desktop selection data refers to a different Moon set.");
      return {};
    }
    QStringList ids;
    for (const auto &id : root.value("selected").toArray()) {
      if (!id.isString() || ids.contains(id.toString())) {
        m_error = tr("Desktop selection data has invalid or duplicate bundle IDs.");
        return {};
      }
      ids << id.toString();
    }
    if (ids.size() < minCount || ids.size() > maxCount) {
      m_error = tr("The primary desktop selection must contain exactly one bundle.");
      return {};
    }
    return ids;
  };

  const QStringList primary = read(desktopPrimaryFile, QStringLiteral("primary"), 1, 1);
  if (!m_error.isEmpty())
    return false;
  const QStringList additional = read(desktopAdditionalFile, QStringLiteral("additional"), 0, 100);
  if (!m_error.isEmpty())
    return false;
  for (const auto &id : primary + additional) {
    if (!m_appsById.contains(id) ||
        m_appsById.value(id).toObject().value("group").toString() != QStringLiteral("Desktops") ||
        m_appsById.value(id).toObject().value("packages").toObject().value(m_platform).toArray().isEmpty()) {
      m_error = tr("The desktop selection contains an unknown or incompatible bundle: %1").arg(id);
      return false;
    }
    m_selected.insert(id);
  }
  if (QSet<QString>(primary.cbegin(), primary.cend()).intersects(
          QSet<QString>(additional.cbegin(), additional.cend()))) {
    m_error = tr("The primary desktop cannot also be selected as an additional bundle.");
    return false;
  }
  m_primaryDesktop = primary.first();
  return true;
}

void AppsPage::selectionChanged(const QString &appId, bool checked) {
  if (checked) {
    QSet<QString> visiting;
    std::function<bool(const QString &)> add = [&](const QString &id) {
      if (visiting.contains(id) || !m_appsById.contains(id))
        return false;
      if (m_selected.contains(id))
        return true;
      visiting.insert(id);
      for (const auto &dep : dependencies(id))
        if (!add(dep))
          return false;
      visiting.remove(id);
      m_selected.insert(id);
      if (auto *box = m_checks.value(id)) {
        QSignalBlocker blocker(box);
        box->setChecked(true);
      }
      return true;
    };
    if (!add(appId)) {
      m_error = tr("An app dependency is missing, incompatible, or cyclic.");
    } else
      m_error.clear();
  } else {
    bool needed = false;
    for (const auto &other : m_selected)
      if (other != appId && dependencies(other).contains(appId))
        needed = true;
    if (needed) {
      if (auto *box = m_checks.value(appId)) {
        QSignalBlocker blocker(box);
        box->setChecked(true);
      }
      m_error = tr("This app is required by another selected app. Deselect the "
                   "dependent app first.");
    } else {
      m_selected.remove(appId);
      m_error.clear();
    }
  }
  updateLocksAndStatus();
  m_persistOk = persist();
  emit validChanged();
}

void AppsPage::updateLocksAndStatus() {
  if (m_error.isEmpty())
    m_status->setText(
        tr("Apps from the selected Sun and Moons start selected. You can "
           "change any app unless another selected app depends on it."));
  else
    m_status->setText(m_error);
  for (auto it = m_checks.begin(); it != m_checks.end(); ++it) {
    const auto id = it.key();
    const auto description =
        m_appsById.value(id).toObject().value("description").toString();
    bool required = false;
    for (const auto &selected : m_selected)
      if (selected != id && dependencies(selected).contains(id))
        required = true;
    it.value()->setEnabled(m_platform != QStringLiteral("gentoo") && !required);
    it.value()->setToolTip(
        required ? description + tr("\nRequired by a selected app; deselect "
                                    "the dependent app first.")
                 : description);
  }
}

bool AppsPage::valid() const {
  if (!m_loadOk || !m_persistOk)
    return false;
  if (m_platform == QStringLiteral("gentoo"))
    return m_selected.isEmpty();
  if ((m_mode == QStringLiteral("primary") || m_mode == QStringLiteral("additional")) &&
      m_platform != QStringLiteral("arch"))
    return true;
  if (m_mode == QStringLiteral("primary"))
    return m_error.isEmpty() && m_selected.size() == 1;
  return m_error.isEmpty();
}

QString AppsPage::status() const {
  if (m_error.isEmpty() && m_platform == QStringLiteral("nixos"))
    return tr(
        "Nixpkgs apps will be declared in Eirwen's plain configuration.nix; "
        "this uses no flakes.");
  return m_error.isEmpty()
             ? tr("%1 optional apps selected").arg(m_selected.size())
             : m_error;
}

QVariantList AppsPage::packageOperations() const {
  QVariantList result;
  if (m_platform != QStringLiteral("arch"))
    return result;
  QStringList ids = m_selected.values();
  ids.sort();
  for (const auto &id : ids) {
    QStringList packages;
    for (const auto &value : m_appsById.value(id)
                                 .toObject()
                                 .value("packages")
                                 .toObject()
                                 .value(m_platform)
                                 .toArray())
      packages.append(value.toString());
    if (!packages.isEmpty())
      result.append(QVariantMap{{QStringLiteral("try_install"), packages}});
  }
  return result;
}

bool AppsPage::persist() {
  if (!m_loadOk ||
      (m_platform == QStringLiteral("gentoo") && !m_selected.isEmpty()))
    return false;
  if (geteuid() != 0)
    return false;
  const auto directory = QFileInfo(m_selectionFile).absolutePath();
  if (!QDir().mkpath(directory))
    return false;
  QFile::setPermissions(directory, QFileDevice::ReadOwner |
                                       QFileDevice::WriteOwner |
                                       QFileDevice::ExeOwner);
  QStringList ids = m_selected.values();
  ids.sort();
  QJsonArray selected;
  for (const auto &id : ids)
    selected.append(id);
  if (m_mode == QStringLiteral("primary") ||
      m_mode == QStringLiteral("additional")) {
    QJsonArray selected;
    QStringList ids = m_selected.values();
    ids.sort();
    for (const auto &id : ids)
      selected.append(id);
    QJsonArray moons;
    for (const auto &moon : m_moons)
      moons.append(moon);
    const auto json = QJsonDocument(QJsonObject{
        {"sun", m_sun}, {"mode", m_mode}, {"moons", moons}, {"selected", selected}})
                         .toJson(QJsonDocument::Indented);
    QSaveFile file(m_selectionFile);
    if (!file.open(QIODevice::WriteOnly))
      return false;
    if (file.write(json) != json.size() || !file.commit())
      return false;
    QFile::setPermissions(m_selectionFile, QFileDevice::ReadOwner | QFileDevice::WriteOwner);
    return true;
  }
  QSaveFile file(m_selectionFile);
  if (!file.open(QIODevice::WriteOnly))
    return false;
  QStringList packages;
  for (const auto &id : ids) {
    for (const auto &value : m_appsById.value(id)
                                 .toObject()
                                 .value("packages")
                                 .toObject()
                                 .value(m_platform)
                                 .toArray()) {
      const auto package = value.toString();
      if (!packages.contains(package))
        packages.append(package);
    }
  }
  packages.sort();
  QJsonArray packageArray;
  for (const auto &package : packages)
    packageArray.append(package);
  QJsonArray moons;
  for (const auto &id : m_moons)
    moons.append(id);
  const auto json = QJsonDocument(QJsonObject{{"sun", m_sun},
                                              {"platform", m_platform},
                                              {"primary_desktop", m_primaryDesktop},
                                              {"moons", moons},
                                              {"selected", selected},
                                              {"packages", packageArray}})
                        .toJson(QJsonDocument::Indented);
  if (file.write(json) != json.size())
    return false;
  if (!file.setPermissions(QFileDevice::ReadOwner | QFileDevice::WriteOwner))
    return false;
  if (!file.commit())
    return false;
  return QFile::setPermissions(m_selectionFile, QFileDevice::ReadOwner |
                                                    QFileDevice::WriteOwner);
}
