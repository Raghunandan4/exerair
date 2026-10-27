"""DEV ONLY: creates demo accounts. Never use these passwords in production."""
import os

from exerair.services.auth import AuthError, create_user

PASSWORD = os.getenv("EXERAIR_SEED_PASSWORD", "Demo#12345")

ACCOUNTS = [
    ("mod1@exerair.test", "Dr. Maya Chen", "moderator", "adult"),
    ("mod2@exerair.test", "Dr. Omar Hassan", "moderator", "adult"),
    ("patient1@exerair.test", "Alex Rivera", "patient", "adult"),
    ("patient2@exerair.test", "Sam Patel", "patient", "senior"),
]

for email, name, role, band in ACCOUNTS:
    try:
        create_user(email, name, PASSWORD, role=role, age_band=band)
        print(f"created  {role:9} {email}")
    except AuthError as ex:
        print(f"skipped  {email}: {ex}")
print(f"Password for all: {PASSWORD}")
