import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import UserRow
from app.security import verify_password
from scripts.seed_users import seed_demo_users


@pytest.fixture
def seed_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'seed-users.db'}")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    engine.dispose()


def test_user_seed_is_idempotent_and_preserves_existing(seed_session):
    seed_session.add(
        UserRow(
            username="learner-account",
            hashed_password="learner-hash-kept-as-is",
            role="viewer",
            is_active=True,
        )
    )
    seed_session.commit()

    assert seed_demo_users(seed_session, "Local-Admin-Password-12345", "Local-Viewer-Password-67890") == (2, 0)
    seed_session.commit()
    assert seed_demo_users(seed_session, "Different-Admin-Password-123", "Different-Viewer-Password-456") == (0, 2)
    seed_session.commit()

    users = {user.username: user for user in seed_session.scalars(select(UserRow)).all()}
    assert set(users) == {"learner-account", "demo-admin", "demo-viewer"}
    assert users["learner-account"].hashed_password == "learner-hash-kept-as-is"
    assert users["demo-admin"].role == "admin"
    assert users["demo-viewer"].role == "viewer"
    assert verify_password("Local-Admin-Password-12345", users["demo-admin"].hashed_password)
    assert "Local-Admin-Password-12345" not in users["demo-admin"].hashed_password


def test_user_seed_rejects_short_or_shared_passwords(seed_session):
    with pytest.raises(ValueError):
        seed_demo_users(seed_session, "short", "A-Different-Password-123")
    with pytest.raises(ValueError):
        seed_demo_users(seed_session, "Same-Local-Password-12345", "Same-Local-Password-12345")
