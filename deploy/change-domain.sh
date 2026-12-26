#!/usr/bin/env bash
# Move the site to a new web address, keeping the old one as a redirect:
#     sudo bash deploy/change-domain.sh new-domain.com [old-domain.duckdns.org] [--www]
# Normally the bare name (new-domain.com) serves the app and www. forwards to it. With --www (V75) it is the other way round:
# www.new-domain.com serves the app, and new-domain.com and the old address forward to it.
# Before running it: buy the domain and add an "A" record  (name: @ , and www if you want it)  pointing to this server's public IP.
# The script waits for that record to be visible, so Caddy can get the HTTPS certificate. If anything fails, the old Caddyfile is put back
# and the site keeps working at the old address.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
# V75: pick out the --www flag first, the remaining words are the new and (optional) old name
WWW=0; ARGS=()
for a in "$@"; do if [ "$a" = "--www" ]; then WWW=1; else ARGS+=("$a"); fi; done
NEW="${ARGS[0]:-}"; OLD="${ARGS[1]:-}"
[ -n "$NEW" ] || { echo "Usage: sudo bash deploy/change-domain.sh new-domain.com [old-domain]"; exit 1; }
# if the old address is not given, take it from the current Caddyfile (its first site line)
[ -n "$OLD" ] || OLD="$(grep -m1 -E '^[A-Za-z0-9.-]+ *\{' /etc/caddy/Caddyfile | sed 's/ *{.*//')"
[ "$OLD" != "$NEW" ] || OLD=""
# MAIN = the address that serves the app (what people see in the address bar); OTHER = the twin that just forwards to MAIN
if [ "$WWW" = 1 ]; then MAIN="www.$NEW"; OTHER="$NEW"; else MAIN="$NEW"; OTHER="www.$NEW"; fi

# Step 1: is the main name already pointing at this server? (Caddy cannot get a certificate otherwise, and the switch would break the site.)
MYIP="$(curl -s https://checkip.amazonaws.com | tr -d '[:space:]')"
echo "==> This server's public IP: $MYIP"
for i in $(seq 1 30); do
  SEEN="$(getent ahostsv4 "$MAIN" | awk '{print $1; exit}' || true)"
  [ "$SEEN" = "$MYIP" ] && break
  echo "   waiting for $MAIN to point here (it points to '${SEEN:-nothing yet}'), try $i of 30 ..."; sleep 10
done
[ "$SEEN" = "$MYIP" ] || { echo "$MAIN does not point to $MYIP yet. DNS can take a few minutes up to an hour. Nothing was changed; run this again later."; exit 1; }

# Step 2: new Caddyfile: MAIN serves the app; OTHER (www. or the bare name) forwards to it; the old address forwards to it too (same path).
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak
{
  echo "$MAIN {"; echo "    encode gzip"; echo "    request_body {"; echo "        max_size 10MB"; echo "    }"; echo "    reverse_proxy 127.0.0.1:8080"; echo "}"
  echo "$OTHER {"; echo "    redir https://$MAIN{uri} permanent"; echo "}"
  [ -z "$OLD" ] || { echo "$OLD {"; echo "    redir https://$MAIN{uri} permanent"; echo "}"; }
} > /etc/caddy/Caddyfile
# Both names need their own DNS record (@ and www); if it is missing Caddy simply cannot get a certificate for it and logs a message, the main address still works.
caddy validate --config /etc/caddy/Caddyfile >/dev/null || { cp /etc/caddy/Caddyfile.bak /etc/caddy/Caddyfile; echo "Caddyfile problem, old one restored."; exit 1; }
systemctl reload caddy || { cp /etc/caddy/Caddyfile.bak /etc/caddy/Caddyfile; systemctl reload caddy; echo "Reload failed, old Caddyfile restored."; exit 1; }
echo
echo "Done. Open  https://$MAIN  (the first visit can take a minute while the certificate is issued)."
[ -z "$OLD" ] || echo "https://$OLD now forwards there."
echo "Sign in again once. Your saved list (browser storage) belongs to the exact address, so upload your Excel list again on https://$MAIN."
echo "Check:  systemctl status caddy     Logs:  journalctl -u caddy -n 40"
