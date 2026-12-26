#!/usr/bin/env bash
# Move the site to a new web address, keeping the old one as a redirect:
#     sudo bash deploy/change-domain.sh new-domain.com [old-domain.duckdns.org]
# Before running it: buy the domain and add an "A" record  (name: @ , and www if you want it)  pointing to this server's public IP.
# The script waits for that record to be visible, so Caddy can get the HTTPS certificate. If anything fails, the old Caddyfile is put back
# and the site keeps working at the old address.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
NEW="${1:-}"; OLD="${2:-}"
[ -n "$NEW" ] || { echo "Usage: sudo bash deploy/change-domain.sh new-domain.com [old-domain]"; exit 1; }
# if the old address is not given, take it from the current Caddyfile (its first site line)
[ -n "$OLD" ] || OLD="$(grep -m1 -E '^[A-Za-z0-9.-]+ *\{' /etc/caddy/Caddyfile | sed 's/ *{.*//')"
[ "$OLD" != "$NEW" ] || OLD=""

# Step 1: is the new name already pointing at this server? (Caddy cannot get a certificate otherwise, and the switch would break the site.)
MYIP="$(curl -s https://checkip.amazonaws.com | tr -d '[:space:]')"
echo "==> This server's public IP: $MYIP"
for i in $(seq 1 30); do
  SEEN="$(getent ahostsv4 "$NEW" | awk '{print $1; exit}' || true)"
  [ "$SEEN" = "$MYIP" ] && break
  echo "   waiting for $NEW to point here (it points to '${SEEN:-nothing yet}'), try $i of 30 ..."; sleep 10
done
[ "$SEEN" = "$MYIP" ] || { echo "$NEW does not point to $MYIP yet. DNS can take a few minutes up to an hour. Nothing was changed; run this again later."; exit 1; }

# Step 2: new Caddyfile: the new address serves the app; "www." forwards to it; the old address forwards to the new one (same path).
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak
{
  echo "$NEW {"; echo "    encode gzip"; echo "    reverse_proxy 127.0.0.1:8080"; echo "}"
  echo "www.$NEW {"; echo "    redir https://$NEW{uri} permanent"; echo "}"
  [ -z "$OLD" ] || { echo "$OLD {"; echo "    redir https://$NEW{uri} permanent"; echo "}"; }
} > /etc/caddy/Caddyfile
# www. needs its own DNS record; if it is missing Caddy simply cannot get a certificate for it and logs a message, the main address still works.
caddy validate --config /etc/caddy/Caddyfile >/dev/null || { cp /etc/caddy/Caddyfile.bak /etc/caddy/Caddyfile; echo "Caddyfile problem, old one restored."; exit 1; }
systemctl reload caddy || { cp /etc/caddy/Caddyfile.bak /etc/caddy/Caddyfile; systemctl reload caddy; echo "Reload failed, old Caddyfile restored."; exit 1; }
echo
echo "Done. Open  https://$NEW  (the first visit can take a minute while the certificate is issued)."
[ -z "$OLD" ] || echo "https://$OLD now forwards there. Everyone signs in again once, because the login is tied to the web address."
echo "Check:  systemctl status caddy     Logs:  journalctl -u caddy -n 40"
