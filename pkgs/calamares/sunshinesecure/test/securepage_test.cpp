#include "SecurePage.h"
#include <QApplication>
#include <QFile>
#include <QRadioButton>
#include <QLineEdit>
#include <cstdio>
#include <sys/stat.h>
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %d: %s\n", __LINE__, #c); bad++; } } while (0)
int main(int argc, char** argv) {
    QApplication app(argc, argv); int bad = 0;
    SecurePage p;
    CHECK(!p.peppered()); CHECK(p.complete());                         // opens on basic: Next possible, nothing to save
    CHECK(SecurePage::parseCode("not a code\n").isEmpty());
    const QString code = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567ABCDEFGHIJKLMNOPQRSTUVWXYZ"; (void)code;
    QString good(58, 'A'); good = good.left(54) + "WXYZ";
    CHECK(SecurePage::parseCode((good + "\n").toLatin1()) == good);
    CHECK(SecurePage::parseCode(("1" + good.left(57)).toLatin1()).isEmpty());
    CHECK(SecurePage::acknowledged(good, " wxyz ")); CHECK(!SecurePage::acknowledged(good, "WXY")); CHECK(!SecurePage::acknowledged(good, "AAAA"));
    QString f = "/tmp/securepage-test-code"; QFile::remove(f);
    CHECK(p.save(f)); CHECK(!QFile::exists(f));                         // basic: no file
    p.findChild<QRadioButton*>("securePepper")->setChecked(true);       // gen-code is run: needs /usr/bin/sunshine-secure, absent here
    CHECK(p.peppered()); CHECK(!p.complete());                          // pepper without a code: Next stays disabled (fail closed)
    CHECK(p.save(f)); CHECK(!QFile::exists(f));
    p.findChild<QRadioButton*>("secureBasic")->setChecked(true); CHECK(p.complete());
    std::printf(bad ? "BAD\n" : "QT-OK\n"); return bad;
}
