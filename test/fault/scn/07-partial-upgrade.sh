# Fault: partial upgrade: qa-lib is v2 while qa-app is still v1 (the repo has qa-app 2 which needs qa-lib>=2).
pacman -Sy --noconfirm --nodeps --nodeps qa-lib >/dev/null 2>&1; pacman -Dk > /tmp/dk.before 2>&1; res precondition_broken $([ -s /tmp/dk.before ] && echo PASS || echo FAIL) 'the injected partial upgrade is visible to pacman -Dk'
run sunshine-health --fix --yes --only partial-upgrade,pacman-deps
ok_if repaired "app and lib are on the same generation again" bash -c '[ "$(pkgver_of qa-app)" = "$(pkgver_of qa-lib)" ] && [ -n "$(pkgver_of qa-app)" ] && sunshine-health run pacman-deps >/dev/null 2>&1'
ok_if strategy "first rung: complete -Syu" a_strategy 'Syu|complete.*upgrade'
ok_if consistent "pacman -Dk is clean afterwards" bash -c 'pacman -Dk >/dev/null 2>&1'
ok_if journal "journaled" a_journal
