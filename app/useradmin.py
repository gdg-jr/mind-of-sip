"""Command-line account tools for the site owner (V76). Run through deploy/user-admin.sh on the server, which sets up the database address:
    python -m app.useradmin list                  every account: username, name, email, created, last sign-in, number of list lines
    python -m app.useradmin reset-password EMAIL  set a new password (read from the NEWPW environment variable, never from the command line)
    python -m app.useradmin delete EMAIL          delete an account and its saved list for good
There is no 'forgot password' email yet, so this is how a forgotten password is replaced.
"""
import os
import sys

from . import db
from .accounts import MAX_LEN, MIN_LEN, clean_email, hash_password


def main(argv):
    if not argv or argv[0] not in ("list", "reset-password", "delete"):
        print(__doc__); return 2
    db.init()
    cmd = argv[0]
    if cmd == "list":
        rows = db.all_users()
        print(f"{len(rows)} account(s)")
        for uid, email, created, last, n in rows:
            u = db.get_by_id(uid)
            name = ((u.first_name or "") + " " + (u.last_name or "")).strip() or "-"
            when = f"last sign-in {last:%Y-%m-%d %H:%M}" if last else "never signed in"
            print(f"  {uid:>3}  {(u.username or '-'):<14} {name:<22} {email:<36} created {created:%Y-%m-%d}  {when}  lines: {n}")
        return 0
    if len(argv) < 2:
        print("Please give the account's email address."); return 2
    u = db.get_by_email(clean_email(argv[1]))
    if not u:
        print("No account with that email."); return 1
    if cmd == "delete":
        db.delete_user(u.id); print("Deleted", u.email, "and its saved list."); return 0
    pw = os.environ.get("NEWPW", "")
    if not (MIN_LEN <= len(pw) <= MAX_LEN):
        print(f"The new password needs {MIN_LEN} to {MAX_LEN} characters."); return 1
    db.set_password(u.id, hash_password(pw))       # every browser signed in to this account is signed out
    print("Password changed for", u.email, "(all its browsers are signed out)."); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
