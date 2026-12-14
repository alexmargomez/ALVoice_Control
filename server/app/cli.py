import argparse
import getpass
import sys
from sqlalchemy import select
from app.database import SessionLocal, init_db
from app.models import User
from app.security.crypto import hash_password


def create_or_update_admin(username: str, password: str, reset_mfa: bool) -> None:
    if len(password) < 12:
        raise SystemExit("Error: Password must be at least 12 characters long.")
    init_db()
    with SessionLocal() as db:
        existing = db.execute(select(User).where(User.username == username).limit(1)).scalars().first()
        if existing:
            existing.password_hash = hash_password(password)
            existing.failed_attempts = 0
            existing.locked_until = None
            existing.is_active = True
            if reset_mfa:
                existing.mfa_enabled = False
                existing.totp_secret_encrypted = None
            db.commit()
            print(f"Administrator '{username}' updated successfully.")
            return

        user = User(username=username, password_hash=hash_password(password), mfa_enabled=False, is_active=True)
        db.add(user)
        db.commit()
        print(f"Administrator '{username}' created. MFA enrollment will be required on first login.")


def main() -> None:
    parser = argparse.ArgumentParser(description="ALVoice Control administrative CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_admin = sub.add_parser("create-admin", help="Create or update an administrator user")
    p_admin.add_argument("--username", required=True)
    p_admin.add_argument("--password", help="Administrator password (prompted interactively if omitted)")
    p_admin.add_argument("--reset-mfa", action="store_true", help="Reset MFA secret so user re-enrolls on next login")

    args = parser.parse_args()
    if args.command == "create-admin":
        pwd = args.password
        if not pwd:
            pwd = getpass.getpass("Password (min 12 chars): ")
            confirm = getpass.getpass("Confirm password: ")
            if pwd != confirm:
                print("Error: Passwords do not match.", file=sys.stderr)
                raise SystemExit(1)
        create_or_update_admin(args.username.strip(), pwd, args.reset_mfa)


if __name__ == "__main__":
    main()
