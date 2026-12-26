#!/usr/bin/env bash
# Nightly copy of the database (V76). setup-db.sh installs this as /usr/local/bin/sip-backup and schedules it with cron.
# Files: /var/backups/sip/sip-YYYYMMDD-HHMM.sql.gz, readable by root only; copies older than 14 days are deleted.
# Restore (this REPLACES everything in the database):
#     sudo systemctl stop sip
#     sudo mysql -e "DROP DATABASE sip; CREATE DATABASE sip CHARACTER SET utf8mb4;"
#     gunzip < /var/backups/sip/sip-YYYYMMDD-HHMM.sql.gz | sudo mysql sip
#     sudo systemctl start sip
# A backup on the same machine does not help if the machine is lost: copy one to your PC now and then. On the server first:
#     sudo cp /var/backups/sip/<file> ~ && sudo chown ubuntu ~/<file>
# then from PowerShell on your PC:
#     scp -i "C:\path\to\your-key.pem" ubuntu@<your server address>:~/<file> .
set -euo pipefail
umask 077
DIR=/var/backups/sip
mkdir -p "$DIR"; chmod 700 "$DIR"
OUT="$DIR/sip-$(date +%Y%m%d-%H%M).sql.gz"
# --single-transaction: a consistent copy without stopping the app. Runs as root, which MySQL lets in through its local socket without a password.
mysqldump --single-transaction --no-tablespaces sip | gzip > "$OUT.tmp"
mv "$OUT.tmp" "$OUT"
find "$DIR" -name 'sip-*.sql.gz' -mtime +14 -delete
echo "$(date -Is) backup written: $OUT ($(du -h "$OUT" | cut -f1))"
