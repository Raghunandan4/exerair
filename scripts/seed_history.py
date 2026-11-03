"""DEV ONLY: fill accounts with simulated training history.
  PYTHONPATH=src python scripts/seed_history.py --all-patients
  PYTHONPATH=src python scripts/seed_history.py --email patient1@exerair.test --days 200
"""
import argparse

from exerair.core.storage import db, db_path, init_db
from exerair.services.history import seed_demo_history

p = argparse.ArgumentParser()
p.add_argument("--email")
p.add_argument("--all-patients", action="store_true")
p.add_argument("--days", type=int, default=400)
a = p.parse_args()
if not a.email and not a.all_patients:
    raise SystemExit("Give --email or --all-patients")

init_db()
print("DB:", db_path())
with db() as c:
    if a.all_patients:
        users = c.execute("SELECT id, email FROM users WHERE role = 'patient'").fetchall()
    else:
        users = c.execute("SELECT id, email FROM users WHERE email = ?", (a.email.strip().lower(),)).fetchall()
if not users:
    raise SystemExit("No matching users.")
for u in users:
    n = seed_demo_history(u["id"], a.days)
    print(f"seeded {n:5} sessions for {u['email']}")
