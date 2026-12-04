import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import ENV_FILE
from app.db.database import SessionLocal
from app.db.models import UserRow
from app.security import hash_password


DEMO_ACCOUNTS = (("demo-admin", "admin"), ("demo-viewer", "viewer"))
MIN_PASSWORD_LENGTH = 14


def seed_demo_users(session: Session, admin_password: str, viewer_password: str) -> tuple[int, int]:
    passwords = {"demo-admin": admin_password, "demo-viewer": viewer_password}
    if any(len(password) < MIN_PASSWORD_LENGTH for password in passwords.values()):
        raise ValueError(f"Demo passwords must be at least {MIN_PASSWORD_LENGTH} characters")
    if admin_password == viewer_password:
        raise ValueError("Demo admin and viewer passwords must be different")

    created = 0
    existing = 0
    for username, role in DEMO_ACCOUNTS:
        user = session.scalar(select(UserRow).where(UserRow.username == username))
        if user is not None:
            existing += 1
            continue
        session.add(
            UserRow(
                username=username,
                hashed_password=hash_password(passwords[username]),
                role=role,
                is_active=True,
            )
        )
        created += 1
    session.flush()
    return created, existing


def main() -> None:
    admin_password = os.getenv("DEMO_ADMIN_PASSWORD", "")
    viewer_password = os.getenv("DEMO_VIEWER_PASSWORD", "")
    if not admin_password or not viewer_password:
        raise SystemExit(
            f"Set DEMO_ADMIN_PASSWORD and DEMO_VIEWER_PASSWORD in the ignored {ENV_FILE.name} file first."
        )

    with SessionLocal() as session:
        created, existing = seed_demo_users(session, admin_password, viewer_password)
        session.commit()
        total = session.scalar(select(func.count(UserRow.id)).where(UserRow.is_active.is_(True))) or 0

    print(f"Created: {created}")
    print(f"Existing: {existing}")
    print(f"Active users: {total}")


if __name__ == "__main__":
    main()
