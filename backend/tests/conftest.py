"""Интеграционные тесты против реального PostgreSQL.

Перед запуском создайте пустую тестовую БД и укажите её в TEST_DATABASE_URL:
    TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/ar_game_test pytest
Схема создаётся миграциями Alembic автоматически; таблицы очищаются перед каждым тестом.
"""
import os
from pathlib import Path

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/ar_game_test"
)
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-0123456789")
os.environ["GLOBAL_ADMIN_ENABLED"] = "true"
os.environ["LEADERBOARD_ENABLED"] = "false"
os.environ["GAME_REQUIRES_VISIT"] = "false"
os.environ["JOBS_ENABLED"] = "false"
os.environ["LEGACY_VISIT_API"] = "true"
os.environ["SMTP_HOST"] = ""
os.environ["RATE_LIMIT_ENABLED"] = "false"
# Значение по умолчанию (ТЗ v4) — регистрация выключена; в тестах пользователей
# удобнее регистрировать самостоятельно. Выключение проверяется в test_admin.py.
os.environ["SELF_REGISTRATION_ENABLED"] = "true"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.infrastructure.database.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def _migrate():
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean_db():
    with engine.begin() as conn:
        tables = conn.execute(text(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
        )).scalars().all()
        if tables:
            conn.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in tables) + " RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(client: TestClient, email: str = "user@example.com", password: str = "password123") -> dict:
    r = client.post("/api/v1/auth/register", json={
        "email": email, "password": password, "first_name": "Иван", "last_name": "Петров",
    })
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client) -> dict:
    return register(client)


def me_id(client: TestClient, headers: dict) -> int:
    return client.get("/api/v1/me", headers=headers).json()["id"]


def make_user(db, email: str, role: str = "employee", password: str = "password123", department_id=None):
    from app.core.security import hash_password
    from app.models import User, Wallet
    u = User(email=email, password_hash=hash_password(password), first_name="Имя", last_name=email.split("@")[0],
             role=role, department_id=department_id)
    db.add(u)
    db.flush()
    db.add(Wallet(user_id=u.id, balance=0))
    db.commit()
    return u


def login(client: TestClient, email: str, password: str = "password123") -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def admin(client, db) -> dict:
    make_user(db, "admin@example.com", "admin")
    return login(client, "admin@example.com")
