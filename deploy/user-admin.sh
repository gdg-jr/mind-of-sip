#!/usr/bin/env bash
# Manage accounts on the server (V76):
#     sudo bash deploy/user-admin.sh status                    sign-up open or closed, how many accounts
#     sudo bash deploy/user-admin.sh list                      all accounts (email, created, last sign-in, number of list lines)
#     sudo bash deploy/user-admin.sh reset-password EMAIL      set a new password for someone who forgot theirs (asks for it; it never appears on the command line)
#     sudo bash deploy/user-admin.sh delete EMAIL              delete an account and its list for good
#     sudo bash deploy/user-admin.sh signup open|closed        let anyone create accounts, or stop new accounts (existing ones keep working)
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please run with sudo."; exit 1; }
ENV=/etc/sip.env; APP=/opt/sip-standalone
CMD="${1:-}"
# Read single settings out of /etc/sip.env without running the file (the page password in it may contain characters the shell would misread).
getenv() { grep -m1 "^$1=" "$ENV" | cut -d= -f2- || true; }
run_py() {   # run the Python tool as the app's own user, with the database address
  cd "$APP"
  runuser -u sip -- env "SIP_DB_URL=$(getenv SIP_DB_URL)" "SIP_DATA_DIR=/var/lib/sip" ${NEWPW:+"NEWPW=$NEWPW"} "$APP/.venv/bin/python" -m app.useradmin "$@"
}
case "$CMD" in
  status) echo "Sign-up: $(getenv SIP_SIGNUP)   Accounts mode: $( [ "$(getenv SIP_ACCOUNTS)" = 1 ] && echo on || echo off )"; run_py list | sed -n 1p ;;
  list) run_py list ;;
  delete) [ -n "${2:-}" ] || { echo "Usage: ... delete EMAIL"; exit 1; }
          read -r -p "Delete $2 and their saved list for good? Type yes: " A; [ "$A" = yes ] || { echo "Cancelled."; exit 1; }
          run_py delete "$2" ;;
  reset-password) [ -n "${2:-}" ] || { echo "Usage: ... reset-password EMAIL"; exit 1; }
          read -r -s -p "New password for $2 (12+ characters): " P; echo; read -r -s -p "Again: " P2; echo
          [ "$P" = "$P2" ] || { echo "They did not match. Nothing changed."; exit 1; }
          NEWPW="$P" run_py reset-password "$2" ;;
  signup) case "${2:-}" in open|closed) ;; *) echo "Usage: ... signup open|closed"; exit 1;; esac
          if grep -q '^SIP_SIGNUP=' "$ENV"; then sed -i "s/^SIP_SIGNUP=.*/SIP_SIGNUP=$2/" "$ENV"; else echo "SIP_SIGNUP=$2" >> "$ENV"; fi
          systemctl restart sip; echo "Sign-up is now $2." ;;
  *) sed -n '2,8p' "$0" ;;
esac
