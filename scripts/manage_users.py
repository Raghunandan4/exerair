"""Admin tool. Run from the repo root:
  PYTHONPATH=src python scripts/manage_users.py list
  PYTHONPATH=src python scripts/manage_users.py add-moderator --email x@y.test --name "Dr. X"
  PYTHONPATH=src python scripts/manage_users.py set-role --email x@y.test --role moderator
"""
import argparse
import getpass

from exerair.core.storage import db, db_path, init_db
from exerair.services.auth import ROLES, AuthError, create_user


def cmd_list(_):
    init_db()
    print("DB:", db_path())
    with db() as c:
        for r in c.execute("SELECT id, email, name, role, age_band FROM users ORDER BY id"):
            print(f"{r['id']:>3}  {r['role']:9}  {r['age_band']:6}  {r['email']}  ({r['name']})")


def cmd_add_moderator(a):
    pw = getpass.getpass("Password: ")
    if pw != getpass.getpass("Confirm: "):
        raise SystemExit("Passwords do not match.")
    try:
        create_user(a.email, a.name, pw, role="moderator", age_band="adult")
    except AuthError as ex:
        raise SystemExit(str(ex))
    print("Created moderator", a.email)


def cmd_set_role(a):
    init_db()
    with db() as c:
        n = c.execute(
            "UPDATE users SET role = ? WHERE email = ?", (a.role, a.email.strip().lower())
        ).rowcount
    print("Updated" if n else "No such user")


p = argparse.ArgumentParser()
sub = p.add_subparsers(dest="cmd", required=True)
sub.add_parser("list").set_defaults(fn=cmd_list)
m = sub.add_parser("add-moderator")
m.add_argument("--email", required=True)
m.add_argument("--name", required=True)
m.set_defaults(fn=cmd_add_moderator)
s = sub.add_parser("set-role")
s.add_argument("--email", required=True)
s.add_argument("--role", required=True, choices=ROLES)
s.set_defaults(fn=cmd_set_role)

args = p.parse_args()
args.fn(args)
