#!/usr/bin/env bash
# Install a newer version on the server. Run from the newly unzipped sip-standalone folder:
#   sudo bash deploy/update.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
SRC="$(cd "$(dirname "$0")/.." && pwd)"; APP=/opt/sip-standalone
# Copy the new files over the running copy (the Python environment is kept; the deploy folder itself is not needed there).
rsync -a --delete --exclude '.venv' --exclude '__pycache__' --exclude 'deploy' "$SRC"/ "$APP"/
# Install any new packages the new version needs.
"$APP/.venv/bin/pip" install --quiet -r "$APP/requirements.txt"
# The app runs as the unprivileged 'sip' user, so it must own its files.
chown -R sip:sip "$APP"
mkdir -p /var/lib/sip && chown sip:sip /var/lib/sip && chmod 700 /var/lib/sip   # where a password changed on the login page is kept
# Restart the service so the new code is used. Password and web address settings live in /etc/sip.env and are not touched.
systemctl restart sip
echo "Updated. Your password (including one changed on the login page) and web address were left as they were."
