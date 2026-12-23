// Harness: the Apps page hides an app whose "needs" the installer cannot meet. Usage: apps_page_needs APPS_JSON FLAVORS_DIR CHOICE CAPS(comma list) PRIMARY_JSON ADDITIONAL_JSON
#include "AppsPage.h"
#include <QApplication>
#include <QCheckBox>
#include <QDir>
#include <QSet>
#include <QTextStream>
#include <cstdio>

int main(int argc, char **argv) {
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  if (argc < 7) return 2;
  QSet<QString> caps;
  for (const auto &c : QString(argv[4]).split(',', Qt::SkipEmptyParts)) caps.insert(c);
  AppsPage page;
  page.setCapabilities(caps);
  QString tmp = QDir::tempPath() + "/apps-page-needs.json";
  page.load(argv[3], argv[1], argv[2], tmp, "apps", argv[5], argv[6]);
  QTextStream out(stdout);
  for (auto *box : page.findChildren<QCheckBox *>()) out << box->property("appId").toString() << "\n";
  return 0;
}
