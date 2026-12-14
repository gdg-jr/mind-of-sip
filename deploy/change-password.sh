#!/usr/bin/env bash
# Set a new password from the server (also the way back in if you forget it):  sudo bash deploy/change-password.sh
# The login page also has a 'Change password' link, but that needs the current password.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
read -r -s -p "New password: " PW; echo
[ -n "$PW" ] || { echo "Empty password, nothing changed."; exit 1; }
rm -f /var/lib/sip/password.json     # a password changed on the login page would otherwise still win
sed -i '/^SIP_PASSWORD=/d' /etc/sip.env
echo "SIP_PASSWORD=$PW" >> /etc/sip.env
sed -i '/^SIP_SECRET=/d' /etc/sip.env
echo "SIP_SECRET=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')" >> /etc/sip.env   # signs everyone out
systemctl restart sip
echo "Password changed; everyone has to sign in again."
