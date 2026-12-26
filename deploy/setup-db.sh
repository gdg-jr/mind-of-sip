#!/usr/bin/env bash
# V76: install MySQL on this server (tuned for a small 1 GB machine), create the database and its user, and switch the app to accounts mode.
# Run from the unzipped sip-standalone folder, AFTER the normal update (sudo bash deploy/update.sh), which installs the new Python packages:
#     sudo bash deploy/setup-db.sh
# Safe to run again: an existing database, user and password are kept. To go back to the old shared-password mode, delete the SIP_ACCOUNTS line
# from /etc/sip.env and run: sudo systemctl restart sip     (nothing in the database is touched).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
SRC="$(cd "$(dirname "$0")" && pwd)"
[ -f /etc/sip.env ] || { echo "/etc/sip.env not found: run deploy/setup.sh first."; exit 1; }
[ -x /opt/sip-standalone/.venv/bin/python ] && /opt/sip-standalone/.venv/bin/python -c "import sqlalchemy, pymysql, jwt, cryptography" 2>/dev/null \
  || { echo "The new Python packages are missing. Run  sudo bash deploy/update.sh  first."; exit 1; }

# Step 1: MySQL itself (the Ubuntu package). Swap exists already (setup.sh made it), which covers the memory spike while installing.
echo "==> Installing MySQL (a few minutes)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y mysql-server

# Step 2: keep MySQL small. The defaults assume a big server and would eat most of a 1 GB machine. Each line says why.
echo "==> Tuning MySQL for a small server"
cat > /etc/mysql/mysql.conf.d/99-sip-lowmem.cnf << 'CNF'
[mysqld]
# Only this computer may connect (the app runs here). Nothing is reachable from the internet.
bind-address = 127.0.0.1
mysqlx = OFF
skip-name-resolve
# performance_schema alone uses 100+ MB; it is only for monitoring big servers.
performance_schema = OFF
# The cache for table data. The SIP lists are tiny, 64 MB is plenty.
innodb_buffer_pool_size = 64M
innodb_log_buffer_size = 8M
innodb_redo_log_capacity = 64M
# This app opens at most a handful of connections.
max_connections = 25
table_open_cache = 128
tmp_table_size = 16M
max_heap_table_size = 16M
key_buffer_size = 8M
# Store text in a way that handles every language.
character-set-server = utf8mb4
CNF
systemctl restart mysql
for i in $(seq 1 30); do mysqladmin ping --silent 2>/dev/null && break; sleep 2; done
mysqladmin ping --silent || { echo "MySQL did not start. Look at:  journalctl -u mysql -n 40"; exit 1; }

# Step 3: the database and a user that can only use it. The password is random and goes only into /etc/sip.env (readable by root only).
echo "==> Database and user"
# The user is created for BOTH host names: 'localhost' (connections through MySQL's local socket, e.g. the mysql command) and '127.0.0.1' (the app connects over the
# network address, and with skip-name-resolve MySQL does not treat 127.0.0.1 as 'localhost'). Running this script again repairs a missing one.
if grep -q '^SIP_DB_URL=' /etc/sip.env; then
  DBPW="$(grep -m1 '^SIP_DB_URL=' /etc/sip.env | sed 's#^SIP_DB_URL=[^:]*://sip:\(.*\)@127.0.0.1.*#\1#')"
  [[ "$DBPW" =~ ^[0-9a-f]+$ ]] || { echo "Could not read the database password from /etc/sip.env (SIP_DB_URL has an unexpected shape). Nothing changed."; exit 1; }
  NEWURL=0; echo "(keeping the database password already in /etc/sip.env)"
else
  DBPW="$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')"; NEWURL=1
fi
mysql << SQL
CREATE DATABASE IF NOT EXISTS sip CHARACTER SET utf8mb4;
CREATE USER IF NOT EXISTS 'sip'@'localhost' IDENTIFIED BY '$DBPW';
CREATE USER IF NOT EXISTS 'sip'@'127.0.0.1' IDENTIFIED BY '$DBPW';
ALTER USER 'sip'@'localhost' IDENTIFIED BY '$DBPW';
ALTER USER 'sip'@'127.0.0.1' IDENTIFIED BY '$DBPW';
GRANT ALL PRIVILEGES ON sip.* TO 'sip'@'localhost';
GRANT ALL PRIVILEGES ON sip.* TO 'sip'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
[ "$NEWURL" = 1 ] && echo "SIP_DB_URL=mysql+pymysql://sip:$DBPW@127.0.0.1/sip" >> /etc/sip.env
# The accounts settings: sign-up is open, at most 50 accounts. Change later with  deploy/user-admin.sh signup open|closed
grep -q '^SIP_SIGNUP=' /etc/sip.env || echo "SIP_SIGNUP=open" >> /etc/sip.env
grep -q '^SIP_MAX_USERS=' /etc/sip.env || echo "SIP_MAX_USERS=50" >> /etc/sip.env
grep -q '^SIP_ACCOUNTS=' /etc/sip.env || echo "SIP_ACCOUNTS=1" >> /etc/sip.env
chmod 600 /etc/sip.env

# Step 4: the app must start after MySQL.
mkdir -p /etc/systemd/system/sip.service.d
printf '[Unit]\nAfter=mysql.service\nWants=mysql.service\n' > /etc/systemd/system/sip.service.d/db.conf
systemctl daemon-reload

# Step 5: nightly backup (02:30 server time), kept 14 days in /var/backups/sip.
echo "==> Nightly backup"
install -m 755 "$SRC/backup-db.sh" /usr/local/bin/sip-backup
echo '30 2 * * * root /usr/local/bin/sip-backup >> /var/log/sip-backup.log 2>&1' > /etc/cron.d/sip-backup
chmod 644 /etc/cron.d/sip-backup
/usr/local/bin/sip-backup && echo "First backup written."

# Step 6: refuse huge uploads at the web server too (the app also checks). Skipped quietly if the Caddyfile already has it.
if ! grep -q request_body /etc/caddy/Caddyfile; then
  cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak
  sed -i 's/^\([[:space:]]*\)encode gzip/&\n\1request_body {\n\1    max_size 10MB\n\1}/' /etc/caddy/Caddyfile
  if caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 && systemctl reload caddy; then echo "Request size limit added to Caddy."
  else cp /etc/caddy/Caddyfile.bak /etc/caddy/Caddyfile; systemctl reload caddy || true; echo "(Could not add the size limit; the old Caddyfile was kept. The app still checks sizes itself.)"; fi
fi

echo "==> Restarting the app"
systemctl restart sip
sleep 3
systemctl is-active --quiet sip && echo "Done. Open the site: the sign-in page now asks for an email and password. Create your own account first." \
  || { echo "The app did not start. Look at:  journalctl -u sip -n 40"; exit 1; }
