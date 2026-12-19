"""Create isolated test offices and accounts. Run only on a development database."""
from secrets import token_hex, token_urlsafe

from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.security import hash_password
from app.infrastructure.database.session import SessionLocal
from app.models import Department, Office, User, UserDepartmentHistory, Wallet

ROLES = ("admin", "manager", "employee")


def seed(db, suffix):
    credentials = []
    for label in ("A", "B"):
        office = Office(name=f"Фронтенд {label} {suffix}", timezone=settings.business_timezone)
        department = Department(name=f"Команда {label} {suffix}")
        db.add_all([office, department])
        db.flush()
        for role in ROLES:
            password = token_urlsafe(18)
            email = f"demo-{label.lower()}-{role}-{suffix}@example.com"
            user = User(email=email, password_hash=hash_password(password), first_name=role,
                        last_name=f"Демо {label}", office_id=office.id, role=role,
                        department_id=department.id if role == "employee" else None)
            db.add(user)
            db.flush()
            db.add(Wallet(user_id=user.id, balance=0))
            if role == "manager":
                department.manager_id = user.id
            if role == "employee":
                db.add(UserDepartmentHistory(user_id=user.id, department_id=department.id))
            credentials.append((label, role, email, password))
    return credentials


if __name__ == "__main__":
    url = make_url(settings.database_url)
    if url.host not in (None, "db", "localhost", "127.0.0.1", "::1"):
        raise SystemExit("Для демо требуется локальная база")
    with SessionLocal.begin() as session:
        accounts = seed(session, token_hex(4))
    for account in accounts:
        print(*account)
