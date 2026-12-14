#!/usr/bin/env bash
# Install a newer version on the server. Run from the newly unzipped sip-standalone folder:
#   sudo bash deploy/update.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
SRC="$(cd "$(dirname "$0")/.." && pwd)"; APP=/opt/sip-standalone
rsync -a --delete --exclude '.venv' --exclude '__pycache__' --exclude 'deploy' "$SRC"/ "$APP"/
"$APP/.venv/bin/pip" install --quiet -r "$APP/requirements.txt"
chown -R sip:sip "$APP"
mkdir -p /var/lib/sip && chown sip:sip /var/lib/sip && chmod 700 /var/lib/sip   # where a password changed on the login page is kept
systemctl restart sip
echo "Updated. Your password (including one changed on the login page) and web address were left as they were."
