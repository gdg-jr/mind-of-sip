#!/usr/bin/env bash
# One-time setup of SIP Calculator on a fresh Ubuntu 22.04/24.04 server.
# Run from the unzipped sip-standalone folder:   sudo bash deploy/setup.sh your-name.duckdns.org
set -euo pipefail
# The web address (e.g. sip-gdg.duckdns.org) is given on the command line.
DOMAIN="${1:-}"
[ -n "$DOMAIN" ] || { echo "Usage: sudo bash deploy/setup.sh your-domain-name"; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/sip-standalone

# Step 1: system packages and Caddy (the web server that gets the HTTPS certificate automatically).
echo "==> Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3-venv python3-pip rsync curl gpg debian-keyring debian-archive-keyring apt-transport-https
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y && apt-get install -y caddy
fi

# Step 2: a 1 GB swap file; a small server can run out of memory while installing packages without it.
echo "==> A little swap, so installs do not run out of memory on small servers"
if [ ! -f /swapfile ]; then
  fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# Step 3: create the unprivileged 'sip' user, copy the app to /opt/sip-standalone and install its Python packages in a private environment.
echo "==> App files"
id sip >/dev/null 2>&1 || useradd --system --home "$APP" --shell /usr/sbin/nologin sip
mkdir -p "$APP"
rsync -a --delete --exclude '.venv' --exclude '__pycache__' --exclude 'deploy' "$SRC"/ "$APP"/
python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install --quiet --upgrade pip
"$APP/.venv/bin/pip" install --quiet -r "$APP/requirements.txt"
chown -R sip:sip "$APP"
mkdir -p /var/lib/sip && chown sip:sip /var/lib/sip && chmod 700 /var/lib/sip   # where a password changed on the login page is kept

# Step 4: ask for the page password and store it, with a random cookie secret, in /etc/sip.env (readable by root only). Skipped if the file already exists.
echo "==> Password"
if [ ! -f /etc/sip.env ]; then
  while true; do
    read -r -s -p "Choose a password for the SIP page (12+ characters recommended): " PW; echo
    read -r -s -p "Type it again: " PW2; echo
    [ "$PW" = "$PW2" ] && [ -n "$PW" ] && break
    echo "They did not match (or were empty). Try again."
  done
  umask 077
  {
    echo "SIP_PASSWORD=$PW"
    echo "SIP_SECRET=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')"
    echo "SIP_COOKIE_SECURE=1"
    echo "SIP_CACHE_MINUTES=30"
  } > /etc/sip.env
else
  echo "(keeping the password already saved in /etc/sip.env)"
fi

# Step 5: register the app as a systemd service that starts at boot and restarts if it crashes. It listens on 127.0.0.1:8080, reachable from outside only through Caddy.
echo "==> Service"
cat > /etc/systemd/system/sip.service << UNIT
[Unit]
Description=SIP Calculator
After=network.target

[Service]
User=sip
WorkingDirectory=$APP
EnvironmentFile=/etc/sip.env
ExecStart=$APP/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8080 --proxy-headers --forwarded-allow-ips=127.0.0.1 --log-level warning
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now sip
systemctl restart sip

# Step 6: Caddy serves the domain over HTTPS and forwards to the app.
echo "==> Web address with HTTPS ($DOMAIN)"
cat > /etc/caddy/Caddyfile << CADDY
$DOMAIN {
    encode gzip
    request_body {
        max_size 10MB
    }
    reverse_proxy 127.0.0.1:8080
}
CADDY
systemctl restart caddy

sleep 2
echo
echo "Done. Open  https://$DOMAIN  (the first visit can take a minute while the certificate is issued)."
echo "Check the service:  systemctl status sip     Logs:  journalctl -u sip -n 50"
