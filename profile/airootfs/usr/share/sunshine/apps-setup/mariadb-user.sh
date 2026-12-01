#!/usr/bin/env bash
# MariaDB for MySQL Workbench: initialise the data directory, start the server, create a database user named like the account, protected
# by the password chosen in the installer (or asked here, on the terminal). Only the password's hash is handled; it reaches MariaDB on
# standard input, never as a command line argument, and the stored copy is deleted once the account exists.
# args: id user home   (runs as root)      exit 75: waiting (installation still running, or nobody to ask for the password)
ID=$1; U=$2; H=$3
R=${SUNSHINE_APPS_ROOT:-}                                   # tests only
SECRET=$R/var/lib/sunshine/secrets/mariadb-user
[[ $U =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || { echo "mariadb: unusable user name"; exit 1; }
{ [ -d "$R/run/systemd/system" ] && ! systemd-detect-virt --quiet --chroot 2>/dev/null; } || { echo "mariadb: the system is not running yet: set up after the first start"; exit 75; }
[ -d "$R/var/lib/mysql/mysql" ] || mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql || exit 1
systemctl enable --now mariadb.service
up=0; for i in $(seq 1 20); do mariadb-admin ping >/dev/null 2>&1 && { up=1; break; }; sleep 1; done
[ $up = 1 ] || { echo "mariadb: the server did not start"; exit 1; }
if [ ! -f "$SECRET" ]; then
  python3 "$(dirname "$0")/db-secret.py" ask "$SECRET" || { echo "mariadb: waiting for the database password: run 'sudo sunshine-apps apply' in a terminal"; exit 75; }
fi
hash=$(head -n1 "$SECRET")
[[ $hash =~ ^\*[0-9A-F]{40}$ ]] || { echo "mariadb: the stored password data is damaged: removed, it is asked again"; rm -f "$SECRET"; exit 75; }
if ! out=$(printf "CREATE USER IF NOT EXISTS '%s'@'localhost' IDENTIFIED BY PASSWORD '%s';\nALTER USER '%s'@'localhost' IDENTIFIED BY PASSWORD '%s';\nGRANT ALL PRIVILEGES ON *.* TO '%s'@'localhost' WITH GRANT OPTION;\nFLUSH PRIVILEGES;\n" \
      "$U" "$hash" "$U" "$hash" "$U" | mariadb 2>&1); then
  sed -E 's/\*[0-9A-Fa-f]{6,}/<hidden>/g' <<<"$out"          # an SQL error can quote the statement
  exit 1
fi
rm -f "$SECRET"
