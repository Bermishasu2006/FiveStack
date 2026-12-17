"""Interactive, local-only provisioning for central administrator accounts."""

import getpass
import re
import sqlite3

from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.database import get_db


EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def create_central_admin(name, email, password):
    """Create an administrator outside public HTTP registration."""
    name = name.strip() if isinstance(name, str) else ""
    email = email.strip().lower() if isinstance(email, str) else ""
    if not name or len(name) > 120:
        raise ValueError("Name must contain 1 to 120 characters.")
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise ValueError("A valid email address is required.")
    if not isinstance(password, str) or len(password) < 12 or len(password) > 256:
        raise ValueError("Administrator password must contain 12 to 256 characters.")

    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash, role, department_id) "
            "VALUES (?, ?, ?, 'central_admin', NULL)",
            (name, email, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "UNIQUE constraint failed: users.email" in str(exc):
            raise ValueError("An account with this email already exists.") from None
        raise
    return cursor.lastrowid


def main():
    print("Create a CivicPulse AI central administrator")
    name = input("Name: ").strip()
    email = input("Email: ").strip()
    password = getpass.getpass("Password (minimum 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.")
        return 1

    try:
        app = create_app()
        with app.app_context():
            create_central_admin(name, email, password)
    except ValueError as exc:
        print(str(exc))
        return 1
    except RuntimeError:
        print("SECRET_KEY is not configured. Set it in backend/.env before provisioning.")
        return 1
    print("Central administrator account created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
