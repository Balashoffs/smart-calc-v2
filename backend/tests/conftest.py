import os

# Must be set before any app imports to satisfy the jwt_secret validator in config.py
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
import bcrypt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base, get_db
from app import models

TEST_DB = "sqlite:///:memory:"
engine = create_engine(
    TEST_DB,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine)


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db):
    user = models.User(
        email="test@test.com",
        hashed_password=hash_password("password"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def auth_headers(client, test_user):
    resp = client.post(
        "/api/auth/login",
        json={"email": "test@test.com", "password": "password"},
    )
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_session_with_row(db, user_id: int):
    """Create a SpecSession + one SpecRow, return (session_id, row_id)."""
    session = models.SpecSession(
        user_id=user_id,
        filename="test.xlsx",
        file_path="/tmp/test.xlsx",
        status=models.SessionStatus.stage3,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    row = models.SpecRow(
        session_id=session.id,
        pos=1,
        name="Original Name",
        unit="шт.",
        qty=10,
        section="equipment",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return session.id, row.id


def _create_session_with_rows(db, user_id: int, count: int):
    """Create a SpecSession + N SpecRows, return (session_id, [row_ids])."""
    session = models.SpecSession(
        user_id=user_id,
        filename="test.xlsx",
        file_path="/tmp/test.xlsx",
        status=models.SessionStatus.stage3,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    row_ids = []
    for i in range(1, count + 1):
        row = models.SpecRow(
            session_id=session.id,
            pos=i,
            name=f"Row {i}",
            unit="шт.",
            qty=i,
            section="equipment",
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        row_ids.append(row.id)
    return session.id, row_ids


def _create_session_at_stage3(db, user_id: int):
    """Create a SpecSession at stage3 status, return session_id."""
    session = models.SpecSession(
        user_id=user_id,
        filename="test.xlsx",
        file_path="/tmp/test.xlsx",
        status=models.SessionStatus.stage3,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session.id


def _create_session_with_clean_md(db, user_id: int):
    """Create a SpecSession with clean MD content, return session_id."""
    session = models.SpecSession(
        user_id=user_id,
        filename="test.xlsx",
        file_path="/tmp/test.xlsx",
        status=models.SessionStatus.stage2,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    clean = models.SpecMdClean(session_id=session.id, content="## Test\n| col |\n| --- |\n| val |")
    db.add(clean)
    db.commit()
    return session.id
